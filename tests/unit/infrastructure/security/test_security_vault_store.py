from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from atrox.domain.entities import KdfParameters, LockoutState, VaultHeader
from atrox.domain.errors import VaultNotInitializedError
from atrox.domain.value_objects import DatabaseEncryption
from atrox.infrastructure.security.vault_store import JsonVaultStore

pytestmark = pytest.mark.unit

CREATED_AT = datetime(2026, 4, 1, 8, 30, tzinfo=UTC)


def make_header(lockout: LockoutState | None = None) -> VaultHeader:
    return VaultHeader(
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$c2FsdA$aGFzaA",
        key_salt=bytes(range(32)),
        kdf=KdfParameters(time_cost=2, memory_cost_kib=32_768, parallelism=2),
        encryption=DatabaseEncryption.SQLCIPHER,
        created_at=CREATED_AT,
        updated_at=CREATED_AT + timedelta(hours=1),
        lockout=lockout or LockoutState(),
    )


@pytest.fixture
def store(tmp_path: Path) -> JsonVaultStore:
    return JsonVaultStore(tmp_path / "data" / "vault.json")


def test_missing_vault_is_not_initialized(store: JsonVaultStore) -> None:
    assert not store.exists()
    with pytest.raises(VaultNotInitializedError):
        store.load()


def test_round_trip_preserves_header(store: JsonVaultStore) -> None:
    header = make_header()

    store.save(header)

    assert store.exists()
    assert store.load() == header


def test_round_trip_preserves_lockout_state(store: JsonVaultStore) -> None:
    header = make_header(LockoutState(failed_attempts=7, locked_until=CREATED_AT + timedelta(minutes=5)))

    store.save(header)

    assert store.load().lockout == header.lockout


def test_save_replaces_previous_content_atomically(store: JsonVaultStore) -> None:
    store.save(make_header())
    updated = make_header(LockoutState(failed_attempts=1))

    store.save(updated)

    assert store.load() == updated
    assert [path.name for path in store.path.parent.iterdir()] == ["vault.json"]
