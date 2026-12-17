from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from atrox.domain.entities import (
    MachineConfiguration,
    NetworkAttachment,
    Snapshot,
    VirtualMachine,
    VirtualNetwork,
)
from atrox.domain.errors import DomainValidationError, HypervisorOperationError
from atrox.domain.ports import VirtualizationStatus
from atrox.domain.value_objects import NetworkAttachmentKind
from atrox.infrastructure.virtualization.host_probe import HostProbe
from atrox.infrastructure.virtualization.virsh_client import VirshClient, validate_object_name
from atrox.infrastructure.virtualization.virsh_parsing import (
    InterfaceDefinition,
    interface_kind,
    parse_domain_definition,
    parse_domain_list,
    parse_machine_state,
    parse_name_list,
    parse_network_definition,
)

DOMAIN_LABEL = "máquina virtual"
SNAPSHOT_LABEL = "snapshot"
NETWORK_LABEL = "rede virtual"


class VirtualizationHost(Protocol):
    def kvm_available(self) -> bool: ...

    def qemu_installed(self) -> bool: ...


class VirshHypervisorGateway:
    def __init__(self, client: VirshClient | None = None, host: VirtualizationHost | None = None) -> None:
        self._client = client or VirshClient()
        self._host = host or HostProbe(self._client)

    def status(self, connection_uri: str) -> VirtualizationStatus:
        kvm_available = self._host.kvm_available()
        qemu_installed = self._host.qemu_installed()
        client_installed = self._client.installed
        reachable = client_installed and self._client.succeeds(connection_uri, "uri")
        return VirtualizationStatus(
            supported_platform=True,
            kvm_available=kvm_available,
            qemu_installed=qemu_installed,
            libvirt_client_installed=client_installed,
            libvirt_reachable=reachable,
            details=_status_details(kvm_available, qemu_installed, client_installed, reachable, connection_uri),
        )

    def list_machines(self, connection_uri: str) -> Sequence[VirtualMachine]:
        return parse_domain_list(self._client.run(connection_uri, "list", "--all"))

    def describe(self, connection_uri: str, domain_name: str) -> MachineConfiguration:
        domain = validate_object_name(domain_name, DOMAIN_LABEL)
        definition = parse_domain_definition(self._client.run(connection_uri, "dumpxml", domain))
        state = parse_machine_state(self._client.run(connection_uri, "domstate", domain))
        return MachineConfiguration(
            name=definition.name or domain,
            state=state,
            network_attachments=tuple(
                self._attachment(connection_uri, interface) for interface in definition.interfaces
            ),
            shared_folders=definition.shared_folders,
            clipboard_sharing=definition.clipboard_sharing,
            usb_redirection=definition.usb_redirection,
        )

    def start(self, connection_uri: str, domain_name: str) -> None:
        self._client.run(connection_uri, "start", validate_object_name(domain_name, DOMAIN_LABEL))

    def shutdown(self, connection_uri: str, domain_name: str) -> None:
        self._client.run(connection_uri, "shutdown", validate_object_name(domain_name, DOMAIN_LABEL))

    def snapshots(self, connection_uri: str, domain_name: str) -> Sequence[Snapshot]:
        domain = validate_object_name(domain_name, DOMAIN_LABEL)
        names = parse_name_list(self._client.run(connection_uri, "snapshot-list", domain, "--name"))
        current = self._current_snapshot(connection_uri, domain)
        return tuple(Snapshot(name=name, is_current=name == current) for name in names)

    def revert(self, connection_uri: str, domain_name: str, snapshot_name: str) -> None:
        domain = validate_object_name(domain_name, DOMAIN_LABEL)
        snapshot = validate_object_name(snapshot_name, SNAPSHOT_LABEL)
        self._client.run(connection_uri, "snapshot-revert", domain, "--snapshotname", snapshot)

    def networks(self, connection_uri: str) -> Sequence[VirtualNetwork]:
        names = parse_name_list(self._client.run(connection_uri, "net-list", "--all", "--name"))
        active = set(parse_name_list(self._client.run(connection_uri, "net-list", "--name")))
        return tuple(self._network(connection_uri, name, name in active) for name in names)

    def _network(self, connection_uri: str, name: str, active: bool) -> VirtualNetwork:
        network = validate_object_name(name, NETWORK_LABEL)
        definition = parse_network_definition(self._client.run(connection_uri, "net-dumpxml", network))
        return VirtualNetwork(
            name=network, forward_mode=definition.forward_mode, active=active, bridge=definition.bridge
        )

    def _attachment(self, connection_uri: str, interface: InterfaceDefinition) -> NetworkAttachment:
        if interface.interface_type != "network":
            return NetworkAttachment(kind=interface_kind(interface.interface_type), source=interface.source)
        return NetworkAttachment(kind=self._network_mode(connection_uri, interface.source), source=interface.source)

    def _network_mode(self, connection_uri: str, network_name: str) -> NetworkAttachmentKind:
        try:
            network = validate_object_name(network_name, NETWORK_LABEL)
            return parse_network_definition(self._client.run(connection_uri, "net-dumpxml", network)).forward_mode
        except (HypervisorOperationError, DomainValidationError):
            return NetworkAttachmentKind.UNKNOWN

    def _current_snapshot(self, connection_uri: str, domain: str) -> str:
        try:
            return self._client.run(connection_uri, "snapshot-current", domain, "--name").strip()
        except HypervisorOperationError:
            return ""


def _status_details(
    kvm_available: bool, qemu_installed: bool, client_installed: bool, reachable: bool, connection_uri: str
) -> tuple[str, ...]:
    checks = (
        (kvm_available, "KVM disponível em /dev/kvm", "KVM indisponível: /dev/kvm ausente ou sem permissão"),
        (qemu_installed, "QEMU instalado", "QEMU não encontrado (qemu-system-x86_64 ou qemu-kvm)"),
        (client_installed, "Cliente virsh instalado", "Cliente virsh (libvirt) não encontrado no PATH"),
        (reachable, f"libvirt acessível em {connection_uri}", f"libvirt inacessível em {connection_uri}"),
    )
    return tuple(positive if passed else negative for passed, positive, negative in checks)
