from __future__ import annotations

from dataclasses import dataclass

from atrox.application.services import LabService, SettingsService
from atrox.domain.entities import LabEnvironment, VirtualMachine, VirtualNetwork
from atrox.domain.errors import AtroxError
from atrox.domain.ports import VirtualizationStatus


@dataclass(frozen=True, slots=True)
class LabsOverview:
    status: VirtualizationStatus
    connection_uri: str
    labs: tuple[LabEnvironment, ...]
    machines: tuple[VirtualMachine, ...] = ()
    networks: tuple[VirtualNetwork, ...] = ()
    inventory_error: str = ""


def load_overview(labs: LabService, settings: SettingsService) -> LabsOverview:
    status = labs.status()
    uri = settings.current().virtualization.connection_uri
    registered = tuple(labs.labs())
    if not status.operational:
        return LabsOverview(status=status, connection_uri=uri, labs=registered)
    try:
        machines = tuple(labs.machines())
        networks = tuple(labs.networks())
    except AtroxError as error:
        return LabsOverview(status=status, connection_uri=uri, labs=registered, inventory_error=str(error))
    return LabsOverview(status=status, connection_uri=uri, labs=registered, machines=machines, networks=networks)


def unavailable_reason(overview: LabsOverview) -> str:
    if overview.inventory_error:
        return overview.inventory_error
    details = "; ".join(overview.status.details)
    base = "A conexão com o libvirt não está operacional."
    return f"{base} {details}" if details else base
