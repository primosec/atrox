from __future__ import annotations

from typing import TYPE_CHECKING

import typer
from rich.console import Group, RenderableType
from rich.text import Text

from atrox.domain.errors import DomainValidationError, VaultAlreadyInitializedError
from atrox.domain.services import PasswordPolicy
from atrox.domain.value_objects import DatabaseEncryption
from atrox.presentation.cli.console import console, print_success
from atrox.presentation.cli.context import cli_state, container_of
from atrox.presentation.cli.errors import CANCELLED, ExitCode, report, report_error
from atrox.presentation.cli.formatters.common import (
    bullet_list,
    format_bytes,
    key_value_table,
    path_text,
    titled_panel,
)
from atrox.presentation.cli.prompts import ask_password, confirm

if TYPE_CHECKING:
    from atrox.bootstrap.container import Container

MAX_SETUP_ATTEMPTS = 3


def register(root: typer.Typer) -> None:
    root.command("init", help="Configura a senha de acesso e cria o banco de dados local.")(initialize)
    root.command("login", help="Valida a senha e exibe o estado da sessão e do banco de dados.")(login)
    root.command("passwd", help="Altera a senha de acesso e a chave de criptografia do banco.")(change_password)


def initialize(ctx: typer.Context) -> None:
    container = container_of(ctx)
    if container.auth.is_initialized:
        raise VaultAlreadyInitializedError()
    encryption_available = container.auth.encryption_available
    console.print(_setup_notice(encryption_available))
    if not encryption_available and not confirm("Continuar sem criptografia do banco de dados?"):
        raise typer.Exit(report(CANCELLED))
    _initialize_with_retries(container)
    print_success("Configuração concluída. Sessão autenticada.")
    console.print(_storage_summary(container))


def login(ctx: typer.Context) -> None:
    container = cli_state(ctx).authenticated()
    print_success("Sessão autenticada.")
    console.print(_storage_summary(container))


def change_password(ctx: typer.Context) -> None:
    current = ask_password("Senha atual")
    container = cli_state(ctx).authenticate_with(current)
    new_password = ask_password("Nova senha")
    confirmation = ask_password("Confirme a nova senha")
    container.auth.change_password(current, new_password, confirmation)
    print_success("Senha alterada e banco de dados recriptografado com a nova chave.")
    console.print(
        Text("Backups criados antes desta alteração continuam protegidos pela senha anterior.", style="warning")
    )


def _initialize_with_retries(container: Container) -> None:
    for remaining in reversed(range(MAX_SETUP_ATTEMPTS)):
        password = ask_password("Nova senha")
        confirmation = ask_password("Confirme a nova senha")
        try:
            container.auth.initialize(password, confirmation)
        except DomainValidationError as error:
            if remaining == 0:
                raise
            report_error(error)
        else:
            return
    raise typer.Exit(ExitCode.INVALID_INPUT)


def _setup_notice(encryption_available: bool) -> RenderableType:
    policy = PasswordPolicy()
    requirements = (
        f"Mínimo de {policy.min_length} caracteres, sem espaços no início ou no fim.",
        "Use três tipos de caracteres (minúsculas, maiúsculas, dígitos, símbolos) "
        f"ou uma frase-senha com {policy.passphrase_length} caracteres ou mais.",
    )
    encryption = (
        Text(
            "SQLCipher disponível: o banco será criado criptografado com chave derivada por Argon2id.", style="success"
        )
        if encryption_available
        else Text(
            "SQLCipher indisponível neste ambiente: o banco será criado sem criptografia. "
            "A senha continuará protegendo o acesso ao ATROX, mas os dados ficarão legíveis em disco.",
            style="critical",
        )
    )
    body = Group(
        Text("A senha protege o acesso ao ATROX e deriva a chave de criptografia do banco de dados."),
        Text(
            "Não existe recuperação: se a senha for perdida, o banco de dados não poderá ser aberto.",
            style="critical",
        ),
        Text(""),
        Text("Requisitos da senha", style="accent"),
        bullet_list(requirements, "muted"),
        Text(""),
        encryption,
    )
    return titled_panel(body, "Configuração inicial", border_style="warning")


def _storage_summary(container: Container) -> RenderableType:
    info = container.session.database.info()
    encrypted = info.encryption is DatabaseEncryption.SQLCIPHER
    rows: list[tuple[str, RenderableType]] = [
        ("Banco de dados", path_text(info.path)),
        ("Criptografia", Text("SQLCipher", style="success") if encrypted else Text("Nenhuma", style="critical")),
        ("Tamanho", Text(format_bytes(info.size_bytes))),
        ("Versão do esquema", Text(str(info.schema_version))),
        ("Cofre de autenticação", path_text(container.paths.vault_file)),
        ("Configuração", path_text(container.paths.config_file)),
    ]
    return titled_panel(key_value_table(rows), "Armazenamento local")
