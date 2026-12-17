from __future__ import annotations

import logging
from dataclasses import replace

import pytest

from atrox.application.common import AppPaths
from atrox.application.session import SessionState
from atrox.domain.entities import ExecutionRecord
from atrox.domain.errors import (
    AccountLockedError,
    DatabaseCorruptedError,
    DomainValidationError,
    InvalidCredentialsError,
    NotAuthenticatedError,
    VaultAlreadyInitializedError,
    VaultNotInitializedError,
    WeakPasswordError,
)
from atrox.domain.services import DEFAULT_CATEGORIES, DEFAULT_EXECUTION_PROFILES
from atrox.domain.value_objects import AuditEventType, DatabaseEncryption, ExecutionStatus
from tests.fakes import (
    DEFAULT_NOW,
    OTHER_STRONG_PASSWORD,
    STRONG_PASSWORD,
    FakeKeyDeriver,
    FixedClock,
    InMemoryUnitOfWork,
    ServiceGraph,
    build_fake_infrastructure,
    build_service_graph,
)

WRONG_PASSWORD = "Senha-Errada-123"


def _audit_types(graph: ServiceGraph) -> list[AuditEventType]:
    return [event.event_type for event in graph.audit.recent(200)]


def _fail_login(graph: ServiceGraph, times: int) -> None:
    for _ in range(times):
        with pytest.raises(InvalidCredentialsError):
            graph.auth.login(WRONG_PASSWORD)


@pytest.fixture
def logged_out(app: ServiceGraph) -> ServiceGraph:
    app.auth.logout()
    return app


@pytest.fixture
def plain_services(app_paths: AppPaths, clock: FixedClock) -> ServiceGraph:
    return build_service_graph(build_fake_infrastructure(app_paths, clock=clock, encryption_available=False))


def test_is_initialized_reflects_vault_presence(services: ServiceGraph) -> None:
    before = services.auth.is_initialized

    services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)

    assert not before
    assert services.auth.is_initialized


def test_initialize_creates_encrypted_vault_and_opens_session(services: ServiceGraph) -> None:
    services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)

    header = services.infra.vault.load()
    assert header.password_hash == "fake$" + STRONG_PASSWORD
    assert header.encryption is DatabaseEncryption.SQLCIPHER
    assert len(header.key_salt) == 32
    assert header.created_at == header.updated_at == DEFAULT_NOW
    assert services.session.state is SessionState.ACTIVE


def test_initialize_derives_database_key_from_password_and_salt(services: ServiceGraph) -> None:
    services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)

    header = services.infra.vault.load()
    assert services.infra.gateway.created_keys == [FakeKeyDeriver.expected_key(STRONG_PASSWORD, header.key_salt)]


def test_initialize_wipes_derived_key_after_use(services: ServiceGraph) -> None:
    services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)

    assert services.infra.key_deriver.issued
    assert services.infra.key_deriver.all_issued_wiped


def test_initialize_seeds_default_categories_and_profiles(services: ServiceGraph) -> None:
    services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)

    assert len(services.catalog.categories()) == len(DEFAULT_CATEGORIES)
    assert len(services.catalog.profiles()) == len(DEFAULT_EXECUTION_PROFILES)


def test_initialize_records_audit_with_encryption_mode(services: ServiceGraph) -> None:
    services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)

    events = services.audit.recent(10)
    assert [event.event_type for event in events] == [AuditEventType.VAULT_INITIALIZED]
    assert events[0].details["encryption"] == "sqlcipher"


def test_initialize_rejects_mismatched_confirmation(services: ServiceGraph) -> None:
    with pytest.raises(DomainValidationError, match="não conferem"):
        services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD + "x")

    assert not services.infra.vault.exists()
    assert not services.infra.gateway.exists()


def test_initialize_rejects_weak_password_without_side_effects(services: ServiceGraph) -> None:
    with pytest.raises(WeakPasswordError):
        services.auth.initialize("curta", "curta")

    assert not services.infra.vault.exists()
    assert not services.infra.gateway.exists()
    assert services.session.state is SessionState.CLOSED


def test_initialize_twice_is_rejected(app: ServiceGraph) -> None:
    with pytest.raises(VaultAlreadyInitializedError):
        app.auth.initialize(OTHER_STRONG_PASSWORD, OTHER_STRONG_PASSWORD)


