from __future__ import annotations

from collections.abc import Mapping

from atrox.domain.entities import ExecutionProfile, ReportReference, WatchedDirectory
from atrox.domain.value_objects import IsolationLevel
from atrox.presentation.gui.models.record_table_model import Column
from atrox.presentation.gui.presenters.formatting import format_bytes, format_datetime, timestamp_key
from atrox.presentation.gui.presenters.labels import yes_no
from atrox.presentation.gui.theme import Level

DIRECTORY_COLUMNS: tuple[Column[WatchedDirectory], ...] = (
    Column("Caminho", lambda directory: str(directory.path), monospace=True),
    Column("Ativo", lambda directory: yes_no(directory.enabled)),
    Column(
        "Adicionado em",
        lambda directory: format_datetime(directory.added_at, ""),
        lambda directory: timestamp_key(directory.added_at),
    ),
)


def _profile_level(profile: ExecutionProfile) -> Level:
    if profile.isolation is IsolationLevel.HOST:
        return Level.WARNING
    if profile.isolation is IsolationLevel.NONE:
        return Level.NEUTRAL
    return Level.ACCENT


PROFILE_COLUMNS: tuple[Column[ExecutionProfile], ...] = (
    Column("Perfil", lambda profile: profile.name),
    Column("Identificador", lambda profile: profile.slug, monospace=True),
    Column("Isolamento", lambda profile: profile.isolation.label, level=_profile_level),
    Column("Rede", lambda profile: "Permitida" if profile.network_allowed else "Bloqueada"),
    Column("Timeout", lambda profile: f"{profile.timeout_seconds}s", lambda profile: profile.timeout_seconds),
    Column(
        "Limite de saída",
        lambda profile: format_bytes(profile.max_output_bytes),
        lambda profile: profile.max_output_bytes,
    ),
    Column("Interpretadores", lambda profile: ", ".join(sorted(profile.allowed_interpreters))),
    Column("Ativo", lambda profile: yes_no(profile.enabled)),
)


def report_columns(tool_names: Mapping[int, str]) -> tuple[Column[ReportReference], ...]:
    return (
        Column("Título", lambda report: report.title),
        Column(
            "Data",
            lambda report: format_datetime(report.created_at),
            lambda report: timestamp_key(report.created_at),
        ),
        Column(
            "Ferramenta",
            lambda report: tool_names.get(report.tool_id, "") if report.tool_id is not None else "",
        ),
        Column("Execução", lambda report: str(report.execution_id or "")),
        Column("Escopo", lambda report: report.scope),
        Column("Ambiente", lambda report: report.environment),
    )
