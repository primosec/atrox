from __future__ import annotations

import pytest

from atrox.domain.entities import VirtualMachine
from atrox.domain.errors import HypervisorOperationError
from atrox.domain.value_objects import MachineState, NetworkAttachmentKind
from atrox.infrastructure.virtualization.virsh_parsing import (
    InterfaceDefinition,
    interface_kind,
    parse_domain_definition,
    parse_domain_list,
    parse_machine_state,
    parse_name_list,
    parse_network_definition,
)

pytestmark = pytest.mark.unit

DOMAIN_LIST = """ Id   Name           State
-------------------------------
 1    kali-lab       running
 2    win-sandbox    paused
 -    remnux         shut off
 -    broken         crashed
 -    odd            dying

"""

INSECURE_DOMAIN = """
<domain type='kvm'>
  <name>win-sandbox</name>
  <devices>
    <interface type='network'>
      <source network='default'/>
    </interface>
    <interface type='bridge'>
      <source bridge='br0'/>
    </interface>
    <interface type='direct'>
      <source dev='eth0' mode='bridge'/>
    </interface>
    <interface type='user'/>
    <interface type='vhostuser'/>
    <filesystem type='mount' accessmode='passthrough'>
      <source dir='/home/analyst/shared'/>
      <target dir='shared'/>
    </filesystem>
    <graphics type='spice' autoport='yes'/>
    <channel type='spicevmc'>
      <target type='virtio' name='com.redhat.spice.0'/>
    </channel>
    <redirdev bus='usb' type='spicevmc'/>
  </devices>
</domain>
"""

HARDENED_DOMAIN = """
<domain type='kvm'>
  <name>remnux</name>
  <devices>
    <interface type='network'>
      <source network='isolated'/>
    </interface>
    <graphics type='spice'>
      <clipboard copypaste='no'/>
    </graphics>
    <channel type='spicevmc'/>
  </devices>
</domain>
"""


def test_parses_domain_list_states() -> None:
    assert parse_domain_list(DOMAIN_LIST) == (
        VirtualMachine("kali-lab", MachineState.RUNNING),
        VirtualMachine("win-sandbox", MachineState.PAUSED),
        VirtualMachine("remnux", MachineState.SHUT_OFF),
        VirtualMachine("broken", MachineState.CRASHED),
        VirtualMachine("odd", MachineState.UNKNOWN),
    )


def test_domain_list_without_table_is_empty() -> None:
    assert parse_domain_list("") == ()


@pytest.mark.parametrize(
    ("text", "state"),
    [
        ("running\n", MachineState.RUNNING),
        ("shut off\n", MachineState.SHUT_OFF),
        ("  shut   off ", MachineState.SHUT_OFF),
        ("pmsuspended", MachineState.PAUSED),
        ("weird", MachineState.UNKNOWN),
    ],
)
def test_parses_machine_state(text: str, state: MachineState) -> None:
    assert parse_machine_state(text) is state


def test_parses_name_list_ignoring_blank_lines() -> None:
    assert parse_name_list("clean\n\n post-install \n\n") == ("clean", "post-install")


def test_insecure_domain_definition_reports_risky_features() -> None:
    definition = parse_domain_definition(INSECURE_DOMAIN)

    assert definition.name == "win-sandbox"
    assert definition.interfaces == (
        InterfaceDefinition("network", "default"),
        InterfaceDefinition("bridge", "br0"),
        InterfaceDefinition("direct", "eth0"),
        InterfaceDefinition("user", ""),
        InterfaceDefinition("vhostuser", ""),
    )
    assert definition.shared_folders == ("/home/analyst/shared",)
    assert definition.clipboard_sharing is True
    assert definition.usb_redirection is True


def test_hardened_domain_definition() -> None:
    definition = parse_domain_definition(HARDENED_DOMAIN)

    assert definition.shared_folders == ()
    assert definition.clipboard_sharing is False
    assert definition.usb_redirection is False


def test_qemu_vdagent_clipboard_is_detected() -> None:
    document = """
    <domain><name>vm</name><devices>
      <graphics type='vnc'/>
      <channel type='qemu-vdagent'><source><clipboard copypaste='yes'/></source></channel>
    </devices></domain>
    """

    assert parse_domain_definition(document).clipboard_sharing is True


def test_domain_without_devices_is_parsed() -> None:
    definition = parse_domain_definition("<domain><name>bare</name></domain>")

    assert definition.interfaces == ()
    assert definition.clipboard_sharing is False


@pytest.mark.parametrize(
    ("document", "mode", "bridge"),
    [
        ("<network><name>isolated</name><bridge name='virbr1'/></network>", NetworkAttachmentKind.ISOLATED, "virbr1"),
        ("<network><name>default</name><forward/></network>", NetworkAttachmentKind.NAT, ""),
        ("<network><name>nat</name><forward mode='nat'/></network>", NetworkAttachmentKind.NAT, ""),
        ("<network><name>r</name><forward mode='route'/></network>", NetworkAttachmentKind.BRIDGE, ""),
        ("<network><name>o</name><forward mode='open'/></network>", NetworkAttachmentKind.BRIDGE, ""),
        ("<network><name>b</name><forward mode='bridge'/></network>", NetworkAttachmentKind.BRIDGE, ""),
        ("<network><name>p</name><forward mode='passthrough'/></network>", NetworkAttachmentKind.DIRECT, ""),
        ("<network><name>x</name><forward mode='future'/></network>", NetworkAttachmentKind.UNKNOWN, ""),
    ],
)
def test_parses_network_forward_mode(document: str, mode: NetworkAttachmentKind, bridge: str) -> None:
    definition = parse_network_definition(document)

    assert definition.forward_mode is mode
    assert definition.bridge == bridge


@pytest.mark.parametrize(
    ("interface_type", "kind"),
    [
        ("bridge", NetworkAttachmentKind.BRIDGE),
        ("direct", NetworkAttachmentKind.DIRECT),
        ("user", NetworkAttachmentKind.USER),
        ("vhostuser", NetworkAttachmentKind.UNKNOWN),
    ],
)
def test_interface_kind(interface_type: str, kind: NetworkAttachmentKind) -> None:
    assert interface_kind(interface_type) is kind


@pytest.mark.parametrize(
    "document",
    [
        '<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol">]><domain>&lol;</domain>',
        "<!doctype domain><domain/>",
        '<domain><!ENTITY x SYSTEM "file:///etc/passwd"></domain>',
        "<domain><name>unterminated</domain>",
        "not xml",
    ],
)
def test_rejects_dangerous_or_malformed_xml(document: str) -> None:
    with pytest.raises(HypervisorOperationError):
        parse_domain_definition(document)
