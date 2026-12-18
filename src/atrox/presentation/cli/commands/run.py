from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Annotated

import typer

from atrox.application.common import CancellationSource
from atrox.application.dto import ExecutionPlan, ExecutionRequest
from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import ExecutionStatus, OutputStream, RiskLevel
from atrox.presentation.cli.background import run_interruptible
from atrox.presentation.cli.commands.lookups import profile_for
from atrox.presentation.cli.console import console, print_error, print_info, print_warning
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.errors import CANCELLED, ExitCode, report
from atrox.presentation.cli.formatters.executions import execution_result_view, plan_view, structured_result_view
from atrox.presentation.cli.prompts import confirm, confirm_by_typing
from atrox.presentation.cli.sanitizer import sanitize

if TYPE_CHECKING:
    from atrox.bootstrap.container import Container

STRONG_CONFIRMATION_RISK = RiskLevel.HIGH
PARAMETER_SEPARATOR = "="

_EXIT_CODES: dict[ExecutionStatus, ExitCode] = {
    ExecutionStatus.SUCCEEDED: ExitCode.SUCCESS,
    ExecutionStatus.CANCELLED: ExitCode.INTERRUPTED,
    ExecutionStatus.REJECTED: ExitCode.BLOCKED,
}


def register(root: typer.Typer) -> None:
    root.command(
        "run",
        help=(
            "Revisa e executa uma ferramenta com o perfil associado. Parâmetros declarados no manifesto usam "
            "--param nome=valor; argumentos livres vêm após '--', por exemplo: "
            "atrox run 12 --param file=/tmp/a.bin -- --verbose. Ctrl+C interrompe a execução."
        ),
    )(run_tool)


def run_tool(
    ctx: typer.Context,
    tool_id: Annotated[int, typer.Argument(help="ID da ferramenta.")],
    arguments: Annotated[list[str] | None, typer.Argument(help="Argumentos repassados à ferramenta.")] = None,
    profile: Annotated[str | None, typer.Option("--profile", "-p", help="Slug de perfil para esta execução.")] = None,
    parameters: Annotated[
        list[str] | None,
        typer.Option("--param", metavar="NOME=VALOR", help="Valor de um parâmetro do manifesto. Pode repetir."),
    ] = None,
) -> None:
    container = authenticated(ctx)
    plan = container.executions.plan(
        ExecutionRequest(
            tool_id=tool_id,
            profile_id=profile_for(container, profile).id if profile else None,
            arguments=tuple(arguments or ()),
            parameter_values=parse_parameter_values(parameters or ()),
        )
    )
    console.print(plan_view(plan))
    if not plan.can_execute:
        print_error("Execução bloqueada. Resolva os bloqueios listados antes de tentar novamente.")
        raise typer.Exit(ExitCode.BLOCKED)
    if not _confirmed(plan):
        raise typer.Exit(report(CANCELLED))
    raise typer.Exit(_execute(container, plan))


def parse_parameter_values(raw_values: Sequence[str]) -> tuple[tuple[str, str], ...]:
    values: list[tuple[str, str]] = []
    for raw in raw_values:
        name, separator, value = raw.partition(PARAMETER_SEPARATOR)
        if not separator or not name.strip():
            raise DomainValidationError(f"Use --param nome=valor (recebido: {raw!r})")
        values.append((name.strip(), value))
    return tuple(values)


def write_output(stream: OutputStream, chunk: str) -> None:
    style = "stderr" if stream is OutputStream.STDERR else None
    console.out(sanitize(chunk), end="", style=style, highlight=False)


def _confirmed(plan: ExecutionPlan) -> bool:
    if plan.tool.risk_level.weight >= STRONG_CONFIRMATION_RISK.weight:
        return confirm_by_typing(
            plan.tool.name,
            f"Risco {plan.tool.risk_level.value}: digite o nome exato da ferramenta ({plan.tool.name}) para confirmar.",
        )
    return confirm(f"Executar '{sanitize(plan.tool.name)}' com o perfil {plan.profile.slug if plan.profile else ''}?")


def _execute(container: Container, plan: ExecutionPlan) -> ExitCode:
    cancel = CancellationSource()
    print_info("Execução iniciada. Ctrl+C solicita a interrupção do processo.")
    console.rule(style="muted")
    record = run_interruptible(
        lambda: container.executions.execute(plan, confirmed=True, sink=write_output, cancel=cancel),
        cancel,
        lambda: print_warning("\nInterrupção solicitada. Encerrando o processo e seus filhos."),
    )
    console.rule(style="muted")
    console.print(execution_result_view(record))
    structured = structured_result_view(record)
    if structured is not None:
        console.print(structured)
    return _EXIT_CODES.get(record.status, ExitCode.FAILURE)
