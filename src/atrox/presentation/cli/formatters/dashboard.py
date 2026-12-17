from __future__ import annotations

from collections.abc import Mapping

from rich.console import RenderableType
from rich.table import Table
from rich.text import Text

from atrox.application.dto import DashboardSnapshot, DatabaseStatus
from atrox.domain.entities import ExecutionProfile
from atrox.domain.value_objects import DatabaseEncryption
from atrox.presentation.cli.formatters.activity import audit_table
from atrox.presentation.cli.formatters.common import (
    build_table,
    bullet_list,
    format_bytes,
    format_datetime,
    key_value_table,
    path_text,
    plain,
    risk_text,
    titled_panel,
)
from atrox.presentation.cli.formatters.executions import executions_table
from atrox.presentation.cli.formatters.reports import reports_table


def dashboard_views(
    snapshot: DashboardSnapshot,
    tool_names: Mapping[int, str],
    profiles: Mapping[int, ExecutionProfile],
) -> list[RenderableType]:
    views: list[RenderableType] = [_summary_panel(snapshot)]
    if snapshot.warnings:
        views.append(titled_panel(bullet_list(snapshot.warnings, "warning"), "Alertas", border_style="warning"))
    if snapshot.tools_by_category:
        views.append(_categories_table(snapshot))
    if snapshot.favorites:
        views.append(_favorites_table(snapshot))
    if snapshot.recent_executions:
        views.append(executions_table(snapshot.recent_executions, tool_names, profiles, title="Últimas execuções"))
    if snapshot.recent_reports:
        views.append(reports_table(snapshot.recent_reports, title="Últimos relatórios"))
    if snapshot.recent_audit:
        views.append(audit_table(snapshot.recent_audit, title="Eventos recentes de auditoria"))
    return views


def _summary_panel(snapshot: DashboardSnapshot) -> RenderableType:
    rows = [
        ("Ferramentas cadastradas", Text(str(snapshot.total_tools), style="bold")),
        ("Execuções em andamento", Text(str(snapshot.running_executions))),
        ("Laboratórios cadastrados", Text(str(snapshot.labs_count))),
        *_database_rows(snapshot.database),
        ("Atualizado em", Text(format_datetime(snapshot.generated_at))),
    ]
    return titled_panel(key_value_table(rows), "Painel ATROX")


def _database_rows(status: DatabaseStatus) -> list[tuple[str, RenderableType]]:
    encrypted = status.info.encryption is DatabaseEncryption.SQLCIPHER
    return [
        ("Banco de dados", path_text(status.info.path)),
        (
            "Criptografia",
            Text("SQLCipher ativo", style="success") if encrypted else Text("Sem criptografia", style="critical"),
        ),
        (
            "Integridade",
            Text("Íntegro", style="success") if status.integrity_ok else Text("Falha na verificação", style="critical"),
        ),
        ("Tamanho", Text(format_bytes(status.info.size_bytes))),
        ("Versão do esquema", Text(str(status.info.schema_version))),
        (
            "Último backup",
            Text(format_datetime(status.last_backup_at))
            if status.last_backup_at
            else Text("Nenhum backup registrado", style="warning"),
        ),
    ]


def _categories_table(snapshot: DashboardSnapshot) -> Table:
    table = build_table("Categoria", "Ferramentas", title="Ferramentas por categoria")
    for item in snapshot.tools_by_category:
        table.add_row(plain(item.category), str(item.count))
    return table


def _favorites_table(snapshot: DashboardSnapshot) -> Table:
    table = build_table("ID", "Nome", "Linguagem", "Risco", title="Favoritas")
    for tool in snapshot.favorites:
        table.add_row(str(tool.id), plain(tool.name, style="bold"), tool.language.value, risk_text(tool.risk_level))
    return table
