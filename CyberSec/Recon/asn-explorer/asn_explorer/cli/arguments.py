from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable
from typing import NoReturn

from asn_explorer import TOOL_NAME, TOOL_VERSION
from asn_explorer.application.options import MAX_NEIGHBOURS_RANGE, MAX_PREFIXES_RANGE, TIMEOUT_RANGE

PROGRAM = "asn-explorer"
OUTPUT_FORMATS = ("text", "json")
INVALID_USAGE = 2
DESCRIPTION = (
    f"{TOOL_NAME} {TOOL_VERSION}: análise passiva de um sistema autônomo (ASN).\n"
    "Consulta somente fontes públicas (diretório RDAP da IANA, RDAP do registro regional e RIPEstat):\n"
    "o alvo nunca é contatado. Não faz varredura, traceroute nem sessão BGP."
)
EPILOG = (
    "Exemplos:\n"
    "  asn-explorer AS13335 --plan\n"
    "  asn-explorer AS13335\n"
    "  asn-explorer 1.1.1.1 --max-prefixes=100\n"
    "  asn-explorer 28573 --registry-only --format=json\n\n"
    "Códigos de saída: 0 dados obtidos (completos ou parciais), 1 nenhum dado obtido, 2 entrada inválida,\n"
    "3 interrompido."
)


class PortugueseHelpFormatter(argparse.RawDescriptionHelpFormatter):
    def add_usage(
        self,
        usage: str | None,
        actions: Iterable[argparse.Action],
        groups: Iterable[argparse._MutuallyExclusiveGroup],
        prefix: str | None = None,
    ) -> None:
        super().add_usage(usage, actions, groups, prefix or "Uso: ")


class ExplorerArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.print_usage()
        self.exit(INVALID_USAGE, f"Erro nos argumentos: {message}\n")


def bounded_integer(limits: tuple[int, int]) -> Callable[[str], int]:
    minimum, maximum = limits

    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"esperado um inteiro, recebido {text!r}") from None
        if not minimum <= value <= maximum:
            raise argparse.ArgumentTypeError(f"valor fora da faixa {minimum} a {maximum}: {value}")
        return value

    return parse


def build_parser() -> ExplorerArgumentParser:
    parser = ExplorerArgumentParser(
        prog=PROGRAM,
        description=DESCRIPTION,
        epilog=EPILOG,
        add_help=False,
        formatter_class=PortugueseHelpFormatter,
    )
    target = parser.add_argument_group("Alvo")
    target.add_argument(
        "target", nargs="?", metavar="ALVO", help="ASN (AS13335, 13335 ou asdot AS1.10) ou endereço IP público"
    )
    execution = parser.add_argument_group("Execução")
    execution.add_argument("--plan", action="store_true", help="mostra as consultas planejadas e sai, sem rede")
    execution.add_argument(
        "--registry-only",
        action="store_true",
        help="consulta só o registro RDAP, sem dados de roteamento do RIPEstat (exige ASN como alvo)",
    )
    execution.add_argument(
        "--timeout",
        type=bounded_integer(TIMEOUT_RANGE),
        default=20,
        metavar="SEGUNDOS",
        help=f"tempo máximo por consulta ({TIMEOUT_RANGE[0]} a {TIMEOUT_RANGE[1]}, padrão 20)",
    )
    output = parser.add_argument_group("Saída")
    output.add_argument(
        "--max-prefixes",
        type=bounded_integer(MAX_PREFIXES_RANGE),
        default=30,
        metavar="N",
        help=f"prefixos listados ({MAX_PREFIXES_RANGE[0]} a {MAX_PREFIXES_RANGE[1]}, padrão 30); contagens são totais",
    )
    output.add_argument(
        "--max-neighbours",
        type=bounded_integer(MAX_NEIGHBOURS_RANGE),
        default=15,
        metavar="N",
        help=f"vizinhos listados ({MAX_NEIGHBOURS_RANGE[0]} a {MAX_NEIGHBOURS_RANGE[1]}, padrão 15)",
    )
    output.add_argument("--format", choices=OUTPUT_FORMATS, default="text", help="formato da saída padrão")
    general = parser.add_argument_group("Geral")
    general.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    general.add_argument(
        "--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}", help="mostra a versão e sai"
    )
    return parser
