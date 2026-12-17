from __future__ import annotations

from collections.abc import Sequence

from atrox.domain.entities import MachineConfiguration, Snapshot, VirtualMachine, VirtualNetwork
from atrox.domain.errors import AtroxError, HypervisorOperationError
from atrox.domain.ports import VirtualizationStatus

OPERATIONAL_STATUS = VirtualizationStatus(
    supported_platform=True,
    kvm_available=True,
    qemu_installed=True,
    libvirt_client_installed=True,
    libvirt_reachable=True,
)


class FakeHypervisorGateway:
    def __init__(self) -> None:
        self.virtualization_status = OPERATIONAL_STATUS
        self.status_error: AtroxError | None = None
        self.machine_list: list[VirtualMachine] = []
        self.configurations: dict[str, MachineConfiguration] = {}
        self.snapshot_map: dict[str, list[Snapshot]] = {}
        self.network_list: list[VirtualNetwork] = []
        self.queried_uris: list[str] = []
        self.started: list[tuple[str, str]] = []
        self.stopped: list[tuple[str, str]] = []
        self.reverted: list[tuple[str, str, str]] = []

    def status(self, connection_uri: str) -> VirtualizationStatus:
        self.queried_uris.append(connection_uri)
        if self.status_error is not None:
            raise self.status_error
        return self.virtualization_status

    def list_machines(self, connection_uri: str) -> Sequence[VirtualMachine]:
        self.queried_uris.append(connection_uri)
        return tuple(self.machine_list)

    def describe(self, connection_uri: str, domain_name: str) -> MachineConfiguration:
        self.queried_uris.append(connection_uri)
        configuration = self.configurations.get(domain_name)
        if configuration is None:
            raise HypervisorOperationError(f"VM inexistente: {domain_name}")
        return configuration

    def start(self, connection_uri: str, domain_name: str) -> None:
        self.started.append((connection_uri, domain_name))

    def shutdown(self, connection_uri: str, domain_name: str) -> None:
        self.stopped.append((connection_uri, domain_name))

    def snapshots(self, connection_uri: str, domain_name: str) -> Sequence[Snapshot]:
        self.queried_uris.append(connection_uri)
        return tuple(self.snapshot_map.get(domain_name, ()))

    def revert(self, connection_uri: str, domain_name: str, snapshot_name: str) -> None:
        self.reverted.append((connection_uri, domain_name, snapshot_name))

    def networks(self, connection_uri: str) -> Sequence[VirtualNetwork]:
        self.queried_uris.append(connection_uri)
        return tuple(self.network_list)
