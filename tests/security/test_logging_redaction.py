from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from atrox.application.common import AppPaths
from atrox.application.settings import LoggingSettings
from atrox.domain.services import SecretRedactor
from atrox.infrastructure.logging.redaction_filter import RedactionFilter
from atrox.infrastructure.logging.setup import (
    AUDIT_LOGGER_NAME,
    MANAGED_HANDLER_PREFIX,
    ROOT_LOGGER_NAME,
    configure_logging,
)

pytestmark = pytest.mark.security

SECRET = "Sup3r-S3cret-Value"


@pytest.fixture
def logs(tmp_path: Path) -> Iterator[Path]:
    paths = AppPaths(config_dir=tmp_path / "config", data_dir=tmp_path / "data")
    configure_logging(paths, LoggingSettings(level="DEBUG"), SecretRedactor(), console=True)
    yield paths.logs_dir
    for name in (ROOT_LOGGER_NAME, AUDIT_LOGGER_NAME):
        logger = logging.getLogger(name)
        for handler in list(logger.handlers):
            if (handler.get_name() or "").startswith(MANAGED_HANDLER_PREFIX):
                logger.removeHandler(handler)
                handler.close()


def _flush_all() -> None:
    for name in (ROOT_LOGGER_NAME, AUDIT_LOGGER_NAME):
        for handler in logging.getLogger(name).handlers:
            handler.flush()


def _all_logs(directory: Path) -> str:
    return "".join(path.read_text(encoding="utf-8") for path in sorted(directory.glob("*.log*")))


def test_password_in_message_never_reaches_log_files(logs: Path, capsys: pytest.CaptureFixture[str]) -> None:
    logger = logging.getLogger("atrox.auth")
    logger.warning("tentativa com password=%s", SECRET)
    logger.warning("token: %s", SECRET)
    logger.warning("conexão postgres://admin:%s@db.local/app", SECRET)
    logger.warning("cabeçalho Authorization: Bearer %s", SECRET)
    logging.getLogger(AUDIT_LOGGER_NAME).info("--password=%s", SECRET)
    _flush_all()

    content = _all_logs(logs)
    assert SECRET not in content
    assert SECRET not in capsys.readouterr().err
    assert content.count("[REDACTED]") == 5


def test_secret_inside_exception_traceback_is_redacted(logs: Path) -> None:
    try:
        raise RuntimeError(f"falha ao autenticar com api_key={SECRET}")
    except RuntimeError:
        logging.getLogger("atrox.auth").exception("erro inesperado")
    _flush_all()

    content = _all_logs(logs)
    assert SECRET not in content
    assert "RuntimeError" in content


def test_filter_replaces_message_and_clears_arguments() -> None:
    record = logging.LogRecord("atrox", logging.INFO, __file__, 1, "secret=%s ok", (SECRET,), None)

    assert RedactionFilter(SecretRedactor()).filter(record) is True
    assert record.args is None
    assert record.getMessage() == "secret=[REDACTED] ok"
