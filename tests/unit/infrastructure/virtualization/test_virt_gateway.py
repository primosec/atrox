from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence

import pytest

from atrox.domain.entities import NetworkAttachment, Snapshot, VirtualMachine, VirtualNetwork
from atrox.domain.errors import DomainValidationError, HypervisorOperationError, HypervisorUnavailableError
from atrox.domain.value_objects import MachineState, NetworkAttachmentKind
from atrox.infrastructure.process.spawn import CompletedCommand
from atrox.infrastructure.virtualization.factory import create_hypervisor_gateway
from atrox.infrastructure.virtualization.host_probe import HostProbe
from atrox.infrastructure.virtualization.unsupported_gateway import UnsupportedHypervisorGateway
from atrox.infrastructure.virtualization.virsh_client import VIRSH_TIMEOUT_SECONDS, VirshClient
from atrox.infrastructure.virtualization.virsh_gateway import VirshHypervisorGateway

pytestmark = pytest.mark.unit

URI = "qemu:///system"
VIRSH = "/usr/bin/virsh"

DOMAIN_XML = """
<domain type='kvm'>
  <name>lab</name>
  <devices>
    <interface type='network'><source network='isolated'/></interface>
    <interface type='network'><source network='default'/></interface>
    <interface type='bridge'><source bridge='br0'/></interface>
  </devices>
</domain>
"""


class StaticEnvironment:
    def minimal_environment(self) -> Mapping[str, str]:
        return {"PATH": "/usr/bin", "LANG": "pt_BR.UTF-8"}


class FakeRunner:
    def __init__(self, responses: Mapping[tuple[str, ...], CompletedCommand]) -> None:
        self._responses = responses
        self.calls: list[tuple[tuple[str, ...], Mapping[str, str], float]] = []

    def __call__(self, argv: Sequence[str], environment: Mapping[str, str], timeout_seconds: float) -> CompletedCommand:
        command = tuple(argv)
        self.calls.append((command, environment, timeout_seconds))
        assert command[:2] == (VIRSH, "-c")
        return self._responses.get(command[3:], CompletedCommand(1, "", "error: comando não simulado"))

    @property
    def subcommands(self) -> list[tuple[str, ...]]:
        return [call[0][3:] for call in self.calls]


class FakeHost:
    def __init__(self, kvm: bool = True, qemu: bool = True) -> None:
        self._kvm = kvm
        self._qemu = qemu

    def kvm_available(self) -> bool:
        return self._kvm

    def qemu_installed(self) -> bool:
        return self._qemu


def _ok(stdout: str = "") -> CompletedCommand:
    return CompletedCommand(0, stdout, "")


def _gateway(
    responses: Mapping[tuple[str, ...], CompletedCommand],
    *,
    virsh_installed: bool = True,
    host: FakeHost | None = None,
) -> tuple[VirshHypervisorGateway, FakeRunner]:
    runner = FakeRunner(responses)
    client = VirshClient(
        runner=runner,
        locator=lambda program, _path: VIRSH if virsh_installed and program == "virsh" else None,
        environment=StaticEnvironment(),
    )
    return VirshHypervisorGateway(client, host or FakeHost()), runner


def test_status_when_everything_is_available() -> None:
    gateway, runner = _gateway({("uri",): _ok("qemu:///system\n")})

    status = gateway.status(URI)

    assert status.operational is True
    assert status.kvm_available is True
    assert status.qemu_installed is True
    assert status.libvirt_reachable is True
    assert runner.subcommands == [("uri",)]


def test_status_when_virsh_is_missing() -> None:
    gateway, runner = _gateway({}, virsh_installed=False, host=FakeHost(kvm=False, qemu=False))

    status = gateway.status(URI)

    assert status.supported_platform is True
    assert status.libvirt_client_installed is False
    assert status.libvirt_reachable is False
    assert status.operational is False
    assert "Cliente virsh (libvirt) não encontrado no PATH" in status.details
    assert runner.calls == []


def test_status_when_libvirt_is_unreachable() -> None:
    gateway, _ = _gateway({("uri",): CompletedCommand(1, "", "failed to connect")})

    status = gateway.status(URI)

    assert status.libvirt_client_installed is True
    assert status.libvirt_reachable is False


