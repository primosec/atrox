from __future__ import annotations


class AtroxError(Exception):
    pass


class DomainValidationError(AtroxError):
    pass


class WeakPasswordError(DomainValidationError):
    pass


class PathOutsideRootError(DomainValidationError):
    pass


class AuthenticationError(AtroxError):
    pass


class InvalidCredentialsError(AuthenticationError):
    def __init__(self) -> None:
        super().__init__("Credenciais inválidas")


class AccountLockedError(AuthenticationError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(f"Acesso bloqueado temporariamente por {retry_after_seconds} segundos")
        self.retry_after_seconds = retry_after_seconds


class VaultNotInitializedError(AuthenticationError):
    def __init__(self) -> None:
        super().__init__("O ATROX ainda não foi configurado")


class VaultAlreadyInitializedError(AuthenticationError):
    def __init__(self) -> None:
        super().__init__("O ATROX já foi configurado")


class NotAuthenticatedError(AuthenticationError):
    def __init__(self) -> None:
        super().__init__("Sessão não autenticada")


class EntityNotFoundError(AtroxError):
    def __init__(self, entity: str, identifier: object) -> None:
        super().__init__(f"{entity} não encontrado: {identifier}")
        self.entity = entity
        self.identifier = identifier


class DuplicateEntityError(AtroxError):
    def __init__(self, entity: str, identifier: object) -> None:
        super().__init__(f"{entity} já existe: {identifier}")
        self.entity = entity
        self.identifier = identifier


class ScaffoldError(AtroxError):
    pass


class DatabaseError(AtroxError):
    pass


class DatabaseCorruptedError(DatabaseError):
    pass


class DatabaseUnavailableError(DatabaseError):
    pass


class BackupError(AtroxError):
    pass


class ConfirmationRequiredError(AtroxError):
    def __init__(self, action: str) -> None:
        super().__init__(f"Confirmação explícita exigida para: {action}")
        self.action = action


class ExecutionBlockedError(AtroxError):
    def __init__(self, reasons: tuple[str, ...]) -> None:
        super().__init__("Execução bloqueada: " + "; ".join(reasons))
        self.reasons = reasons


class HypervisorUnavailableError(AtroxError):
    pass


class HypervisorOperationError(AtroxError):
    pass


class ConfigurationError(AtroxError):
    pass
