from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable
from typing import NoReturn

from tech_fingerprint import TOOL_NAME, TOOL_VERSION

PROGRAM = "tech-fingerprint"
OUTPUT_FORMATS = ("text", "json")
INVALID_USAGE = 2
DESCRIPTION = (
    f"{TOOL_NAME} {TOOL_VERSION}: identificação autorizada das tecnologias de uma aplicação web.\n"
    "Faz uma única requisição GET ativa à página informada e segue redirecionamentos somente dentro do mesmo\n"
    "site. Não faz crawling, força bruta nem varredura de portas."
)
EPILOG = (
    "Exemplos:\n"
    "  tech-fingerprint example.com --plan\n"
    "  tech-fingerprint https://www.example.com/\n"
    "  tech-fingerprint http://localhost:3000/ --format=json\n"
    "  tech-fingerprint https://lab.local/ --tls-no-verify\n\n"
    "Códigos de saída: 0 análise concluída, 1 página não obtida, 2 entrada inválida, 3 interrompido."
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


class FingerprintArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.print_usage()
        self.exit(INVALID_USAGE, f"Erro nos argumentos: {message}\n")


def bounded_integer(minimum: int, maximum: int) -> Callable[[str], int]:
    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"esperado um inteiro, recebido {text!r}") from None
        if not minimum <= value <= maximum:
            raise argparse.ArgumentTypeError(f"valor fora da faixa {minimum} a {maximum}: {value}")
        return value

    return parse


def build_parser() -> FingerprintArgumentParser:
    parser = FingerprintArgumentParser(
        prog=PROGRAM,
        description=DESCRIPTION,
        epilog=EPILOG,
        add_help=False,
        formatter_class=PortugueseHelpFormatter,
    )
    target = parser.add_argument_group("Alvo")
    target.add_argument("target", nargs="?", metavar="ALVO", help="URL http(s) ou domínio; sem esquema usa https://")
    execution = parser.add_argument_group("Execução")
    execution.add_argument("--plan", action="store_true", help="mostra a requisição planejada e sai, sem rede")
    execution.add_argument(
        "--timeout",
        type=bounded_integer(1, 60),
        default=10,
        metavar="SEGUNDOS",
        help="tempo máximo por requisição (1 a 60, padrão 10)",
    )
    execution.add_argument(
        "--max-kb",
        type=bounded_integer(16, 4_096),
        default=512,
        metavar="KIB",
        help="corpo máximo analisado (16 a 4096, padrão 512)",
    )
    execution.add_argument(
        "--max-redirects",
        type=bounded_integer(0, 5),
        default=3,
        metavar="N",
        help="redirecionamentos seguidos dentro do mesmo site (0 a 5, padrão 3)",
    )
    execution.add_argument(
        "--tls-no-verify",
        action="store_true",
        help="aceita certificado TLS inválido; use somente em laboratório próprio",
    )
    output = parser.add_argument_group("Saída")
    output.add_argument("--format", choices=OUTPUT_FORMATS, default="text", help="formato da saída padrão")
    general = parser.add_argument_group("Geral")
    general.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    general.add_argument(
        "--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}", help="mostra a versão e sai"
    )
    return parser
