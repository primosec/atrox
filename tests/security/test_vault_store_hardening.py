from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from atrox.domain.entities import KdfParameters, VaultHeader
from atrox.domain.errors import ConfigurationError
from atrox.domain.value_objects import DatabaseEncryption
from atrox.infrastructure.security.vault_codec import encode_vault
from atrox.infrastructure.security.vault_store import MAX_VAULT_BYTES, JsonVaultStore

pytestmark = pytest.mark.security


def valid_document() -> dict[str, object]:
    now = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    header = VaultHeader(
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$c2FsdA$aGFzaA",
        key_salt=b"\x02" * 32,
        kdf=KdfParameters(),
        encryption=DatabaseEncryption.SQLCIPHER,
        created_at=now,
        updated_at=now,
    )
    document: dict[str, object] = json.loads(encode_vault(header))
    return document


def with_changes(**changes: object) -> dict[str, object]:
    document = valid_document()
    document.update(changes)
    return document


def without(key: str) -> dict[str, object]:
    document = valid_document()
    del document[key]
    return document


@pytest.fixture
def store(tmp_path: Path) -> JsonVaultStore:
    return JsonVaultStore(tmp_path / "vault.json")


def write(store: JsonVaultStore, content: str | bytes) -> None:
    payload = content.encode("utf-8") if isinstance(content, str) else content
    store.path.write_bytes(payload)


@pytest.mark.parametrize(
    "document",
    [
        with_changes(format_version=99),
        with_changes(format_version="1"),
        with_changes(format_version=True),
        with_changes(password_hash=""),
        with_changes(password_hash=123),
        with_changes(key_salt="não é base64!"),
        with_changes(key_salt="AAAA"),
        with_changes(encryption="rot13"),
        with_changes(created_at="ontem"),
        with_changes(created_at="2026-05-01T10:00:00"),
        with_changes(kdf={"time_cost": 0, "memory_cost_kib": 1, "parallelism": 1, "key_length": 32, "version": 1}),
        with_changes(kdf="t=3"),
        with_changes(lockout={"failed_attempts": -1, "locked_until": None}),
        with_changes(lockout={"failed_attempts": 1, "locked_until": 5}),
        without("password_hash"),
        without("lockout"),
    ],
)
def test_malformed_documents_are_rejected(store: JsonVaultStore, document: dict[str, object]) -> None:
    write(store, json.dumps(document))

    with pytest.raises(ConfigurationError, match="Arquivo de cofre inválido"):
        store.load()


@pytest.mark.parametrize("content", ["", "{", "[]", "null", '"texto"'])
def test_non_object_json_is_rejected(store: JsonVaultStore, content: str) -> None:
    write(store, content)

    with pytest.raises(ConfigurationError, match="Arquivo de cofre inválido"):
        store.load()


def test_invalid_utf8_is_rejected(store: JsonVaultStore) -> None:
    write(store, b"\xff\xfe\x00")

    with pytest.raises(ConfigurationError, match="Arquivo de cofre inválido"):
        store.load()


def test_oversized_file_is_rejected(store: JsonVaultStore) -> None:
    write(store, " " * (MAX_VAULT_BYTES + 1))

    with pytest.raises(ConfigurationError, match="Arquivo de cofre inválido"):
        store.load()


def test_directory_in_place_of_vault_is_rejected(store: JsonVaultStore) -> None:
    store.path.mkdir()

    assert not store.exists()
    with pytest.raises(ConfigurationError):
        store.load()


def test_document_does_not_contain_derived_key_material(store: JsonVaultStore) -> None:
    write(store, json.dumps(valid_document()))
    store.save(store.load())

    saved = json.loads(store.path.read_text(encoding="utf-8"))

    assert set(saved) == {
        "created_at",
        "encryption",
        "format_version",
        "kdf",
        "key_salt",
        "lockout",
        "password_hash",
        "updated_at",
    }
