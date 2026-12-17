from __future__ import annotations

from collections.abc import Sequence

from rich.console import Group, RenderableType
from rich.table import Table
from rich.text import Text

from atrox.domain.entities import IsolationAssessment, LabEnvironment, Snapshot, VirtualMachine, VirtualNetwork
from atrox.domain.ports import VirtualizationStatus
from atrox.domain.value_objects import FindingSeverity, LabPurpose, MachineState, NetworkAttachmentKind
from atrox.presentation.cli.formatters.common import (
    availability,
    build_table,
    bullet_list,
    format_datetime,
    key_value_table,
    plain,
    titled_panel,
    yes_no,
)

PURPOSE_LABELS: dict[LabPurpose, str] = {
    LabPurpose.GENERAL: "Geral",
    LabPurpose.PENTEST: "Pentest",
    LabPurpose.MALWARE_ANALYSIS: "Análise de malware",
}

_STATE_LABELS: dict[MachineState, tuple[str, str]] = {
    MachineState.RUNNING: ("Em execução", "success"),
    MachineState.PAUSED: ("Pausada", "warning"),
    MachineState.SHUT_OFF: ("Desligada", "muted"),
    MachineState.CRASHED: ("Falhou", "critical"),
    MachineState.UNKNOWN: ("Desconhecido", "muted"),
}

_NETWORK_LABELS: dict[NetworkAttachmentKind, tuple[str, str]] = {
    NetworkAttachmentKind.NONE: ("Sem rede", "success"),
    NetworkAttachmentKind.ISOLATED: ("Isolada", "success"),
    NetworkAttachmentKind.NAT: ("NAT", "warning"),
    NetworkAttachmentKind.BRIDGE: ("Bridge", "critical"),
    NetworkAttachmentKind.USER: ("Modo usuário", "warning"),
    NetworkAttachmentKind.DIRECT: ("Direta", "critical"),
    NetworkAttachmentKind.UNKNOWN: ("Desconhecido", "warning"),
}

_SEVERITY_STYLES: dict[FindingSeverity, tuple[str, str]] = {
    FindingSeverity.INFO: ("Informação", "muted"),
    FindingSeverity.WARNING: ("Aviso", "warning"),
    FindingSeverity.CRITICAL: ("Crítico", "critical"),
}


def virtualization_status_view(status: VirtualizationStatus) -> RenderableType:
    rows = [
        ("Plataforma suportada", yes_no(status.supported_platform)),
        ("KVM", availability(status.kvm_available)),
        ("QEMU", availability(status.qemu_installed)),
        ("Cliente libvirt (virsh)", availability(status.libvirt_client_installed)),
        ("Conexão libvirt", availability(status.libvirt_reachable)),
        (
            "Situação",
            Text("Operacional", style="success") if status.operational else Text("Não operacional", style="warning"),
        ),
    ]
    sections: list[RenderableType] = [key_value_table(rows)]
    if status.details:
        sections.extend([Text(""), bullet_list(status.details, "muted")])
    return titled_panel(Group(*sections), "Virtualização QEMU/KVM")


def labs_table(labs: Sequence[LabEnvironment]) -> Table:
    table = build_table(
        "ID", "Nome", "Finalidade", "VM", "Conexão", "Snapshot limpo", "Criado em", title="Laboratórios"
    )
    for lab in labs:
        table.add_row(
            str(lab.id),
            plain(lab.name, style="bold"),
            PURPOSE_LABELS[lab.purpose],
            plain(lab.domain_name),
            plain(lab.connection_uri),
            plain(lab.clean_snapshot),
            format_datetime(lab.created_at),
        )
    return table


def machines_table(machines: Sequence[VirtualMachine]) -> Table:
    table = build_table("Nome", "Estado", "UUID", title="Máquinas virtuais")
    for machine in machines:
        table.add_row(plain(machine.name, style="bold"), machine_state_text(machine.state), plain(machine.uuid))
    return table


def networks_table(networks: Sequence[VirtualNetwork]) -> Table:
    table = build_table("Nome", "Modo", "Ativa", "Bridge", title="Redes virtuais")
    for network in networks:
        table.add_row(
            plain(network.name, style="bold"),
            network_kind_text(network.forward_mode),
            yes_no(network.active),
            plain(network.bridge),
        )
    return table


def snapshots_table(snapshots: Sequence[Snapshot]) -> Table:
    table = build_table("Nome", "Criado em", "Atual", title="Snapshots")
    for snapshot in snapshots:
        table.add_row(
            plain(snapshot.name, style="bold"), format_datetime(snapshot.created_at), yes_no(snapshot.is_current)
        )
    return table


def assessment_view(assessment: IsolationAssessment) -> RenderableType:
    machine = assessment.machine
    rows = [
        ("VM", plain(machine.name, style="bold")),
        ("Estado", machine_state_text(machine.state)),
        ("Finalidade", Text(PURPOSE_LABELS[assessment.purpose])),
        ("Interfaces de rede", _attachments_text(assessment)),
        ("Pastas compartilhadas", plain(", ".join(machine.shared_folders) if machine.shared_folders else "Nenhuma")),
        ("Clipboard compartilhado", yes_no(machine.clipboard_sharing)),
        ("Redirecionamento USB", yes_no(machine.usb_redirection)),
        (
            "Resultado",
            Text("Aceitável", style="success")
            if assessment.is_acceptable
            else Text("Isolamento insuficiente", style="critical"),
        ),
    ]
    findings = build_table("Severidade", "Constatação")
    for finding in assessment.findings:
        label, style = _SEVERITY_STYLES[finding.severity]
        findings.add_row(Text(label, style=style), plain(finding.message))
    border = "accent" if assessment.is_acceptable else "critical"
    return titled_panel(Group(key_value_table(rows), Text(""), findings), "Avaliação de isolamento", border)


def machine_state_text(state: MachineState) -> Text:
    label, style = _STATE_LABELS[state]
    return Text(label, style=style)


def network_kind_text(kind: NetworkAttachmentKind) -> Text:
    label, style = _NETWORK_LABELS[kind]
    return Text(label, style=style)


def _attachments_text(assessment: IsolationAssessment) -> Text:
    attachments = assessment.machine.network_attachments
    if not attachments:
        return Text("Nenhuma", style="success")
    text = Text()
    for index, attachment in enumerate(attachments):
        if index:
            text.append(", ")
        text.append_text(network_kind_text(attachment.kind))
        if attachment.source:
            text.append_text(plain(f" ({attachment.source})"))
    return text
