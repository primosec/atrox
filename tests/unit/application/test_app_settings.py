from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from atrox.application.common import AppPaths
from atrox.application.settings import (
    AppSettings,
    BackupSettings,
    ExecutionSettings,
    InterfaceSettings,
    LoggingSettings,
    ScannerSettings,
    SecuritySettings,
    VirtualizationSettings,
)
from atrox.domain.errors import ConfigurationError
from atrox.domain.services import LockoutPolicy


def test_default_settings_are_valid() -> None:
    settings = AppSettings()

    assert settings.interface.theme == "dark"
    assert settings.execution.default_profile == "inspect-only"
    assert not settings.scanner.follow_symlinks


@pytest.mark.parametrize(
    ("factory", "overrides"),
    [
        (InterfaceSettings, {"theme": "neon"}),
        (SecuritySettings, {"idle_lock_minutes": -1}),
        (SecuritySettings, {"idle_lock_minutes": 1_441}),
        (SecuritySettings, {"free_attempts": 0}),
        (SecuritySettings, {"free_attempts": 21}),
        (SecuritySettings, {"lockout_base_seconds": 0}),
        (SecuritySettings, {"lockout_base_seconds": 1_000, "lockout_max_seconds": 900}),
        (SecuritySettings, {"lockout_base_seconds": 10, "lockout_max_seconds": 86_401}),
        (ScannerSettings, {"max_hash_megabytes": 0}),
        (ScannerSettings, {"max_depth": 65}),
        (ScannerSettings, {"rescan_interval_minutes": -1}),
        (ExecutionSettings, {"default_timeout_seconds": 0}),
        (ExecutionSettings, {"max_output_kib": 262_145}),
        (VirtualizationSettings, {"connection_uri": "xen:///system"}),
        (VirtualizationSettings, {"connection_uri": "--readonly"}),
        (LoggingSettings, {"level": "TRACE"}),
        (LoggingSettings, {"max_bytes": 1_024}),
        (LoggingSettings, {"backup_count": 0}),
        (BackupSettings, {"keep_last": 0}),
    ],
)
def test_settings_reject_out_of_range_values(factory: Any, overrides: dict[str, Any]) -> None:
    with pytest.raises(ConfigurationError):
        factory(**overrides)


def test_virtualization_settings_reject_ext_transport_uri() -> None:
    with pytest.raises(ConfigurationError):
        VirtualizationSettings(connection_uri="qemu+ext:///system?command=/tmp/payload")


@pytest.mark.parametrize("uri", ["qemu:///system", "qemu:///session", "qemu+ssh://user@host/system"])
def test_virtualization_settings_accept_qemu_uris(uri: str) -> None:
    assert VirtualizationSettings(connection_uri=uri).connection_uri == uri


def test_security_settings_build_matching_lockout_policy() -> None:
    settings = SecuritySettings(free_attempts=3, lockout_base_seconds=10, lockout_max_seconds=60)

    assert settings.lockout_policy() == LockoutPolicy(free_attempts=3, base_delay_seconds=10, max_delay_seconds=60)


def test_scanner_settings_build_scan_options_in_bytes() -> None:
    settings = ScannerSettings(ignored_names=(".git", "dist"), follow_symlinks=True, max_hash_megabytes=2, max_depth=4)

    options = settings.scan_options()

    assert options.ignored_names == frozenset({".git", "dist"})
    assert options.follow_symlinks
    assert options.max_hash_bytes == 2 * 1_024 * 1_024
    assert options.max_depth == 4


def test_app_paths_derive_all_private_directories(tmp_path: Path) -> None:
    paths = AppPaths(config_dir=tmp_path / "config", data_dir=tmp_path / "data")

    assert paths.config_file == tmp_path / "config" / "config.toml"
    assert paths.database_file == tmp_path / "data" / "atrox.db"
    assert paths.vault_file == tmp_path / "data" / "vault.json"
    assert paths.execution_logs_dir == tmp_path / "data" / "logs" / "executions"
    assert set(paths.private_directories) >= {paths.reports_dir, paths.exports_dir, paths.backups_dir}
