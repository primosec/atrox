from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

from atrox.domain.entities import ScanOptions
from atrox.domain.errors import ConfigurationError, DomainValidationError
from atrox.domain.services import LockoutPolicy
from atrox.domain.value_objects import validate_connection_uri

ThemeName = Literal["dark", "light"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

DEFAULT_IGNORED_NAMES: tuple[str, ...] = (
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".cache",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    "target",
    "dist",
    "build",
)


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ConfigurationError(message)


@dataclass(frozen=True, slots=True)
class InterfaceSettings:
    theme: ThemeName = "dark"
    language: str = "pt_BR"
    close_to_tray: bool = False

    def __post_init__(self) -> None:
        _require(self.theme in ("dark", "light"), "Tema inválido")


@dataclass(frozen=True, slots=True)
class SecuritySettings:
    idle_lock_minutes: int = 10
    free_attempts: int = 5
    lockout_base_seconds: int = 30
    lockout_max_seconds: int = 900
    terminal_history_enabled: bool = True

    def __post_init__(self) -> None:
        _require(0 <= self.idle_lock_minutes <= 1_440, "Tempo de bloqueio por inatividade inválido")
        _require(1 <= self.free_attempts <= 20, "Número de tentativas inválido")
        _require(1 <= self.lockout_base_seconds <= self.lockout_max_seconds, "Política de bloqueio inválida")
        _require(self.lockout_max_seconds <= 86_400, "Bloqueio máximo excede 24 horas")

    def lockout_policy(self) -> LockoutPolicy:
        return LockoutPolicy(
            free_attempts=self.free_attempts,
            base_delay_seconds=self.lockout_base_seconds,
            max_delay_seconds=self.lockout_max_seconds,
        )


@dataclass(frozen=True, slots=True)
class ScannerSettings:
    ignored_names: tuple[str, ...] = DEFAULT_IGNORED_NAMES
    follow_symlinks: bool = False
    max_hash_megabytes: int = 64
    max_depth: int = 12
    rescan_interval_minutes: int = 0

    def __post_init__(self) -> None:
        _require(1 <= self.max_hash_megabytes <= 4_096, "Limite de hash inválido")
        _require(1 <= self.max_depth <= 64, "Profundidade máxima inválida")
        _require(0 <= self.rescan_interval_minutes <= 10_080, "Intervalo de reindexação inválido")

    def scan_options(self) -> ScanOptions:
        return ScanOptions(
            ignored_names=frozenset(self.ignored_names),
            follow_symlinks=self.follow_symlinks,
            max_hash_bytes=self.max_hash_megabytes * 1_024 * 1_024,
            max_depth=self.max_depth,
        )


@dataclass(frozen=True, slots=True)
class ExecutionSettings:
    default_timeout_seconds: int = 300
    max_output_kib: int = 1_024
    default_profile: str = "inspect-only"

    def __post_init__(self) -> None:
        _require(1 <= self.default_timeout_seconds <= 86_400, "Timeout padrão inválido")
        _require(1 <= self.max_output_kib <= 262_144, "Limite de saída inválido")


@dataclass(frozen=True, slots=True)
class VirtualizationSettings:
    connection_uri: str = "qemu:///system"
    default_lab: str = ""

    def __post_init__(self) -> None:
        try:
            validate_connection_uri(self.connection_uri)
        except DomainValidationError as error:
            raise ConfigurationError(str(error)) from error


@dataclass(frozen=True, slots=True)
class LoggingSettings:
    level: LogLevel = "INFO"
    max_bytes: int = 5 * 1_024 * 1_024
    backup_count: int = 5

    def __post_init__(self) -> None:
        _require(self.level in ("DEBUG", "INFO", "WARNING", "ERROR"), "Nível de log inválido")
        _require(64 * 1_024 <= self.max_bytes <= 512 * 1_024 * 1_024, "Tamanho de log inválido")
        _require(1 <= self.backup_count <= 100, "Quantidade de arquivos de log inválida")


@dataclass(frozen=True, slots=True)
class BackupSettings:
    automatic: bool = False
    keep_last: int = 10

    def __post_init__(self) -> None:
        _require(1 <= self.keep_last <= 1_000, "Quantidade de backups mantidos inválida")


@dataclass(frozen=True, slots=True)
class AppSettings:
    interface: InterfaceSettings = field(default_factory=InterfaceSettings)
    security: SecuritySettings = field(default_factory=SecuritySettings)
    scanner: ScannerSettings = field(default_factory=ScannerSettings)
    execution: ExecutionSettings = field(default_factory=ExecutionSettings)
    virtualization: VirtualizationSettings = field(default_factory=VirtualizationSettings)
    logging: LoggingSettings = field(default_factory=LoggingSettings)
    backup: BackupSettings = field(default_factory=BackupSettings)


class SettingsStore(Protocol):
    def load(self) -> AppSettings: ...

    def save(self, settings: AppSettings) -> None: ...