def test_initialize_refuses_when_database_exists_without_vault(services: ServiceGraph) -> None:
    services.infra.gateway.create(None)

    with pytest.raises(VaultAlreadyInitializedError):
        services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)


def test_initialize_without_encryption_support_uses_plain_database(plain_services: ServiceGraph) -> None:
    plain_services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)

    assert plain_services.infra.vault.load().encryption is DatabaseEncryption.NONE
    assert plain_services.infra.gateway.created_keys == [None]
    assert plain_services.infra.key_deriver.issued == []
    assert not plain_services.auth.encryption_available


def test_login_without_encryption_opens_database_without_key(plain_services: ServiceGraph) -> None:
    plain_services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)
    plain_services.auth.logout()

    plain_services.auth.login(STRONG_PASSWORD)

    assert plain_services.infra.gateway.opened_keys == [None]
    assert plain_services.session.state is SessionState.ACTIVE


def test_login_before_initialization_is_rejected(services: ServiceGraph) -> None:
    with pytest.raises(VaultNotInitializedError):
        services.auth.login(STRONG_PASSWORD)


def test_login_opens_database_with_same_key_and_wipes_it(logged_out: ServiceGraph) -> None:
    logged_out.auth.login(STRONG_PASSWORD)

    assert logged_out.infra.gateway.opened_keys == logged_out.infra.gateway.created_keys
    assert logged_out.infra.key_deriver.all_issued_wiped
    assert logged_out.session.state is SessionState.ACTIVE


def test_login_records_success_audit(logged_out: ServiceGraph) -> None:
    logged_out.auth.login(STRONG_PASSWORD)

    latest = logged_out.audit.recent(1)[0]
    assert latest.event_type is AuditEventType.LOGIN_SUCCEEDED
    assert latest.details["interrupted_executions"] == "0"


def test_login_marks_running_executions_as_interrupted(app: ServiceGraph) -> None:
    with app.session.unit_of_work() as uow:
        uow.executions.add(
            ExecutionRecord(tool_id=1, profile_id=1, status=ExecutionStatus.RUNNING, started_at=DEFAULT_NOW)
        )
        uow.commit()
    app.auth.logout()

    app.auth.login(STRONG_PASSWORD)

    assert app.audit.recent(1)[0].details["interrupted_executions"] == "1"
    assert app.executions.history()[0].status is not ExecutionStatus.RUNNING


def test_login_with_wrong_password_raises_and_counts_attempt(logged_out: ServiceGraph) -> None:
    with pytest.raises(InvalidCredentialsError):
        logged_out.auth.login(WRONG_PASSWORD)

    assert logged_out.infra.vault.load().lockout.failed_attempts == 1
    assert logged_out.session.state is SessionState.CLOSED


def test_login_with_wrong_password_emits_failure_audit_log(
    logged_out: ServiceGraph, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="atrox.audit"), pytest.raises(InvalidCredentialsError):
        logged_out.auth.login(WRONG_PASSWORD)

    assert AuditEventType.LOGIN_FAILED.value in caplog.text
    assert WRONG_PASSWORD not in caplog.text


def test_login_failures_within_free_attempts_do_not_lock(logged_out: ServiceGraph) -> None:
    _fail_login(logged_out, 4)

    assert logged_out.auth.lockout_remaining_seconds() == 0


def test_login_fifth_failure_locks_account(logged_out: ServiceGraph, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="atrox.audit"):
        _fail_login(logged_out, 5)

    assert logged_out.auth.lockout_remaining_seconds() == 30
    assert AuditEventType.ACCOUNT_LOCKED.value in caplog.text


def test_login_while_locked_raises_with_remaining_seconds_even_for_correct_password(
    logged_out: ServiceGraph,
) -> None:
    _fail_login(logged_out, 5)
    logged_out.infra.clock.advance(seconds=12)

    with pytest.raises(AccountLockedError) as raised:
        logged_out.auth.login(STRONG_PASSWORD)

    assert raised.value.retry_after_seconds == 18
    assert logged_out.session.state is SessionState.CLOSED


