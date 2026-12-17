from __future__ import annotations

import tomllib
from dataclasses import replace
from pathlib import Path

import pytest

from atrox.application.settings import (
    AppSettings,
    BackupSettings,
    InterfaceSettings,
    LoggingSettings,
    ScannerSettings,
    SecuritySettings,
)
from atrox.domain.errors import ConfigurationError
from atrox.infrastructure.config.toml_settings_store import TomlSettingsStore

pytestmark = pytest.mark.unit


@pytest.fixture
def store(tmp_path: Path) -> TomlSettingsStore:
    return TomlSettingsStore(tmp_path / "config" / "config.toml")


def write(store: TomlSettingsStore, content: str) -> None:
    store.path.parent.mkdir(parents=True, exist_ok=True)
    store.path.write_text(content, encoding="utf-8")


def test_missing_file_returns_defaults_without_creating_it(store: TomlSettingsStore) -> None:
    assert store.load() == AppSettings()
    assert not store.path.exists()


def test_round_trip_preserves_custom_values(store: TomlSettingsStore) -> None:
    settings = replace(
        AppSettings(),
        interface=InterfaceSettings(theme="light", language="en_US", close_to_tray=True),
        security=SecuritySettings(idle_lock_minutes=3, free_attempts=4),
        scanner=ScannerSettings(ignored_names=(".git", "segredos"), follow_symlinks=True, max_depth=5),
        logging=LoggingSettings(level="DEBUG"),
        backup=BackupSettings(automatic=True, keep_last=3),
    )

    store.save(settings)

    assert store.load() == settings


def test_saved_file_is_valid_toml_with_all_sections(store: TomlSettingsStore) -> None:
    store.save(AppSettings())

    document = tomllib.loads(store.path.read_text(encoding="utf-8"))

    assert set(document) == {"interface", "security", "scanner", "execution", "virtualization", "logging", "backup"}
    assert isinstance(document["scanner"]["ignored_names"], list)


def test_partial_file_merges_with_defaults(store: TomlSettingsStore) -> None:
    write(store, '[interface]\ntheme = "light"\n')

    loaded = store.load()

    assert loaded.interface.theme == "light"
    assert loaded.interface.language == InterfaceSettings().language
    assert loaded.security == SecuritySettings()


def test_unknown_sections_and_keys_are_ignored(store: TomlSettingsStore) -> None:
    write(store, '[futuro]\nx = 1\n\n[interface]\nnovo = true\ntheme = "dark"\n')

    assert store.load() == AppSettings()


@pytest.mark.parametrize(
    ("content", "key"),
    [
        ('[security]\nidle_lock_minutes = "dez"\n', "security.idle_lock_minutes"),
        ("[security]\nidle_lock_minutes = true\n", "security.idle_lock_minutes"),
        ("[scanner]\nfollow_symlinks = 1\n", "scanner.follow_symlinks"),
        ('[scanner]\nignored_names = [".git", 3]\n', "scanner.ignored_names"),
        ('[scanner]\nignored_names = ".git"\n', "scanner.ignored_names"),
        ('[interface]\ntheme = "neon"\n', "interface.theme"),
        ('[logging]\nlevel = "TRACE"\n', "logging.level"),
        ("[virtualization]\nconnection_uri = 42\n", "virtualization.connection_uri"),
    ],
)
def test_type_errors_name_the_offending_key(store: TomlSettingsStore, content: str, key: str) -> None:
    write(store, content)

    with pytest.raises(ConfigurationError, match=f"'{key}'"):
        store.load()


def test_domain_validation_errors_name_the_section(store: TomlSettingsStore) -> None:
    write(store, "[scanner]\nmax_depth = 999\n")

    with pytest.raises(ConfigurationError, match=r"\[scanner\].*Profundidade máxima inválida"):
        store.load()


def test_section_must_be_a_table(store: TomlSettingsStore) -> None:
    write(store, "security = 5\n")

    with pytest.raises(ConfigurationError, match=r"\[security\]"):
        store.load()


def test_malformed_toml_is_rejected(store: TomlSettingsStore) -> None:
    write(store, "[interface\ntheme = \n")

    with pytest.raises(ConfigurationError, match="Arquivo de configuração inválido"):
        store.load()


def test_non_utf8_file_is_rejected(store: TomlSettingsStore) -> None:
    store.path.parent.mkdir(parents=True)
    store.path.write_bytes(b"\xff\xfe[interface]")

    with pytest.raises(ConfigurationError, match="UTF-8"):
        store.load()
