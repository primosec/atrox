from __future__ import annotations

from typing import Annotated

import typer

from atrox.domain.value_objects import LabPurpose
from atrox.presentation.cli.console import console, print_muted, print_success, print_warning
from atrox.presentation.cli.context import authenticated, container_of
from atrox.presentation.cli.errors import CANCELLED, report
from atrox.presentation.cli.formatters.labs import (
    assessment_view,
    labs_table,
    machines_table,
    networks_table,
    snapshots_table,
    virtualization_status_view,
)
from atrox.presentation.cli.prompts import confirm, confirm_by_typing

group = typer.Typer(name="labs", help="Laboratórios e máquinas virtuais QEMU/KVM via libvirt.", no_args_is_help=True)

LabId = Annotated[int, typer.Argument(help="ID do laboratório.")]


def register(root: typer.Typer) -> None:
    root.add_typer(group)


@group.command("status", help="Verifica KVM, QEMU e libvirt. Não exige autenticação.")
def status(ctx: typer.Context) -> None:
    console.print(virtualization_status_view(container_of(ctx).labs.status()))


@group.command("list", help="Lista os laboratórios cadastrados.")
def list_labs(ctx: typer.Context) -> None:
    labs = authenticated(ctx).labs.labs()
    if not labs:
        print_muted("Nenhum laboratório cadastrado. Use 'atrox labs add'.")
        return
    console.print(labs_table(labs))


@group.command("machines", help="Lista as máquinas virtuais visíveis na conexão libvirt padrão.")
def list_machines(ctx: typer.Context) -> None:
    machines = authenticated(ctx).labs.machines()
    if not machines:
        print_muted("Nenhuma máquina virtual encontrada.")
        return
    console.print(machines_table(machines))


@group.command("networks", help="Lista as redes virtuais da conexão libvirt padrão.")
def list_networks(ctx: typer.Context) -> None:
    networks = authenticated(ctx).labs.networks()
    if not networks:
        print_muted("Nenhuma rede virtual encontrada.")
        return
    console.print(networks_table(networks))


@group.command("add", help="Cadastra um laboratório associado a uma VM existente.")
def add_lab(
    ctx: typer.Context,
    *,
    name: Annotated[str, typer.Argument(help="Nome do laboratório.")],
    domain: Annotated[str, typer.Option("--domain", help="Nome da VM (domínio libvirt).")],
    purpose: Annotated[LabPurpose, typer.Option("--purpose", help="Finalidade.")] = LabPurpose.GENERAL,
    snapshot: Annotated[str, typer.Option("--snapshot", help="Snapshot limpo de referência.")] = "",
    notes: Annotated[str, typer.Option("--notes", help="Observações.")] = "",
    uri: Annotated[str | None, typer.Option("--uri", help="URI libvirt. Padrão: configuração atual.")] = None,
) -> None:
    lab = authenticated(ctx).labs.register(
        name, purpose, domain, clean_snapshot=snapshot, notes=notes, connection_uri=uri
    )
    print_success(f"Laboratório cadastrado (ID {lab.id}): {lab.name}")
    if lab.purpose is LabPurpose.MALWARE_ANALYSIS:
        print_muted("Use 'atrox labs assess' para verificar o isolamento antes de iniciar a VM.")


@group.command("remove", help="Remove o cadastro do laboratório. A VM não é alterada.")
def remove_lab(ctx: typer.Context, lab_id: LabId) -> None:
    container = authenticated(ctx)
    if not confirm(f"Remover o laboratório {lab_id} do catálogo?"):
        raise typer.Exit(report(CANCELLED))
    container.labs.remove(lab_id)
    print_success(f"Laboratório {lab_id} removido.")


@group.command("assess", help="Avalia o isolamento declarado da VM do laboratório.")
def assess_lab(ctx: typer.Context, lab_id: LabId) -> None:
    console.print(assessment_view(authenticated(ctx).labs.assess(lab_id)))


@group.command("start", help="Inicia a VM após avaliar o isolamento.")
def start_lab(ctx: typer.Context, lab_id: LabId) -> None:
    container = authenticated(ctx)
    if not confirm(f"Iniciar a VM do laboratório {lab_id}?"):
        raise typer.Exit(report(CANCELLED))
    assessment = container.labs.start(lab_id, confirmed=True)
    console.print(assessment_view(assessment))
    print_success(f"VM iniciada: {assessment.machine.name}")


@group.command("stop", help="Solicita o desligamento da VM do laboratório.")
def stop_lab(ctx: typer.Context, lab_id: LabId) -> None:
    container = authenticated(ctx)
    if not confirm(f"Desligar a VM do laboratório {lab_id}?"):
        raise typer.Exit(report(CANCELLED))
    container.labs.shutdown(lab_id, confirmed=True)
    print_success("Desligamento solicitado.")


@group.command("snapshots", help="Lista os snapshots da VM do laboratório.")
def list_snapshots(ctx: typer.Context, lab_id: LabId) -> None:
    snapshots = authenticated(ctx).labs.snapshots(lab_id)
    if not snapshots:
        print_muted("Nenhum snapshot encontrado.")
        return
    console.print(snapshots_table(snapshots))


@group.command("revert", help="Reverte a VM para um snapshot. O estado atual da VM é descartado.")
def revert_lab(
    ctx: typer.Context,
    lab_id: LabId,
    snapshot: Annotated[str, typer.Argument(help="Nome do snapshot.")],
) -> None:
    container = authenticated(ctx)
    print_warning("Reverter descarta todas as alterações feitas na VM desde o snapshot.")
    if not confirm_by_typing(snapshot, f"Digite o nome do snapshot ({snapshot}) para confirmar a reversão."):
        raise typer.Exit(report(CANCELLED))
    container.labs.revert(lab_id, snapshot, confirmed=True)
    print_success(f"VM revertida para o snapshot {snapshot}.")
