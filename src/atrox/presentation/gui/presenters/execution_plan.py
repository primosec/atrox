from __future__ import annotations

import shlex

from atrox.application.dto import ExecutionPlan
from atrox.presentation.gui.presenters.execution_result import result_channel_text
from atrox.presentation.gui.presenters.formatting import format_bytes
from atrox.presentation.gui.presenters.key_value import KeyValue
from atrox.presentation.gui.presenters.labels import RISK_LABELS
from atrox.presentation.gui.theme import Level, risk_level

UNAVAILABLE = "Indisponível enquanto houver bloqueios"


def command_line(plan: ExecutionPlan) -> str:
    if plan.command is None:
        return UNAVAILABLE
    arguments = plan.command.arguments
    launch_prefix = arguments[: len(arguments) - len(plan.display_arguments)]
    return shlex.join((str(plan.command.executable), *launch_prefix, *plan.display_arguments))


def environment_names(plan: ExecutionPlan) -> str:
    if plan.command is None:
        return UNAVAILABLE
    names = sorted(plan.command.environment)
    return "Ambiente mínimo: " + (", ".join(names) if names else "nenhuma variável")


def describe_plan(plan: ExecutionPlan) -> list[KeyValue]:
    profile = plan.profile
    command = plan.command
    timeout = command.timeout_seconds if command else (profile.timeout_seconds if profile else None)
    output_limit = command.max_output_bytes if command else (profile.max_output_bytes if profile else None)
    mounted = "; ".join(str(path) for path in plan.mounted_paths) or "Nenhuma"
    return [
        KeyValue("Ferramenta", plan.tool.name),
        KeyValue("Perfil", f"{profile.name} ({profile.slug})" if profile else "Nenhum perfil associado"),
        KeyValue("Isolamento", profile.isolation.label if profile else "Indefinido"),
        KeyValue("Executável", str(command.executable) if command else UNAVAILABLE, monospace=True),
        KeyValue("Linha de comando", command_line(plan), monospace=True),
        KeyValue("Argumentos", shlex.join(plan.display_arguments) or "Nenhum", monospace=True),
        KeyValue(
            "Diretório de trabalho",
            str(command.working_directory if command else plan.tool.root_path),
            monospace=True,
        ),
        KeyValue("Ambiente", environment_names(plan), monospace=True),
        KeyValue("Rede", plan.network_policy or "Indefinida"),
        KeyValue("Pastas acessíveis", mounted, monospace=True),
        KeyValue("Timeout", f"{timeout} segundos" if timeout is not None else "Indefinido"),
        KeyValue("Limite de saída", format_bytes(output_limit) if output_limit is not None else "Indefinido"),
        KeyValue("Resultado estruturado", result_channel_text(plan.structured_output)),
        KeyValue("Risco", RISK_LABELS[plan.tool.risk_level], level=risk_level(plan.tool.risk_level)),
        KeyValue("Situação", "Executável" if plan.can_execute else "Bloqueada", level=_situation(plan)),
    ]


def _situation(plan: ExecutionPlan) -> Level:
    return Level.SUCCESS if plan.can_execute else Level.CRITICAL
