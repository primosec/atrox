from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from typing import NoReturn

from installer.errors import ExitCode
from installer.models import DistributionFormat, InterfaceMode

PASSTHROUGH_SEPARATOR = "--"
ENGLISH_USAGE_PREFIX = "usage: "

DESCRIPTION = (
    "Instala, configura e inicia o ATROX. Na primeira execução o assistente detecta o sistema operacional "
    "e pergunta se você quer o aplicativo desktop ou a CLI, a partir do código-fonte ou como binário. "
    "Nas execuções seguintes a escolha salva é usada diretamente."
)

EPILOG = """Exemplos:
  ./run.sh                          primeira execução: assistente; depois: inicia o ATROX
  ./run.sh doctor                   repassa o comando "doctor" para a CLI instalada
  ./run.sh -- --help                repassa "--help" para o ATROX
  ./run.sh --mode cli --format source --yes
                                    instalação não interativa da CLI a partir do código-fonte
  ./run.sh --reconfigure            refaz as perguntas e reinstala
  ./run.sh --status                 mostra a instalação registrada
  ./run.sh --uninstall              remove a instalação (os dados do usuário são preservados por padrão)

No Windows use run.cmd com os mesmos argumentos."""


@dataclass(frozen=True, slots=True)
class InstallerOptions:
    reconfigure: bool = False
    mode: InterfaceMode | None = None
    distribution: DistributionFormat | None = None
    assume_yes: bool = False
    uninstall: bool = False
    status: bool = False
    no_launch: bool = False
    app_arguments: tuple[str, ...] = ()

    def conflicts_with(self, mode: InterfaceMode, distribution: DistributionFormat) -> bool:
        mode_differs = self.mode is not None and self.mode is not mode
        distribution_differs = self.distribution is not None and self.distribution is not distribution
        return mode_differs or distribution_differs


class _InstallerArgumentParser(argparse.ArgumentParser):
    def format_usage(self) -> str:
        return _translate_usage_prefix(super().format_usage())

    def format_help(self) -> str:
        return _translate_usage_prefix(super().format_help())

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(ExitCode.USAGE, f"[erro] Argumentos inválidos: {message}. Use --help para ver as opções.\n")


def _translate_usage_prefix(text: str) -> str:
    return text.replace(ENGLISH_USAGE_PREFIX, "Uso: ", 1) if text.startswith(ENGLISH_USAGE_PREFIX) else text


def split_passthrough(argv: Sequence[str]) -> tuple[list[str], list[str]]:
    arguments = list(argv)
    if PASSTHROUGH_SEPARATOR not in arguments:
        return arguments, []
    index = arguments.index(PASSTHROUGH_SEPARATOR)
    return arguments[:index], arguments[index + 1 :]


def build_parser() -> argparse.ArgumentParser:
    parser = _InstallerArgumentParser(
        prog="run",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        add_help=False,
    )
    options = parser.add_argument_group("Opções")
    options.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    actions = options.add_mutually_exclusive_group()
    actions.add_argument("--reconfigure", action="store_true", help="refaz as perguntas e reinstala")
    actions.add_argument("--status", action="store_true", help="mostra a instalação registrada e sai")
    actions.add_argument("--uninstall", action="store_true", help="remove a instalação com confirmação")
    options.add_argument(
        "--mode",
        choices=[mode.value for mode in InterfaceMode],
        help="interface: gui (aplicativo desktop) ou cli",
    )
    options.add_argument(
        "--format",
        dest="distribution",
        choices=[distribution.value for distribution in DistributionFormat],
        help="formato: source (código-fonte) ou binary (binário standalone)",
    )
    options.add_argument(
        "-y",
        "--yes",
        dest="assume_yes",
        action="store_true",
        help="não faz perguntas e usa as respostas padrão (nunca apaga dados do usuário)",
    )
    options.add_argument("--no-launch", action="store_true", help="instala ou atualiza sem iniciar o ATROX")
    passthrough = parser.add_argument_group("Argumentos repassados ao ATROX")
    passthrough.add_argument(
        "app_arguments",
        nargs=argparse.REMAINDER,
        metavar="ARGUMENTOS",
        help="comando e argumentos do ATROX; use -- antes de argumentos que começam com hífen",
    )
    return parser


def parse_arguments(argv: Sequence[str]) -> InstallerOptions:
    installer_arguments, passthrough = split_passthrough(argv)
    namespace = build_parser().parse_args(installer_arguments)
    return InstallerOptions(
        reconfigure=bool(namespace.reconfigure),
        mode=InterfaceMode(namespace.mode) if namespace.mode else None,
        distribution=DistributionFormat(namespace.distribution) if namespace.distribution else None,
        assume_yes=bool(namespace.assume_yes),
        uninstall=bool(namespace.uninstall),
        status=bool(namespace.status),
        no_launch=bool(namespace.no_launch),
        app_arguments=(*namespace.app_arguments, *passthrough),
    )
