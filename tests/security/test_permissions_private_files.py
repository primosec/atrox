from __future__ import annotations

import os
import stat
from datetime import UTC, datetime
from pathlib import Path

import pytest

from atrox.application.common import AppPaths
from atrox.application.settings import AppSettings
from atrox.domain.entities import KdfParameters, VaultHeader
from atrox.domain.value_objects import DatabaseEncryption
from atrox.infrastructure.config.toml_settings_store import TomlSettingsStore
from atrox.infrastructure.persistence.gateway import SqliteDatabaseGateway
from atrox.infrastructure.platform.paths import ensure_private_directories
from atrox.infrastructure.security.vault_store import JsonVaultStore

pytestmark = [
    pytest.mark.security,
    pytest.mark.skipif(os.name != "posix", reason="Permissões POSIX não se aplicam a esta plataforma"),
]


def mode_of(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def test_private_directories_are_owner_only(tmp_path: Path) -> None:
    paths = AppPaths(config_dir=tmp_path / "config", data_dir=tmp_path / "data")

    ensure_private_directories(paths)

    assert all(mode_of(directory) == 0o700 for directory in paths.private_directories)


def test_existing_directories_are_tightened(tmp_path: Path) -> None:
    paths = AppPaths(config_dir=tmp_path / "config", data_dir=tmp_path / "data")
    paths.data_dir.mkdir(mode=0o755)
    paths.data_dir.chmod(0o755)

    ensure_private_directories(paths)

    assert mode_of(paths.data_dir) == 0o700


def test_database_and_backups_are_owner_only(tmp_path: Path) -> None:
    database_path = tmp_path / "data" / "atrox.db"
    database = SqliteDatabaseGateway(database_path).create(None)
    backup = tmp_path / "data" / "backups" / "backup.db"

    database.backup_to(backup)
    database.restore_from(backup)
    database.close()

    safety_copy = next(database_path.parent.glob("atrox.db.pre-restore-*"))
    assert mode_of(database_path) == 0o600
    assert mode_of(backup) == 0o600
    assert mode_of(safety_copy) == 0o600
    assert mode_of(database_path.parent) == 0o700


def test_open_tightens_database_permissions(tmp_path: Path) -> None:
    database_path = tmp_path / "data" / "atrox.db"
    SqliteDatabaseGateway(database_path).create(None).close()
    database_path.chmod(0o644)

    SqliteDatabaseGateway(database_path).open(None).close()

    assert mode_of(database_path) == 0o600


def test_vault_and_settings_files_are_owner_only(tmp_path: Path) -> None:
    now = datetime.now(UTC)
    vault = JsonVaultStore(tmp_path / "data" / "vault.json")
    settings = TomlSettingsStore(tmp_path / "config" / "config.toml")

    vault.save(
        VaultHeader(
            password_hash="$argon2id$v=19$m=65536,t=3,p=4$c2FsdA$aGFzaA",
            key_salt=b"\x01" * 32,
            kdf=KdfParameters(),
            encryption=DatabaseEncryption.NONE,
            created_at=now,
            updated_at=now,
        )
    )
    settings.save(AppSettings())

    assert mode_of(vault.path) == 0o600
    assert mode_of(settings.path) == 0o600
    assert mode_of(vault.path.parent) == 0o700
    assert mode_of(settings.path.parent) == 0o700
