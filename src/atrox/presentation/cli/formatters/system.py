from __future__ import annotations

from rich.console import Group, RenderableType
from rich.table import Table
from rich.text import Text

from atrox.application.settings import AppSettings
from atrox.presentation.cli.diagnostics import DiagnosticsReport, StorageDiagnostics
from atrox.presentation.cli.formatters.common import (
    availability,
    build_table,
    bullet_list,
    key_value_table,
    path_text,
    plain,
    titled_panel,
)
from atrox.presentation.cli.formatters.labs import virtualization_status_view
from atrox.presentation.cli.settings_editor import format_setting, setting_items


def diagnostics_views(report: DiagnosticsReport) -> list[RenderableType]:
    views: list[RenderableType] = [_system_panel(report), _interpreters_table(report)]
    if report.virtualization is not None:
        views.append(virtualization_status_view(report.virtualization))
    if report.problems:
        views.append(titled_panel(bullet_list(report.problems, "warning"), "Pendências", border_style="warning"))
    return views


def settings_table(settings: AppSettings) -> Table:
    table = build_table("Chave", "Valor", title="Configurações")
    for key, value in setting_items(settings):
        table.add_row(Text(key, style="accent"), plain(format_setting(value)))
    return table


def _system_panel(report: DiagnosticsReport) -> RenderableType:
    system = report.system
    rows: list[tuple[str, RenderableType]] = [
        ("ATROX", Text(report.atrox_version)),
        ("Sistema operacional", plain(system.os_name)),
        ("Família", Text(system.os_family)),
        ("Arquitetura", Text(system.architecture)),
        ("Python", Text(system.python_version)),
        ("Interface gráfica (PySide6)", availability(report.gui_available, missing_style="muted")),
        *_storage_rows(report.storage),
    ]
    return titled_panel(Group(key_value_table(rows)), "Diagnóstico do ambiente")


def _storage_rows(storage: StorageDiagnostics | None) -> list[tuple[str, RenderableType]]:
    if storage is None:
        return [("Armazenamento", Text("Não verificado", style="muted"))]
    return [
        ("Configuração", path_text(storage.config_dir)),
        ("Dados", path_text(storage.data_dir)),
        (
            "Senha de acesso",
            Text("Configurada", style="success")
            if storage.initialized
            else Text("Não configurada: execute 'atrox init'", style="warning"),
        ),
        (
            "Criptografia SQLCipher",
            Text("Disponível", style="success")
            if storage.encryption_available
            else Text("Indisponível: o banco seria criado sem criptografia", style="critical"),
        ),
    ]


def _interpreters_table(report: DiagnosticsReport) -> Table:
    table = build_table("Interpretador", "Caminho", title="Interpretadores conhecidos")
    for name, location in report.interpreters:
        table.add_row(
            Text(name, style="bold"),
            path_text(location) if location else Text("Não encontrado", style="muted"),
        )
    return table
