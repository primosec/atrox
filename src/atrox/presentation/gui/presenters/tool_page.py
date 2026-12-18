from __future__ import annotations

from datetime import datetime

from atrox.application.dto import ToolOverview
from atrox.domain.entities import ExecutionProfile, ExecutionRecord
from atrox.domain.value_objects import IntegrityStatus, ResultStatus, ToolState
from atrox.presentation.gui.presenters.formatting import (
    NOT_INFORMED,
    format_datetime,
    format_duration,
    format_hash,
    text_or,
)
from atrox.presentation.gui.presenters.key_value import KeyValue
from atrox.presentation.gui.presenters.labels import LANGUAGE_LABELS, STATUS_LABELS
from atrox.presentation.gui.theme import Level

BREADCRUMB_ROOT = "ATROX / Ferramentas"
NO_PROFILE = "Nenhum"
UNKNOWN_APPROVAL_DATE = "data não registrada"
NO_OUTPUT = "Nenhuma saída registrada."
NO_EXECUTION = "Nenhuma execução registrada."
RESULT_NOT_CAPTURED = "A última execução não capturou resultado estruturado: [output] ainda não estava declarado."

STATE_LEVELS: dict[ToolState, Level] = {
    ToolState.REVIEWED: Level.SUCCESS,
    ToolState.PENDING_REVIEW: Level.WARNING,
    ToolState.CHANGED: Level.CRITICAL,
    ToolState.UNAVAILABLE: Level.CRITICAL,
    ToolState.INCOMPATIBLE: Level.WARNING,
    ToolState.DISABLED: Level.NEUTRAL,
}

INTEGRITY_LEVELS: dict[IntegrityStatus, Level] = {
    IntegrityStatus.VERIFIED: Level.SUCCESS,
    IntegrityStatus.CHANGED: Level.CRITICAL,
    IntegrityStatus.NOT_REVIEWED: Level.WARNING,
    IntegrityStatus.MISSING: Level.CRITICAL,
    IntegrityStatus.NO_ENTRYPOINT: Level.WARNING,
    IntegrityStatus.UNVERIFIABLE: Level.CRITICAL,
}

_UNAVAILABLE_STEPS: dict[IntegrityStatus, str] = {
    IntegrityStatus.NO_ENTRYPOINT: "Defina o arquivo de entrada em Editar metadados.",
    IntegrityStatus.MISSING: "Confira se os arquivos da ferramenta ainda existem e rode a indexação novamente.",
}
_UNVERIFIABLE_STEP = (
    "Confira as permissões do arquivo de entrada e o limite de tamanho para hash nas configurações do scanner."
)


def breadcrumb(overview: ToolOverview) -> str:
    return f"{BREADCRUMB_ROOT} / {overview.tool.name}"


def overview_rows(overview: ToolOverview) -> list[KeyValue]:
    tool = overview.tool
    details = overview.details
    return [
        KeyValue("Estado", overview.state.label, level=STATE_LEVELS[overview.state]),
        KeyValue("Descrição", text_or(tool.description)),
        KeyValue("Linguagem", LANGUAGE_LABELS[tool.language]),
        KeyValue("Categoria", details.category.name if details.category else "Sem categoria"),
        KeyValue("Versão", text_or(tool.version)),
        KeyValue("Integridade", integrity_text(overview), level=INTEGRITY_LEVELS[overview.integrity]),
        KeyValue("Hash catalogado", format_hash(tool.content_hash), monospace=True),
        KeyValue("Perfil", profile_text(overview)),
        KeyValue("ATROX mínimo", str(tool.minimum_atrox_version) if tool.minimum_atrox_version else NOT_INFORMED),
        KeyValue("Caminho", str(tool.root_path), monospace=True),
        KeyValue(
            "Arquivo de entrada",
            str(tool.entrypoint) if tool.entrypoint else NOT_INFORMED,
            monospace=True,
        ),
    ]


def integrity_text(overview: ToolOverview) -> str:
    reference = overview.tool.content_hash or overview.current_hash
    if reference is None:
        return overview.integrity.label
    return f"{overview.integrity.label} ({reference.algorithm}:{reference.short}...)"


def profile_text(overview: ToolOverview) -> str:
    return approved_profile_text(overview.details.profile, overview.tool.profile_approved_at)


def approved_profile_text(profile: ExecutionProfile | None, approved_at: datetime | None) -> str:
    if profile is None:
        return NO_PROFILE
    when = format_datetime(approved_at) if approved_at else UNKNOWN_APPROVAL_DATE
    return f"{profile.name} ({profile.slug}), aprovado em {when}"


def suggestion_text(overview: ToolOverview) -> str:
    suggested = overview.details.suggested_profile
    if suggested is None or not overview.awaits_approval:
        return ""
    return f"Perfil sugerido pelo manifesto: {suggested.slug}. Não aprovado; revise o código antes de aprovar."


def next_step(overview: ToolOverview) -> tuple[str, Level]:
    level = STATE_LEVELS[overview.state]
    match overview.state:
        case ToolState.DISABLED:
            return "Ferramenta desativada. Ative em Editar metadados para executar.", level
        case ToolState.UNAVAILABLE:
            return _UNAVAILABLE_STEPS.get(overview.integrity, _UNVERIFIABLE_STEP), level
        case ToolState.CHANGED:
            return (
                "O arquivo de entrada mudou desde a revisão. Revise o código, rode a indexação e aprove o perfil "
                "novamente.",
                level,
            )
        case ToolState.PENDING_REVIEW if overview.awaits_approval:
            return "Revise o código e use Revisar e aprovar para aceitar o perfil sugerido.", level
        case ToolState.PENDING_REVIEW:
            return "Revise o código e associe um perfil em Perfil de execução.", level
        case ToolState.INCOMPATIBLE:
            return f"Atualize o ATROX para a versão {overview.tool.minimum_atrox_version} ou superior.", level
        case ToolState.REVIEWED:
            return "Ferramenta revisada. Preencha os parâmetros e revise o plano antes de executar.", level


def last_execution_rows(record: ExecutionRecord | None) -> list[KeyValue]:
    if record is None:
        return [KeyValue("Execução", "Nenhuma execução registrada")]
    return [
        KeyValue("Execução", f"#{record.id}"),
        KeyValue("Status", STATUS_LABELS[record.status]),
        KeyValue("Código de saída", NOT_INFORMED if record.exit_code is None else str(record.exit_code)),
        KeyValue("Início", format_datetime(record.started_at)),
        KeyValue("Duração", format_duration(record.duration_seconds)),
        KeyValue("Log", str(record.log_path) if record.log_path else NOT_INFORMED, monospace=True),
    ]


def shows_result(overview: ToolOverview) -> bool:
    record = overview.last_execution
    declared_now = overview.tool.output_format is not None
    return declared_now or (record is not None and record.result_status is not ResultStatus.NOT_DECLARED)


def result_placeholder(overview: ToolOverview) -> str | None:
    record = overview.last_execution
    if record is None:
        return NO_EXECUTION
    if record.result_status is ResultStatus.NOT_DECLARED:
        return RESULT_NOT_CAPTURED
    return None


def output_text(overview: ToolOverview) -> str:
    return "\n".join(overview.last_output) if overview.last_output else NO_OUTPUT
