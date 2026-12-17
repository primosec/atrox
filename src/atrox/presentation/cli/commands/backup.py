from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from atrox.presentation.cli.console import print_muted, print_success, print_warning
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.errors import CANCELLED, ExitCode, report
from atrox.presentation.cli.prompts import confirm_by_typing

RESTORE_KEYWORD = "RESTAURAR"

group = typer.Typer(
    name="backup", help="Backup, verificação, restauração e exportação do catálogo.", no_args_is_help=True
)

BackupPath = Annotated[Path, typer.Argument(help="Caminho do arquivo de backup.")]


def register(root: typer.Typer) -> None:
    root.add_typer(group)


@group.command("create", help="Cria um backup verificado do banco de dados.")
def create_backup(ctx: typer.Context) -> None:
    result = authenticated(ctx).backups.create()
    print_success(f"Backup criado e verificado: {result.path}")
    if result.encrypted:
        print_muted("O backup está criptografado com a chave atual e exige a senha vigente para ser restaurado.")
    else:
        print_warning("O backup não está criptografado. Armazene-o em local protegido.")


@group.command("verify", help="Verifica se um backup é íntegro e pode ser aberto com a senha atual.")
def verify_backup(ctx: typer.Context, path: BackupPath) -> None:
    if authenticated(ctx).backups.verify(path.expanduser()):
        print_success("Backup íntegro e compatível com a senha atual.")
        return
    print_warning("Backup inválido, corrompido ou criado com outra senha.")
    raise typer.Exit(ExitCode.STORAGE)


@group.command("restore", help="Substitui o banco atual pelo backup. Uma cópia do banco atual é preservada.")
def restore_backup(ctx: typer.Context, path: BackupPath) -> None:
    container = authenticated(ctx)
    source = path.expanduser()
    print_warning(f"O banco de dados atual será substituído pelo backup {source}.")
    if not confirm_by_typing(RESTORE_KEYWORD, f"Digite {RESTORE_KEYWORD} para confirmar a restauração."):
        raise typer.Exit(report(CANCELLED))
    container.backups.restore(source, confirmed=True)
    print_success("Backup restaurado. Reinicie o ATROX para garantir que todos os dados sejam recarregados.")


@group.command("export-catalog", help="Exporta o catálogo em JSON, sem segredos nem conteúdo das ferramentas.")
def export_catalog(ctx: typer.Context) -> None:
    path = authenticated(ctx).backups.export_catalog()
    print_success(f"Catálogo exportado para {path}")
