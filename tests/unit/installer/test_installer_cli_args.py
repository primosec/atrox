from __future__ import annotations

import pytest

from installer.cli_args import InstallerOptions, parse_arguments, split_passthrough
from installer.models import DistributionFormat, InterfaceMode

pytestmark = pytest.mark.unit


def test_defaults_without_arguments() -> None:
    assert parse_arguments([]) == InstallerOptions()


def test_mode_and_format_are_parsed() -> None:
    options = parse_arguments(["--mode", "cli", "--format=binary", "--yes", "--no-launch"])

    assert options.mode is InterfaceMode.CLI
    assert options.distribution is DistributionFormat.BINARY
    assert options.assume_yes
    assert options.no_launch


def test_arguments_after_separator_are_forwarded_verbatim() -> None:
    options = parse_arguments(["--mode", "gui", "--", "--status", "--help"])

    assert options.mode is InterfaceMode.GUI
    assert not options.status
    assert options.app_arguments == ("--status", "--help")


def test_first_positional_starts_forwarded_arguments() -> None:
    options = parse_arguments(["scan", "--json", "--status"])

    assert options.app_arguments == ("scan", "--json", "--status")
    assert not options.status


def test_positional_and_separator_arguments_are_combined() -> None:
    options = parse_arguments(["doctor", "--", "--verbose"])

    assert options.app_arguments == ("doctor", "--verbose")


def test_split_passthrough_uses_first_separator() -> None:
    assert split_passthrough(["-y", "--", "a", "--", "b"]) == (["-y"], ["a", "--", "b"])


@pytest.mark.parametrize("argv", [["--status", "--uninstall"], ["--mode", "web"], ["--desconhecido"]])
def test_invalid_combinations_exit_with_usage_code(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        parse_arguments(argv)

    assert raised.value.code == 2
    assert "Argumentos inválidos" in capsys.readouterr().err


def test_help_is_in_portuguese(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        parse_arguments(["--help"])

    output = capsys.readouterr().out
    assert output.startswith("Uso: ")
    assert "Argumentos repassados ao ATROX" in output


def test_conflicts_with_detects_different_choices() -> None:
    options = InstallerOptions(mode=InterfaceMode.CLI)

    assert options.conflicts_with(InterfaceMode.GUI, DistributionFormat.SOURCE)
    assert not options.conflicts_with(InterfaceMode.CLI, DistributionFormat.BINARY)
    assert not InstallerOptions().conflicts_with(InterfaceMode.GUI, DistributionFormat.SOURCE)
