from __future__ import annotations

from collections.abc import Callable

from atrox.application.services.audit_service import AuditService
from atrox.application.services.catalog_seeder import CatalogSeeder
from atrox.application.session import Session
from atrox.domain.entities import KdfParameters, VaultHeader
from atrox.domain.errors import (
    AccountLockedError,
    DomainValidationError,
    InvalidCredentialsError,
    NotAuthenticatedError,
    VaultAlreadyInitializedError,
)
from atrox.domain.ports import (
    Clock,
    Database,
    DatabaseGateway,
    KeyDeriver,
    PasswordHasher,
    SecureRandom,
    VaultStore,
)
from atrox.domain.services import LockoutPolicy, PasswordPolicy
from atrox.domain.value_objects import AuditEventType, DatabaseEncryption

KEY_SALT_BYTES = 32


def wipe(buffer: bytearray | None) -> None:
    if buffer is None:
        return
    for index in range(len(buffer)):
        buffer[index] = 0


class AuthService:
    def __init__(
        self,
        *,
        vault: VaultStore,
        hasher: PasswordHasher,
        deriver: KeyDeriver,
        random: SecureRandom,
        database: DatabaseGateway,
        session: Session,
        clock: Clock,
        audit: AuditService,
        seeder: CatalogSeeder,
        password_policy: PasswordPolicy,
        lockout_policy: Callable[[], LockoutPolicy],
        kdf_parameters: KdfParameters,
    ) -> None:
        self._vault = vault
        self._hasher = hasher
        self._deriver = deriver
        self._random = random
        self._database = database
        self._session = session
        self._clock = clock
        self._audit = audit
        self._seeder = seeder
        self._password_policy = password_policy
        self._lockout_policy = lockout_policy
        self._kdf_parameters = kdf_parameters

    @property
    def is_initialized(self) -> bool:
        return self._vault.exists()

    @property
    def encryption_available(self) -> bool:
        return self._database.encryption_available

    @property
    def session(self) -> Session:
        return self._session

    def initialize(self, password: str, confirmation: str) -> None:
        if self._vault.exists() or self._database.exists():
            raise VaultAlreadyInitializedError()
        if password != confirmation:
            raise DomainValidationError("As senhas informadas não conferem")
        self._password_policy.validate(password)
        encryption = DatabaseEncryption.SQLCIPHER if self._database.encryption_available else DatabaseEncryption.NONE
        salt = self._random.token_bytes(KEY_SALT_BYTES)
        key = self._derive_key(password, salt, encryption)
        try:
            database = self._database.create(key)
        finally:
            wipe(key)
        now = self._clock.now()
        header = VaultHeader(
            password_hash=self._hasher.hash(password),
            key_salt=salt,
            kdf=self._kdf_parameters,
            encryption=encryption,
            created_at=now,
            updated_at=now,
        )
        self._vault.save(header)
        self._session.open(database)
        with self._session.unit_of_work() as uow:
            self._seeder.seed(uow)
            self._audit.record(
                AuditEventType.VAULT_INITIALIZED,
                "Configuração inicial concluída",
                {"encryption": encryption.value},
                uow=uow,
            )
            uow.commit()

    def login(self, password: str) -> None:
        header = self._verify_password(password)
        key = self._derive_key(password, header.key_salt, header.encryption, header.kdf)
        try:
            database = self._database.open(key)
        finally:
            wipe(key)
        self._finish_login(header, password, database)

    def lock(self) -> None:
        self._session.lock()
        self._audit.record(AuditEventType.SESSION_LOCKED, "Sessão bloqueada")

    def unlock(self, password: str) -> None:
        if not self._session.is_open:
            raise NotAuthenticatedError()
        self._verify_password(password)
        self._session.unlock()
        self._audit.record(AuditEventType.SESSION_UNLOCKED, "Sessão desbloqueada")

    def logout(self) -> None:
        if self._session.is_open:
            self._audit.record(AuditEventType.LOGOUT, "Sessão encerrada")
        self._session.close()

    def change_password(self, current: str, new: str, confirmation: str) -> None:
        if not self._session.is_open:
            raise NotAuthenticatedError()
        header = self._verify_password(current)
        if new != confirmation:
            raise DomainValidationError("As senhas informadas não conferem")
        if new == current:
            raise DomainValidationError("A nova senha deve ser diferente da atual")
        self._password_policy.validate(new)
        salt = self._random.token_bytes(KEY_SALT_BYTES)
        key = self._derive_key(new, salt, header.encryption)
        try:
            self._session.database.rekey(key)
        finally:
            wipe(key)
        updated = VaultHeader(
            password_hash=self._hasher.hash(new),
            key_salt=salt,
            kdf=self._kdf_parameters,
            encryption=header.encryption,
            created_at=header.created_at,
            updated_at=self._clock.now(),
        )
        try:
            self._vault.save(updated)
        except Exception:
            self._restore_previous_key(current, header)
            raise
        self._audit.record(AuditEventType.PASSWORD_CHANGED, "Senha de acesso alterada")

    def _restore_previous_key(self, password: str, header: VaultHeader) -> None:
        previous_key = self._derive_key(password, header.key_salt, header.encryption, header.kdf)
        try:
            self._session.database.rekey(previous_key)
        finally:
            wipe(previous_key)

    def lockout_remaining_seconds(self) -> int:
        if not self._vault.exists():
            return 0
        header = self._vault.load()
        return self._lockout_policy().remaining_seconds(header.lockout, self._clock.now())

    def _verify_password(self, password: str) -> VaultHeader:
        header = self._vault.load()
        policy = self._lockout_policy()
        now = self._clock.now()
        remaining = policy.remaining_seconds(header.lockout, now)
        if remaining > 0:
            raise AccountLockedError(remaining)
        if self._hasher.verify(header.password_hash, password):
            if header.lockout.failed_attempts:
                header = header.with_lockout(policy.reset(), now)
                self._vault.save(header)
            return header
        lockout = policy.register_failure(header.lockout, now)
        self._vault.save(header.with_lockout(lockout, now))
        self._audit.record(
            AuditEventType.LOGIN_FAILED,
            "Falha de autenticação",
            {"failed_attempts": str(lockout.failed_attempts)},
        )
        if lockout.locked_until is not None:
            self._audit.record(
                AuditEventType.ACCOUNT_LOCKED,
                "Acesso bloqueado temporariamente após falhas repetidas",
                {"locked_until": lockout.locked_until.isoformat()},
            )
        raise InvalidCredentialsError()

    def _finish_login(self, header: VaultHeader, password: str, database: Database) -> None:
        if self._hasher.needs_rehash(header.password_hash):
            self._vault.save(
                VaultHeader(
                    password_hash=self._hasher.hash(password),
                    key_salt=header.key_salt,
                    kdf=header.kdf,
                    encryption=header.encryption,
                    created_at=header.created_at,
                    updated_at=self._clock.now(),
                    lockout=header.lockout,
                )
            )
        self._session.open(database)
        with self._session.unit_of_work() as uow:
            self._seeder.seed(uow)
            interrupted = uow.executions.mark_interrupted(self._clock.now())
            self._audit.record(
                AuditEventType.LOGIN_SUCCEEDED,
                "Login realizado",
                {"interrupted_executions": str(interrupted)},
                uow=uow,
            )
            uow.commit()

    def _derive_key(
        self,
        password: str,
        salt: bytes,
        encryption: DatabaseEncryption,
        parameters: KdfParameters | None = None,
    ) -> bytearray | None:
        if encryption is DatabaseEncryption.NONE:
            return None
        return self._deriver.derive(password, salt, parameters or self._kdf_parameters)
