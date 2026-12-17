from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

from atrox.application.common import AppPaths
from atrox.application.settings import LoggingSettings
from atrox.domain.services import SecretRedactor
from atrox.infrastructure.logging.private_rotating_handler import PrivateRotatingFileHandler
from atrox.infrastructure.logging.redaction_filter import RedactionFilter
from atrox.infrastructure.platform.files import ensure_private_directory

ROOT_LOGGER_NAME = "atrox"
AUDIT_LOGGER_NAME = "atrox.audit"
APPLICATION_LOG_FILE = "atrox.log"
AUDIT_LOG_FILE = "audit.log"
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
DATE_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
MANAGED_HANDLER_PREFIX = "atrox-managed-"


def configure_logging(
    paths: AppPaths,
    settings: LoggingSettings,
    redactor: SecretRedactor,
    *,
    console: bool = False,
) -> None:
    logs_dir = ensure_private_directory(paths.logs_dir)
    application_logger = _reset_logger(ROOT_LOGGER_NAME, logging.getLevelNamesMapping()[settings.level])
    audit_logger = _reset_logger(AUDIT_LOGGER_NAME, logging.INFO)
    redaction = RedactionFilter(redactor)
    formatter = _utc_formatter()
    application_logger.addHandler(
        _file_handler("application", logs_dir / APPLICATION_LOG_FILE, settings, redaction, formatter)
    )
    audit_logger.addHandler(_file_handler("audit", logs_dir / AUDIT_LOG_FILE, settings, redaction, formatter))
    if console:
        application_logger.addHandler(_console_handler(redaction, formatter))


def _reset_logger(name: str, level: int) -> logging.Logger:
    logger = logging.getLogger(name)
    for handler in list(logger.handlers):
        if (handler.get_name() or "").startswith(MANAGED_HANDLER_PREFIX):
            logger.removeHandler(handler)
            handler.close()
    logger.setLevel(level)
    logger.propagate = False
    return logger


def _file_handler(
    name: str,
    path: Path,
    settings: LoggingSettings,
    redaction: RedactionFilter,
    formatter: logging.Formatter,
) -> logging.Handler:
    handler = PrivateRotatingFileHandler(
        path, maxBytes=settings.max_bytes, backupCount=settings.backup_count, encoding="utf-8"
    )
    return _managed(handler, name, redaction, formatter)


def _console_handler(redaction: RedactionFilter, formatter: logging.Formatter) -> logging.Handler:
    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(logging.WARNING)
    return _managed(handler, "console", redaction, formatter)


def _managed(
    handler: logging.Handler, name: str, redaction: RedactionFilter, formatter: logging.Formatter
) -> logging.Handler:
    handler.set_name(f"{MANAGED_HANDLER_PREFIX}{name}")
    handler.addFilter(redaction)
    handler.setFormatter(formatter)
    return handler


def _utc_formatter() -> logging.Formatter:
    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)
    formatter.converter = time.gmtime
    return formatter