def test_login_while_locked_does_not_verify_password(logged_out: ServiceGraph) -> None:
    _fail_login(logged_out, 5)
    verifications = logged_out.infra.password_hasher.verify_calls

    with pytest.raises(AccountLockedError):
        logged_out.auth.login(WRONG_PASSWORD)

    assert logged_out.infra.password_hasher.verify_calls == verifications
    assert logged_out.infra.vault.load().lockout.failed_attempts == 5


def test_login_after_lock_expires_succeeds_and_resets_counter(logged_out: ServiceGraph) -> None:
    _fail_login(logged_out, 5)
    logged_out.infra.clock.advance(seconds=30)

    logged_out.auth.login(STRONG_PASSWORD)

    assert logged_out.infra.vault.load().lockout.failed_attempts == 0
    assert logged_out.infra.vault.load().lockout.locked_until is None


def test_failure_after_lock_expires_doubles_delay(logged_out: ServiceGraph) -> None:
    _fail_login(logged_out, 5)
    logged_out.infra.clock.advance(seconds=30)

    _fail_login(logged_out, 1)

    assert logged_out.auth.lockout_remaining_seconds() == 60


def test_successful_login_resets_previous_failures(logged_out: ServiceGraph) -> None:
    _fail_login(logged_out, 3)

    logged_out.auth.login(STRONG_PASSWORD)

    assert logged_out.infra.vault.load().lockout.failed_attempts == 0


def test_successful_login_without_failures_does_not_rewrite_vault(logged_out: ServiceGraph) -> None:
    saves = len(logged_out.infra.vault.saved)

    logged_out.auth.login(STRONG_PASSWORD)

    assert len(logged_out.infra.vault.saved) == saves


def test_login_rehashes_password_when_hasher_requests(logged_out: ServiceGraph) -> None:
    logged_out.infra.password_hasher.rehash_required = True
    original = logged_out.infra.vault.load()

    logged_out.auth.login(STRONG_PASSWORD)

    rewritten = logged_out.infra.vault.load()
    assert rewritten is not original
    assert rewritten.key_salt == original.key_salt
    assert rewritten.created_at == original.created_at


def test_login_wipes_key_when_database_rejects_it(logged_out: ServiceGraph) -> None:
    storage = logged_out.infra.gateway.storage
    assert storage is not None
    storage.key = b"\x00" * 32

    with pytest.raises(DatabaseCorruptedError):
        logged_out.auth.login(STRONG_PASSWORD)

    assert logged_out.infra.key_deriver.all_issued_wiped
    assert logged_out.session.state is SessionState.CLOSED


def test_lockout_remaining_seconds_is_zero_before_initialization(services: ServiceGraph) -> None:
    assert services.auth.lockout_remaining_seconds() == 0


def test_lockout_follows_security_settings(logged_out: ServiceGraph) -> None:
    store = logged_out.infra.settings_store
    store.save(replace(store.load(), security=replace(store.load().security, free_attempts=1, lockout_base_seconds=7)))

    _fail_login(logged_out, 1)

    assert logged_out.auth.lockout_remaining_seconds() == 7


def test_lock_sets_locked_state_and_audits(app: ServiceGraph) -> None:
    app.auth.lock()

    assert app.session.state is SessionState.LOCKED
    assert _audit_types(app)[0] is AuditEventType.SESSION_LOCKED


def test_unlock_requires_correct_password(app: ServiceGraph) -> None:
    app.auth.lock()

    with pytest.raises(InvalidCredentialsError):
        app.auth.unlock(WRONG_PASSWORD)

    assert app.session.state is SessionState.LOCKED
    assert _audit_types(app)[0] is AuditEventType.LOGIN_FAILED


def test_unlock_with_correct_password_reactivates_session(app: ServiceGraph) -> None:
    app.auth.lock()

    app.auth.unlock(STRONG_PASSWORD)

    assert app.session.state is SessionState.ACTIVE
    assert _audit_types(app)[0] is AuditEventType.SESSION_UNLOCKED


def test_unlock_respects_lockout(app: ServiceGraph) -> None:
    app.auth.lock()
    for _ in range(5):
        with pytest.raises(InvalidCredentialsError):
            app.auth.unlock(WRONG_PASSWORD)

    with pytest.raises(AccountLockedError):
        app.auth.unlock(STRONG_PASSWORD)