def test_commands_use_c_locale_minimal_environment_and_timeout() -> None:
    gateway, runner = _gateway({("uri",): _ok()})

    gateway.status(URI)

    _, environment, timeout = runner.calls[0]
    assert environment["LC_ALL"] == "C"
    assert environment["LANG"] == "C"
    assert environment["PATH"] == "/usr/bin"
    assert timeout == VIRSH_TIMEOUT_SECONDS


def test_list_machines() -> None:
    listing = " Id   Name   State\n------------------\n 1    lab    running\n -    old    shut off\n"
    gateway, _ = _gateway({("list", "--all"): _ok(listing)})

    assert gateway.list_machines(URI) == (
        VirtualMachine("lab", MachineState.RUNNING),
        VirtualMachine("old", MachineState.SHUT_OFF),
    )


def test_describe_resolves_network_forward_modes() -> None:
    gateway, _ = _gateway(
        {
            ("dumpxml", "lab"): _ok(DOMAIN_XML),
            ("domstate", "lab"): _ok("running\n"),
            ("net-dumpxml", "isolated"): _ok("<network><name>isolated</name></network>"),
            ("net-dumpxml", "default"): _ok("<network><name>default</name><forward mode='nat'/></network>"),
        }
    )

    machine = gateway.describe(URI, "lab")

    assert machine.name == "lab"
    assert machine.state is MachineState.RUNNING
    assert machine.network_attachments == (
        NetworkAttachment(NetworkAttachmentKind.ISOLATED, "isolated"),
        NetworkAttachment(NetworkAttachmentKind.NAT, "default"),
        NetworkAttachment(NetworkAttachmentKind.BRIDGE, "br0"),
    )
    assert machine.clipboard_sharing is False
    assert machine.usb_redirection is False


def test_describe_marks_unresolvable_network_as_unknown() -> None:
    document = (
        "<domain><name>lab</name><devices>"
        "<interface type='network'><source network='gone'/></interface>"
        "</devices></domain>"
    )
    gateway, _ = _gateway({("dumpxml", "lab"): _ok(document), ("domstate", "lab"): _ok("shut off")})

    machine = gateway.describe(URI, "lab")

    assert machine.network_attachments == (NetworkAttachment(NetworkAttachmentKind.UNKNOWN, "gone"),)


def test_snapshots_mark_current() -> None:
    gateway, _ = _gateway(
        {
            ("snapshot-list", "lab", "--name"): _ok("clean\npost-install\n"),
            ("snapshot-current", "lab", "--name"): _ok("clean\n"),
        }
    )

    assert gateway.snapshots(URI, "lab") == (
        Snapshot("clean", is_current=True),
        Snapshot("post-install", is_current=False),
    )


def test_snapshots_without_current_snapshot() -> None:
    gateway, _ = _gateway({("snapshot-list", "lab", "--name"): _ok("clean\n")})

    assert gateway.snapshots(URI, "lab") == (Snapshot("clean", is_current=False),)


def test_lifecycle_commands() -> None:
    gateway, runner = _gateway(
        {
            ("start", "lab"): _ok(),
            ("shutdown", "lab"): _ok(),
            ("snapshot-revert", "lab", "--snapshotname", "clean"): _ok(),
        }
    )

    gateway.start(URI, "lab")
    gateway.shutdown(URI, "lab")
    gateway.revert(URI, "lab", "clean")

    assert runner.subcommands == [
        ("start", "lab"),
        ("shutdown", "lab"),
        ("snapshot-revert", "lab", "--snapshotname", "clean"),
    ]


def test_networks_report_activity_and_mode() -> None:
    gateway, _ = _gateway(
        {
            ("net-list", "--all", "--name"): _ok("default\nisolated\n"),
            ("net-list", "--name"): _ok("default\n"),
            ("net-dumpxml", "default"): _ok(
                "<network><name>default</name><forward mode='nat'/><bridge name='virbr0'/></network>"
            ),
            ("net-dumpxml", "isolated"): _ok("<network><name>isolated</name></network>"),
        }
    )

    assert gateway.networks(URI) == (
        VirtualNetwork("default", NetworkAttachmentKind.NAT, active=True, bridge="virbr0"),
        VirtualNetwork("isolated", NetworkAttachmentKind.ISOLATED, active=False),
    )


