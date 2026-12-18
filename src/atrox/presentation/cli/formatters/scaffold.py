from __future__ import annotations

import shlex

from rich.console import Group, RenderableType
from rich.text import Text

from atrox.application.dto import ScaffoldReport
from atrox.domain.value_objects import RiskLevel
from atrox.presentation.cli.formatters.common import key_value_table, path_text, plain, risk_text, titled_panel
from atrox.presentation.cli.sanitizer import sanitize

PANEL_TITLE = "Nova ferramenta gerada"
STEPS_TITLE = "Próximos passos"
CRITICAL_NOTICE = (
    "Risco crítico: esta ferramenta nunca executa no host. O perfil sugerido é a VM descartável, que ainda está em "
    "desenvolvimento no ATROX."
)
DESCRIPTION_NOTICE = "Descrição provisória: edite tool.description em atrox-tool.toml antes de catalogar."
VALIDATION_COMMAND = "ruff format --check . && ruff check . && mypy && pytest"


def scaffold_view(report: ScaffoldReport) -> RenderableType:
    blueprint = report.blueprint
    rows: list[tuple[str, RenderableType]] = [
        ("Identificador", plain(str(blueprint.identifier))),
        ("Nome", plain(blueprint.display_name)),
        ("Pasta", path_text(report.location)),
        ("Categoria", plain(blueprint.category)),
        ("Risco base", risk_text(report.risk_level)),
        ("Perfil sugerido", plain(f"{blueprint.suggested_profile} (sugestão, não aprovado)")),
        ("Versão", plain(str(blueprint.version))),
        ("Arquivos", plain("\n".join(str(path) for path in report.files))),
    ]
    sections: list[RenderableType] = [titled_panel(key_value_table(rows), PANEL_TITLE)]
    if report.risk_level is RiskLevel.CRITICAL:
        sections.append(Text(CRITICAL_NOTICE, style="warning"))
    if report.description_pending:
        sections.append(Text(DESCRIPTION_NOTICE, style="warning"))
    sections.append(next_steps_view(report))
    return Group(*sections)


def next_steps(report: ScaffoldReport) -> tuple[str, ...]:
    location = shlex.quote(str(report.location))
    steps: list[str] = []
    if not report.root_monitored:
        steps.append(f"Monitore a pasta raiz: atrox dirs add {shlex.quote(str(report.root))}")
    steps.extend(
        (
            f"Implemente main.py, README.md e os parâmetros em atrox-tool.toml, em {location}",
            f"Valide na pasta da ferramenta: cd {location} && {VALIDATION_COMMAND}",
            "Catalogue sem executar nada: atrox scan",
            "Revise o código e aprove o perfil: atrox tools approve <ID>",
            "Execute com plano e confirmação: atrox run <ID> --param target=exemplo",
        )
    )
    return tuple(steps)


def next_steps_view(report: ScaffoldReport) -> RenderableType:
    text = Text()
    for index, step in enumerate(next_steps(report), start=1):
        if index > 1:
            text.append("\n")
        text.append(f"{index}. {sanitize(step)}")
    return titled_panel(text, STEPS_TITLE, border_style="muted")
