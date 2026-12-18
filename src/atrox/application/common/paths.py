from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

DATABASE_FILE_NAME = "atrox.db"
VAULT_FILE_NAME = "vault.json"
CONFIG_FILE_NAME = "config.toml"


@dataclass(frozen=True, slots=True)
class AppPaths:
    config_dir: Path
    data_dir: Path

    @property
    def config_file(self) -> Path:
        return self.config_dir / CONFIG_FILE_NAME

    @property
    def database_file(self) -> Path:
        return self.data_dir / DATABASE_FILE_NAME

    @property
    def vault_file(self) -> Path:
        return self.data_dir / VAULT_FILE_NAME

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def execution_logs_dir(self) -> Path:
        return self.logs_dir / "executions"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "reports"

    @property
    def exports_dir(self) -> Path:
        return self.data_dir / "exports"

    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"

    @property
    def results_dir(self) -> Path:
        return self.data_dir / "results"

    @property
    def private_directories(self) -> tuple[Path, ...]:
        return (
            self.config_dir,
            self.data_dir,
            self.logs_dir,
            self.execution_logs_dir,
            self.reports_dir,
            self.exports_dir,
            self.backups_dir,
            self.results_dir,
        )
