from __future__ import annotations

from datetime import UTC, datetime

import pytest

from atrox.application.settings import AppSettings
from atrox.domain.errors import ConfigurationError
from atrox.presentation.cli.formatters.common import format_bytes, format_datetime, format_duration
from atrox.presentation.cli.interactive import split_command_line
from atrox.presentation.cli.sanitizer import sanitize
from atrox.presentation.cli.settings_editor import apply_setting, format_setting, setting_items


def test_apply_setting_parses_types() -> None:
    settings = AppSettings()

    updated = apply_setting(settings, "scanner.follow_symlinks", "sim")
    updated = apply_setting(updated, "scanner.ignored_names", ".git, node_modules ,")
    updated = apply_setting(updated, "logging.level", "DEBUG")

    assert updated.scanner.follow_symlinks is True
    assert updated.scanner.ignored_names == (".git", "node_modules")
    assert updated.logging.level == "DEBUG"
    assert settings.scanner.follow_symlinks is False


def test_apply_setting_rejects_unknown_section() -> None:
    with pytest.raises(ConfigurationError, match="Seção de configuração desconhecida"):
        apply_setting(AppSettings(), "rede.proxy", "x")


def test_setting_items_and_formatting() -> None:
    items = dict(setting_items(AppSettings()))

    assert format_setting(items["backup.automatic"]) == "false"
    assert format_setting(("a", "b")) == "a, b"
    assert "virtualization.connection_uri" in items


def test_sanitize_removes_terminal_control_sequences() -> None:
    hostile = "nome\x1b[31m vermelho\x1b[0m\x07\r\x9b2J\ttab\nlinha"

    assert sanitize(hostile) == "nome vermelho2J\ttab\nlinha"


def test_format_helpers() -> None:
    assert format_bytes(512) == "512 B"
    assert format_bytes(1_572_864) == "1.5 MiB"
    assert format_duration(None) == "-"
    assert format_duration(5.25) == "5.2s"
    assert format_duration(3_725) == "1h 02m 05s"
    assert format_datetime(None) == "-"
    assert format_datetime(datetime(2026, 1, 15, 12, 0, tzinfo=UTC)).startswith("15/01/2026")


def test_split_command_line_posix() -> None:
    assert split_command_line('tools list --search "port scanner"', posix=True) == [
        "tools",
        "list",
        "--search",
        "port scanner",
    ]


def test_split_command_line_keeps_windows_paths() -> None:
    assert split_command_line(r'dirs add "C:\Ferramentas de Teste\recon"', posix=False) == [
        "dirs",
        "add",
        r"C:\Ferramentas de Teste\recon",
    ]
