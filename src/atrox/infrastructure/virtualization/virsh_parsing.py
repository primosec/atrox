from __future__ import annotations

import re
from dataclasses import dataclass
from xml.etree import ElementTree

from atrox.domain.entities import VirtualMachine
from atrox.domain.value_objects import MachineState, NetworkAttachmentKind
from atrox.infrastructure.virtualization.safe_xml import parse_untrusted_xml

_TABLE_SEPARATOR = re.compile(r"^-{3,}\s*$")
_DOMAIN_ROW = re.compile(r"^\s*(?P<id>\S+)\s+(?P<name>\S+)\s+(?P<state>.+?)\s*$")

_MACHINE_STATES: dict[str, MachineState] = {
    "running": MachineState.RUNNING,
    "idle": MachineState.RUNNING,
    "blocked": MachineState.RUNNING,
    "in shutdown": MachineState.RUNNING,
    "paused": MachineState.PAUSED,
    "pmsuspended": MachineState.PAUSED,
    "shut off": MachineState.SHUT_OFF,
    "crashed": MachineState.CRASHED,
}

_FORWARD_MODES: dict[str, NetworkAttachmentKind] = {
    "none": NetworkAttachmentKind.ISOLATED,
    "nat": NetworkAttachmentKind.NAT,
    "route": NetworkAttachmentKind.BRIDGE,
    "open": NetworkAttachmentKind.BRIDGE,
    "bridge": NetworkAttachmentKind.BRIDGE,
    "passthrough": NetworkAttachmentKind.DIRECT,
    "private": NetworkAttachmentKind.DIRECT,
    "vepa": NetworkAttachmentKind.DIRECT,
    "hostdev": NetworkAttachmentKind.DIRECT,
}

_INTERFACE_KINDS: dict[str, NetworkAttachmentKind] = {
    "bridge": NetworkAttachmentKind.BRIDGE,
    "direct": NetworkAttachmentKind.DIRECT,
    "user": NetworkAttachmentKind.USER,
}

_INTERFACE_SOURCE_ATTRIBUTES: tuple[str, ...] = ("network", "bridge", "dev")
_CLIPBOARD_AGENT_CHANNELS: frozenset[str] = frozenset({"spicevmc", "qemu-vdagent"})
_ENABLED_VALUES: frozenset[str] = frozenset({"yes", "on"})


@dataclass(frozen=True, slots=True)
class InterfaceDefinition:
    interface_type: str
    source: str


@dataclass(frozen=True, slots=True)
class DomainDefinition:
    name: str
    interfaces: tuple[InterfaceDefinition, ...]
    shared_folders: tuple[str, ...]
    clipboard_sharing: bool
    usb_redirection: bool


@dataclass(frozen=True, slots=True)
class NetworkDefinition:
    name: str
    forward_mode: NetworkAttachmentKind
    bridge: str


def parse_machine_state(text: str) -> MachineState:
    return _MACHINE_STATES.get(" ".join(text.split()).lower(), MachineState.UNKNOWN)


def parse_domain_list(text: str) -> tuple[VirtualMachine, ...]:
    machines: list[VirtualMachine] = []
    for line in _table_rows(text):
        row = _DOMAIN_ROW.match(line)
        if row is not None:
            machines.append(VirtualMachine(name=row["name"], state=parse_machine_state(row["state"])))
    return tuple(machines)


def parse_name_list(text: str) -> tuple[str, ...]:
    return tuple(line.strip() for line in text.splitlines() if line.strip())


def parse_domain_definition(document: str) -> DomainDefinition:
    root = parse_untrusted_xml(document)
    devices = root.find("devices")
    device_root = devices if devices is not None else ElementTree.Element("devices")
    return DomainDefinition(
        name=(root.findtext("name") or "").strip(),
        interfaces=_interfaces(device_root),
        shared_folders=_shared_folders(device_root),
        clipboard_sharing=_clipboard_sharing(device_root),
        usb_redirection=device_root.find("redirdev") is not None,
    )


def parse_network_definition(document: str) -> NetworkDefinition:
    root = parse_untrusted_xml(document)
    forward = root.find("forward")
    bridge = root.find("bridge")
    return NetworkDefinition(
        name=(root.findtext("name") or "").strip(),
        forward_mode=_forward_mode(forward),
        bridge=bridge.get("name", "") if bridge is not None else "",
    )


def interface_kind(interface_type: str) -> NetworkAttachmentKind:
    return _INTERFACE_KINDS.get(interface_type, NetworkAttachmentKind.UNKNOWN)


def _table_rows(text: str) -> list[str]:
    lines = text.splitlines()
    separator_index = next((index for index, line in enumerate(lines) if _TABLE_SEPARATOR.match(line.strip())), None)
    if separator_index is None:
        return []
    return [line for line in lines[separator_index + 1 :] if line.strip()]


def _interfaces(devices: ElementTree.Element) -> tuple[InterfaceDefinition, ...]:
    return tuple(
        InterfaceDefinition(interface_type=interface.get("type", ""), source=_interface_source(interface))
        for interface in devices.findall("interface")
    )


def _interface_source(interface: ElementTree.Element) -> str:
    source = interface.find("source")
    if source is None:
        return ""
    return next((source.get(name, "") for name in _INTERFACE_SOURCE_ATTRIBUTES if source.get(name)), "")


def _shared_folders(devices: ElementTree.Element) -> tuple[str, ...]:
    folders: list[str] = []
    for filesystem in devices.findall("filesystem"):
        source = filesystem.find("source")
        if source is not None:
            folders.append(source.get("dir") or source.get("name") or source.get("file") or "")
    return tuple(folder for folder in folders if folder)


def _clipboard_sharing(devices: ElementTree.Element) -> bool:
    if _vdagent_clipboard_enabled(devices):
        return True
    has_spice = any(graphics.get("type") == "spice" for graphics in devices.findall("graphics"))
    has_agent = any(channel.get("type") in _CLIPBOARD_AGENT_CHANNELS for channel in devices.findall("channel"))
    return has_spice and has_agent and not _spice_clipboard_disabled(devices)


def _spice_clipboard_disabled(devices: ElementTree.Element) -> bool:
    return any(
        clipboard.get("copypaste", "").lower() == "no"
        for graphics in devices.findall("graphics")
        if graphics.get("type") == "spice"
        for clipboard in graphics.findall("clipboard")
    )


def _vdagent_clipboard_enabled(devices: ElementTree.Element) -> bool:
    return any(
        clipboard.get("copypaste", "").lower() in _ENABLED_VALUES
        for channel in devices.findall("channel")
        if channel.get("type") == "qemu-vdagent"
        for clipboard in channel.findall("source/clipboard")
    )


def _forward_mode(forward: ElementTree.Element | None) -> NetworkAttachmentKind:
    if forward is None:
        return NetworkAttachmentKind.ISOLATED
    return _FORWARD_MODES.get(forward.get("mode", "nat"), NetworkAttachmentKind.UNKNOWN)
