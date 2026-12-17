from __future__ import annotations

import io
from collections.abc import Callable, Iterator

import pytest

from installer.console import Console
from installer.errors import UserAbortedError
from installer.prompts import MenuOption, Prompter

pytestmark = pytest.mark.unit

OPTIONS = [MenuOption("gui", "Aplicativo desktop"), MenuOption("cli", "CLI", "Linha de comando")]


def _reader(answers: list[str]) -> Callable[[str], str]:
    pending: Iterator[str] = iter(answers)

    def read(_prompt: str) -> str:
        try:
            return next(pending)
        except StopIteration as error:
            raise EOFError from error

    return read


def _prompter(answers: list[str], *, interactive: bool = True) -> tuple[Prompter, io.StringIO]:
    output = io.StringIO()
    console = Console(output, output, colors=False)
    return Prompter(console, interactive=interactive, reader=_reader(answers)), output


def test_choose_returns_default_on_empty_answer() -> None:
    prompter, output = _prompter([""])

    assert prompter.choose("Interface", OPTIONS, "cli") == "cli"
    assert "[2] CLI [padrão]" in output.getvalue()


def test_choose_accepts_valid_number() -> None:
    prompter, _ = _prompter(["1"])

    assert prompter.choose("Interface", OPTIONS, "cli") == "gui"


def test_choose_retries_after_invalid_answer() -> None:
    prompter, output = _prompter(["9", "abc", "2"])

    assert prompter.choose("Interface", OPTIONS, "gui") == "cli"
    assert "Opção inválida" in output.getvalue()


def test_choose_gives_up_after_too_many_invalid_answers() -> None:
    prompter, _ = _prompter(["x"] * 10)

    with pytest.raises(UserAbortedError):
        prompter.choose("Interface", OPTIONS, "gui")


def test_choose_non_interactive_uses_default() -> None:
    prompter, output = _prompter([], interactive=False)

    assert prompter.choose("Interface", OPTIONS, "gui") == "gui"
    assert "não interativo" in output.getvalue()


def test_choose_requires_default_among_options() -> None:
    prompter, _ = _prompter([])

    with pytest.raises(ValueError, match="padrão"):
        prompter.choose("Interface", OPTIONS, "web")


@pytest.mark.parametrize(
    ("answer", "default", "expected"),
    [("", True, True), ("", False, False), ("s", False, True), ("SIM", False, True), ("não", True, False)],
)
def test_confirm(answer: str, default: bool, expected: bool) -> None:
    prompter, _ = _prompter([answer])

    assert prompter.confirm("Continuar?", default=default) is expected


def test_confirm_non_interactive_returns_default() -> None:
    prompter, _ = _prompter([], interactive=False)

    assert prompter.confirm("Continuar?", default=True)


def test_end_of_input_aborts() -> None:
    prompter, _ = _prompter([])

    with pytest.raises(UserAbortedError):
        prompter.confirm("Continuar?", default=True)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [("REMOVER", True), (" REMOVER ", True), ("remover", False), ("", False)],
)
def test_require_phrase_is_case_sensitive(answer: str, expected: bool) -> None:
    prompter, _ = _prompter([answer])

    assert prompter.require_phrase("Digite REMOVER", "REMOVER") is expected


def test_require_phrase_never_succeeds_non_interactively() -> None:
    prompter, _ = _prompter(["REMOVER"], interactive=False)

    assert not prompter.require_phrase("Digite REMOVER", "REMOVER")
