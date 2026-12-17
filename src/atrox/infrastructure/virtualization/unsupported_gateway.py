from __future__ import annotations

from collections.abc import Sequence
from typing import NoReturn

from atrox.domain.entities import MachineConfiguration, Snapshot, VirtualMachine, VirtualNetwork
from atrox.domain.errors import HypervisorUnavailableError
from atrox.domain.ports import VirtualizationStatus

UNSUPPORTED_MESSAGE = "Integração com QEMU/KVM disponível apenas no Linux com libvirt"


class UnsupportedHypervisorGateway:
    def status(self, connection_uri: str) -> VirtualizationStatus:
        return VirtualizationStatus(
            supported_platform=False,
            kvm_available=False,
            qemu_installed=False,
            libvirt_client_installed=False,
            libvirt_reachable=False,
            details=(UNSUPPORTED_MESSAGE, f"Conexão solicitada: {connection_uri}"),
        )

    def list_machines(self, connection_uri: str) -> Sequence[VirtualMachine]:
        _unavailable(connection_uri)

    def describe(self, connection_uri: str, domain_name: str) -> MachineConfiguration:
        _unavailable(connection_uri, domain_name)

    def start(self, connection_uri: str, domain_name: str) -> None:
        _unavailable(connection_uri, domain_name)

    def shutdown(self, connection_uri: str, domain_name: str) -> None:
        _unavailable(connection_uri, domain_name)

    def snapshots(self, connection_uri: str, domain_name: str) -> Sequence[Snapshot]:
        _unavailable(connection_uri, domain_name)

    def revert(self, connection_uri: str, domain_name: str, snapshot_name: str) -> None:
        _unavailable(connection_uri, domain_name, snapshot_name)

    def networks(self, connection_uri: str) -> Sequence[VirtualNetwork]:
        _unavailable(connection_uri)


def _unavailable(*context: str) -> NoReturn:
    raise HypervisorUnavailableError(f"{UNSUPPORTED_MESSAGE} (solicitado: {', '.join(context)})")
