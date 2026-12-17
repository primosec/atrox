from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from atrox.domain.entities import MachineConfiguration, Snapshot, VirtualMachine, VirtualNetwork


@dataclass(frozen=True, slots=True)
class VirtualizationStatus:
    supported_platform: bool
    kvm_available: bool
    qemu_installed: bool
    libvirt_client_installed: bool
    libvirt_reachable: bool
    details: tuple[str, ...] = ()

    @property
    def operational(self) -> bool:
        return self.supported_platform and self.libvirt_client_installed and self.libvirt_reachable


class HypervisorGateway(Protocol):
    def status(self, connection_uri: str) -> VirtualizationStatus: ...

    def list_machines(self, connection_uri: str) -> Sequence[VirtualMachine]: ...

    def describe(self, connection_uri: str, domain_name: str) -> MachineConfiguration: ...

    def start(self, connection_uri: str, domain_name: str) -> None: ...

    def shutdown(self, connection_uri: str, domain_name: str) -> None: ...

    def snapshots(self, connection_uri: str, domain_name: str) -> Sequence[Snapshot]: ...

    def revert(self, connection_uri: str, domain_name: str, snapshot_name: str) -> None: ...

    def networks(self, connection_uri: str) -> Sequence[VirtualNetwork]: ...
