from __future__ import annotations

import os
import stat
from datetime import UTC, datetime
from pathlib import Path

import pytest

from installer.errors import CorruptedStateError
from installer.models import DistributionFormat, InterfaceMode, OsFamily
from installer.state import InstallState, InstallStateStore

pytestmark = pytest.mark.unit


def _state() -> InstallState:
    return InstallState(
        mode=InterfaceMode.GUI,
        distribution=DistributionFormat.BINARY,
        os_family=OsFamily.LINUX,
        created_at=datetime(2026, 12, 17, 15, 30, tzinfo=UTC),
        python="/usr/bin/python3.14",
        venv="/opt/atrox/.venv",
        binary='/opt/at"rox/dist/atrox-gui/atrox-gui',
        shortcut="/home/analista/.local/share/applications/atrox.desktop",
    )


def test_missing_state_file_returns_none(tmp_path: Path) -> None:
    assert InstallStateStore(tmp_path / ".atrox" / "install.toml").load() is None


def test_state_round_trip(tmp_path: Path) -> None:
    store = InstallStateStore(tmp_path / ".atrox" / "install.toml")

    store.save(_state())

    assert store.load() == _state()


@pytest.mark.skipif(os.name != "posix", reason="permissões POSIX")
def test_state_file_and_directory_are_private(tmp_path: Path) -> None:
    path = tmp_path / ".atrox" / "install.toml"

    InstallStateStore(path).save(_state())

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


def test_state_file_uses_documented_keys(tmp_path: Path) -> None:
    path = tmp_path / "install.toml"

    InstallStateStore(path).save(_state())

    content = path.read_text(encoding="utf-8")
    for key in ("version", "mode", "format", "os", "created_at", "python", "venv", "binary"):
        assert f"{key} = " in content


def test_invalid_toml_raises_corrupted_state(tmp_path: Path) -> None:
    path = tmp_path / "install.toml"
    path.write_text("mode = ", encoding="utf-8")

    with pytest.raises(CorruptedStateError):
        InstallStateStore(path).load()


def test_unknown_schema_version_is_rejected() -> None:
    table = {**_state().to_table(), "version": 99}

    with pytest.raises(CorruptedStateError, match="não suportada"):
        InstallState.from_table(table)


def test_invalid_mode_is_rejected() -> None:
    table = {**_state().to_table(), "mode": "web"}

    with pytest.raises(CorruptedStateError):
        InstallState.from_table(table)


def test_naive_timestamp_is_rejected() -> None:
    table = {**_state().to_table(), "created_at": "2026-12-17T15:30:00"}

    with pytest.raises(CorruptedStateError, match="fuso"):
        InstallState.from_table(table)


def test_optional_fields_default_to_empty() -> None:
    table = _state().to_table()
    del table["binary"]
    del table["shortcut"]

    state = InstallState.from_table(table)

    assert (state.binary, state.shortcut) == ("", "")
