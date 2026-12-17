from __future__ import annotations

import logging
import os
import stat
from collections.abc import Iterator
from pathlib import Path

import pytest

from atrox.application.common import AppPaths
from atrox.application.settings import LoggingSettings
from atrox.domain.services import SecretRedactor
from atrox.infrastructure.logging.setup import (
    APPLICATION_LOG_FILE,
    AUDIT_LOG_FILE,
    AUDIT_LOGGER_NAME,
    MANAGED_HANDLER_PREFIX,
    ROOT_LOGGER_NAME,
    configure_logging,
)

pytestmark = pytest.mark.unit

POSIX_ONLY = pytest.mark.skipif(os.name != "posix", reason="requer permissões POSIX")


@pytest.fixture
def paths(tmp_path: Path) -> AppPaths:
    return AppPaths(config_dir=tmp_path / "config", data_dir=tmp_path / "data")


@pytest.fixture(autouse=True)
def isolated_loggers() -> Iterator[None]:
    yield
    for name in (ROOT_LOGGER_NAME, AUDIT_LOGGER_NAME):
        logger = logging.getLogger(name)
        for handler in _managed_handlers(name):
            logger.removeHandler(handler)
            handler.close()


def _managed_handlers(name: str) -> list[logging.Handler]:
    return [
        handler
        for handler in logging.getLogger(name).handlers
        if (handler.get_name() or "").startswith(MANAGED_HANDLER_PREFIX)
    ]


def _flush() -> None:
    for name in (ROOT_LOGGER_NAME, AUDIT_LOGGER_NAME):
        for handler in logging.getLogger(name).handlers:
            handler.flush()


def test_writes_application_and_audit_logs_separately(paths: AppPaths) -> None:
    configure_logging(paths, LoggingSettings(), SecretRedactor())

    logging.getLogger("atrox.scanner").info("varredura iniciada")
    logging.getLogger(AUDIT_LOGGER_NAME).info("login realizado")
    _flush()

    application = (paths.logs_dir / APPLICATION_LOG_FILE).read_text(encoding="utf-8")
    audit = (paths.logs_dir / AUDIT_LOG_FILE).read_text(encoding="utf-8")
    assert "varredura iniciada" in application
    assert "atrox.scanner" in application
    assert "login realizado" in audit
    assert "login realizado" not in application
    assert "varredura iniciada" not in audit


def test_respects_configured_level(paths: AppPaths) -> None:
    configure_logging(paths, LoggingSettings(level="WARNING"), SecretRedactor())

    logging.getLogger("atrox.core").info("detalhe irrelevante")
    logging.getLogger("atrox.core").warning("atenção")
    _flush()

    content = (paths.logs_dir / APPLICATION_LOG_FILE).read_text(encoding="utf-8")
    assert "detalhe irrelevante" not in content
    assert "atenção" in content


def test_configuration_is_idempotent(paths: AppPaths) -> None:
    configure_logging(paths, LoggingSettings(), SecretRedactor(), console=True)
    configure_logging(paths, LoggingSettings(), SecretRedactor(), console=True)

    logging.getLogger("atrox").error("uma única vez")
    _flush()

    assert len(_managed_handlers(ROOT_LOGGER_NAME)) == 2
    assert len(_managed_handlers(AUDIT_LOGGER_NAME)) == 1
    content = (paths.logs_dir / APPLICATION_LOG_FILE).read_text(encoding="utf-8")
    assert content.count("uma única vez") == 1


def test_console_handler_only_when_requested(paths: AppPaths, capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(paths, LoggingSettings(), SecretRedactor())
    logging.getLogger("atrox").error("silencioso")
    assert "silencioso" not in capsys.readouterr().err

    configure_logging(paths, LoggingSettings(), SecretRedactor(), console=True)
    logger = logging.getLogger("atrox")
    logger.info("informativo")
    logger.warning("visível")

    console = capsys.readouterr().err
    assert "visível" in console
    assert "informativo" not in console


def test_loggers_do_not_propagate_to_root(paths: AppPaths) -> None:
    configure_logging(paths, LoggingSettings(), SecretRedactor())

    assert logging.getLogger(ROOT_LOGGER_NAME).propagate is False
    assert logging.getLogger(AUDIT_LOGGER_NAME).propagate is False


def test_timestamps_are_utc(paths: AppPaths) -> None:
    configure_logging(paths, LoggingSettings(), SecretRedactor())

    logging.getLogger("atrox").warning("horário")
    _flush()

    first_line = (paths.logs_dir / APPLICATION_LOG_FILE).read_text(encoding="utf-8").splitlines()[0]
    assert first_line.split(" ", 1)[0].endswith("Z")


@POSIX_ONLY
def test_log_files_and_rotated_files_are_private(paths: AppPaths) -> None:
    configure_logging(paths, LoggingSettings(max_bytes=64 * 1_024, backup_count=2), SecretRedactor())
    logger = logging.getLogger("atrox")

    for index in range(400):
        logger.warning("linha %d %s", index, "x" * 400)
    _flush()

    log_files = sorted(paths.logs_dir.glob("atrox.log*"))
    assert len(log_files) == 3
    assert all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in log_files)
    assert stat.S_IMODE((paths.logs_dir / AUDIT_LOG_FILE).stat().st_mode) == 0o600
    assert stat.S_IMODE(paths.logs_dir.stat().st_mode) == 0o700