def test_unlock_without_session_is_rejected(logged_out: ServiceGraph) -> None:
    with pytest.raises(NotAuthenticatedError):
        logged_out.auth.unlock(STRONG_PASSWORD)


def test_logout_audits_and_closes_database(app: ServiceGraph) -> None:
    database = app.infra.database

    app.auth.logout()

    assert database.closed
    assert app.session.state is SessionState.CLOSED
    with InMemoryUnitOfWork(database.storage) as uow:
        assert uow.audit.recent(1)[0].event_type is AuditEventType.LOGOUT


def test_logout_when_closed_is_noop(services: ServiceGraph) -> None:
    services.auth.logout()

    assert services.session.state is SessionState.CLOSED


def test_change_password_rekeys_database_with_new_salt(app: ServiceGraph) -> None:
    old_header = app.infra.vault.load()

    app.auth.change_password(STRONG_PASSWORD, OTHER_STRONG_PASSWORD, OTHER_STRONG_PASSWORD)

    new_header = app.infra.vault.load()
    assert new_header.key_salt != old_header.key_salt
    assert app.infra.database.rekeyed_with == [FakeKeyDeriver.expected_key(OTHER_STRONG_PASSWORD, new_header.key_salt)]
    assert app.infra.key_deriver.all_issued_wiped


def test_change_password_rehashes_and_keeps_creation_date(app: ServiceGraph) -> None:
    app.infra.clock.advance(hours=1)

    app.auth.change_password(STRONG_PASSWORD, OTHER_STRONG_PASSWORD, OTHER_STRONG_PASSWORD)

    header = app.infra.vault.load()
    assert header.password_hash == "fake$" + OTHER_STRONG_PASSWORD
    assert header.created_at == DEFAULT_NOW
    assert header.updated_at == app.infra.clock.now()
    assert _audit_types(app)[0] is AuditEventType.PASSWORD_CHANGED


def test_change_password_allows_login_only_with_new_password(app: ServiceGraph) -> None:
    app.auth.change_password(STRONG_PASSWORD, OTHER_STRONG_PASSWORD, OTHER_STRONG_PASSWORD)
    app.auth.logout()

    with pytest.raises(InvalidCredentialsError):
        app.auth.login(STRONG_PASSWORD)
    app.auth.login(OTHER_STRONG_PASSWORD)

    assert app.session.state is SessionState.ACTIVE


def test_change_password_without_encryption_rekeys_with_none(plain_services: ServiceGraph) -> None:
    plain_services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)

    plain_services.auth.change_password(STRONG_PASSWORD, OTHER_STRONG_PASSWORD, OTHER_STRONG_PASSWORD)

    assert plain_services.infra.database.rekeyed_with == [None]
    assert plain_services.infra.vault.load().encryption is DatabaseEncryption.NONE


@pytest.mark.parametrize(
    ("current", "new", "confirmation", "error"),
    [
        (WRONG_PASSWORD, OTHER_STRONG_PASSWORD, OTHER_STRONG_PASSWORD, InvalidCredentialsError),
        (STRONG_PASSWORD, OTHER_STRONG_PASSWORD, OTHER_STRONG_PASSWORD + "x", DomainValidationError),
        (STRONG_PASSWORD, STRONG_PASSWORD, STRONG_PASSWORD, DomainValidationError),
        (STRONG_PASSWORD, "fraca", "fraca", WeakPasswordError),
    ],
)
def test_change_password_rejects_invalid_requests_without_rekey(
    app: ServiceGraph, current: str, new: str, confirmation: str, error: type[Exception]
) -> None:
    original = app.infra.vault.load().password_hash

    with pytest.raises(error):
        app.auth.change_password(current, new, confirmation)

    assert app.infra.database.rekeyed_with == []
    assert app.infra.vault.load().password_hash == original


def test_change_password_requires_open_session(logged_out: ServiceGraph) -> None:
    with pytest.raises(NotAuthenticatedError):
        logged_out.auth.change_password(STRONG_PASSWORD, OTHER_STRONG_PASSWORD, OTHER_STRONG_PASSWORD)
