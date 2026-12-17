from __future__ import annotations

import logging

import pytest
from typer.testing import CliRunner

from atrox.bootstrap.container import Container
from atrox.domain.errors import DatabaseUnavailableError, ExecutionBlockedError
from atrox.presentation.cli.app import app
from atrox.presentation.cli.context import CliState
from atrox.presentation.cli.errors import ExitCode, describe_error


def _exploding_container() -> Container:
    raise RuntimeError("detalhe-interno-sensivel")


def test_unexpected_error_prints_generic_message_without_traceback(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR, logger="atrox.cli"):
        result = CliRunner().invoke(app, ["tools", "list"], obj=CliState(_exploding_container))

    assert result.exit_code == ExitCode.FAILURE
    assert "falha inesperada" in result.output
    assert "Traceback" not in result.output
    assert "detalhe-interno-sensivel" not in result.output
    assert any(record.exc_info for record in caplog.records)


def test_domain_errors_are_mapped_to_exit_codes() -> None:
    blocked = describe_error(ExecutionBlockedError(("motivo um", "motivo dois")))
    storage = describe_error(DatabaseUnavailableError("Banco indisponível"))

    assert blocked.exit_code == ExitCode.BLOCKED
    assert "- motivo um" in blocked.message
    assert storage.exit_code == ExitCode.STORAGE
    assert storage.message == "Banco indisponível."


def test_error_messages_strip_terminal_escape_sequences() -> None:
    view = describe_error(DatabaseUnavailableError("falha \x1b]0;titulo\x07no banco"))

    assert "\x1b" not in view.message
    assert view.message == "falha no banco."