@pytest.mark.parametrize("name", ["-evil", "--connect=x", "a b", "", "x;rm", "../x", "a" * 200, "lab\n"])
def test_invalid_names_are_rejected_before_calling_virsh(name: str) -> None:
    gateway, runner = _gateway({})

    with pytest.raises(DomainValidationError):
        gateway.start(URI, name)
    with pytest.raises(DomainValidationError):
        gateway.revert(URI, "lab", name)
    assert runner.calls == []


@pytest.mark.parametrize(
    "uri",
    [
        "-c",
        "http://evil",
        "qemu:///system --readonly",
        "lxc:///",
        "qemu+ext:///system?command=/tmp/evil",
        "qemu+ssh://host/system?netcat=/tmp/evil",
        "qemu:///system\n",
        "qemu:///other",
    ],
)
def test_invalid_connection_uri_is_rejected(uri: str) -> None:
    gateway, runner = _gateway({})

    with pytest.raises(DomainValidationError):
        gateway.list_machines(uri)
    assert runner.calls == []


@pytest.mark.parametrize(
    "uri",
    ["qemu:///system", "qemu:///session", "qemu+ssh://analyst@lab-host:22/system", "qemu+tls://[::1]/system"],
)
def test_supported_connection_uris_are_accepted(uri: str) -> None:
    runner = FakeRunner({})
    client = VirshClient(runner=runner, locator=lambda _program, _path: VIRSH, environment=StaticEnvironment())

    client.succeeds(uri, "uri")

    assert runner.calls[0][0][:3] == (VIRSH, "-c", uri)


def test_missing_virsh_raises_unavailable() -> None:
    gateway, _ = _gateway({}, virsh_installed=False)

    with pytest.raises(HypervisorUnavailableError):
        gateway.list_machines(URI)


def test_non_zero_exit_raises_operation_error_with_truncated_stderr() -> None:
    gateway, _ = _gateway({("start", "lab"): CompletedCommand(1, "", "error: " + "x" * 5_000)})

    with pytest.raises(HypervisorOperationError) as captured:
        gateway.start(URI, "lab")
    assert len(str(captured.value)) < 500
    assert "start" in str(captured.value)


def test_timeout_raises_operation_error() -> None:
    def slow_runner(argv: Sequence[str], environment: Mapping[str, str], timeout_seconds: float) -> CompletedCommand:
        raise subprocess.TimeoutExpired(list(argv), timeout_seconds)

    client = VirshClient(runner=slow_runner, locator=lambda _program, _path: VIRSH, environment=StaticEnvironment())

    with pytest.raises(HypervisorOperationError, match="Tempo limite"):
        VirshHypervisorGateway(client, FakeHost()).list_machines(URI)


def test_relative_virsh_location_is_ignored() -> None:
    client = VirshClient(
        runner=FakeRunner({}), locator=lambda _program, _path: "virsh", environment=StaticEnvironment()
    )

    assert client.installed is False


def test_factory_selects_gateway_by_platform() -> None:
    assert isinstance(create_hypervisor_gateway("linux"), VirshHypervisorGateway)
    assert isinstance(create_hypervisor_gateway("win32"), UnsupportedHypervisorGateway)
    assert isinstance(create_hypervisor_gateway("darwin"), UnsupportedHypervisorGateway)


def test_unsupported_gateway_reports_and_refuses() -> None:
    gateway = UnsupportedHypervisorGateway()

    status = gateway.status(URI)

    assert status.supported_platform is False
    assert status.operational is False
    with pytest.raises(HypervisorUnavailableError, match="apenas no Linux"):
        gateway.list_machines(URI)
    with pytest.raises(HypervisorUnavailableError):
        gateway.revert(URI, "lab", "clean")


def test_host_probe_detects_qemu_through_client_lookup() -> None:
    client = VirshClient(
        runner=FakeRunner({}),
        locator=lambda program, _path: "/usr/bin/qemu-system-x86_64" if program == "qemu-system-x86_64" else None,
        environment=StaticEnvironment(),
    )

    assert HostProbe(client).qemu_installed() is True
