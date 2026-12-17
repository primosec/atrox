from __future__ import annotations

from atrox.domain.entities import LabEnvironment, VirtualMachine, VirtualNetwork
from atrox.domain.value_objects import NetworkAttachmentKind
from atrox.presentation.gui.models.record_table_model import Column
from atrox.presentation.gui.presenters.formatting import NOT_INFORMED
from atrox.presentation.gui.presenters.labels import MACHINE_STATE_LABELS, NETWORK_KIND_LABELS, PURPOSE_LABELS, yes_no
from atrox.presentation.gui.theme import Level, machine_level

_EXPOSED_KINDS = frozenset({NetworkAttachmentKind.BRIDGE, NetworkAttachmentKind.DIRECT})
_OUTBOUND_KINDS = frozenset({NetworkAttachmentKind.NAT, NetworkAttachmentKind.USER})


def network_exposure_level(network: VirtualNetwork) -> Level:
    if network.forward_mode in _EXPOSED_KINDS:
        return Level.CRITICAL
    if network.forward_mode in _OUTBOUND_KINDS:
        return Level.WARNING
    return Level.SUCCESS


def network_exposure_label(network: VirtualNetwork) -> str:
    if network.forward_mode in _EXPOSED_KINDS:
        return "Exposta à rede do host"
    if network.forward_mode in _OUTBOUND_KINDS:
        return "Saída para rede externa"
    return "Sem saída externa"


LAB_COLUMNS: tuple[Column[LabEnvironment], ...] = (
    Column("Nome", lambda lab: lab.name),
    Column("Finalidade", lambda lab: PURPOSE_LABELS[lab.purpose]),
    Column("VM", lambda lab: lab.domain_name, monospace=True),
    Column("Snapshot limpo", lambda lab: lab.clean_snapshot or NOT_INFORMED),
    Column("Conexão", lambda lab: lab.connection_uri, monospace=True),
)

MACHINE_COLUMNS: tuple[Column[VirtualMachine], ...] = (
    Column("Nome", lambda machine: machine.name),
    Column(
        "Estado",
        lambda machine: MACHINE_STATE_LABELS[machine.state],
        level=lambda machine: machine_level(machine.state),
    ),
    Column("UUID", lambda machine: machine.uuid, monospace=True),
)

NETWORK_COLUMNS: tuple[Column[VirtualNetwork], ...] = (
    Column("Nome", lambda network: network.name),
    Column("Modo", lambda network: NETWORK_KIND_LABELS[network.forward_mode]),
    Column("Ativa", lambda network: yes_no(network.active)),
    Column("Bridge", lambda network: network.bridge, monospace=True),
    Column("Exposição", network_exposure_label, level=network_exposure_level),
)
