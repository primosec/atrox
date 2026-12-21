from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NoReturn

from url_collector import TOOL_NAME, TOOL_VERSION
from url_collector.application.options import (
    DEFAULT_WAYBACK_LIMIT,
    DEFAULT_WAYBACK_TIMEOUT,
    WAYBACK_LIMIT_RANGE,
    WAYBACK_TIMEOUT_RANGE,
)

PROGRAM = "url-collector"
OUTPUT_FORMATS = ("text", "json")
INVALID_USAGE = 2
DESCRIPTION = (
    f"{TOOL_NAME} {TOOL_VERSION}: organiza URLs públicas de um domínio para reconhecimento autorizado.\n"
    "Lê um arquivo local (lista de URLs, HTML salvo ou saída de outras ferramentas) e, com --wayback,\n"
    "consulta o índice da Wayback Machine. O alvo nunca é contatado. Sem --wayback, não há tráfego de rede."
)
EPILOG = (
    "Exemplos:\n"
    "  url-collector --input=urls.txt --domain=example.com --plan\n"
    "  url-collector --input=pagina.html --domain=example.com --subdomains\n"
    "  url-collector --domain=example.com --wayback --wayback-limit=2000\n"
    "  url-collector --input=urls.txt --domain=example.com --wayback --export-dir=/tmp/saida --format=json\n\n"
    "Códigos de saída: 0 URLs organizadas (completo ou parcial), 1 nenhuma URL obtida,\n"
    "2 entrada inválida, 3 interrompido (com o resultado parcial)."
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


class CollectorArgumentParser(argparse.ArgumentParser):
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


def build_parser() -> CollectorArgumentParser:
    parser = CollectorArgumentParser(
        prog=PROGRAM,
        description=DESCRIPTION,
        epilog=EPILOG,
        add_help=False,
        allow_abbrev=False,
        formatter_class=PortugueseHelpFormatter,
    )
    sources = parser.add_argument_group("Fontes (pelo menos uma)")
    sources.add_argument(
        "--input",
        type=Path,
        metavar="ARQUIVO",
        help="arquivo local de texto, até 16 MiB; links simbólicos são recusados",
    )
    sources.add_argument(
        "--wayback", action="store_true", help="consulta a Wayback Machine (tráfego passivo para terceiros)"
    )
    sources.add_argument(
        "--wayback-limit",
        type=bounded_integer(WAYBACK_LIMIT_RANGE),
        default=DEFAULT_WAYBACK_LIMIT,
        metavar="N",
        help=f"máximo de URLs pedidas ({WAYBACK_LIMIT_RANGE[0]} a {WAYBACK_LIMIT_RANGE[1]}, padrão "
        f"{DEFAULT_WAYBACK_LIMIT})",
    )
    sources.add_argument(
        "--wayback-timeout",
        type=bounded_integer(WAYBACK_TIMEOUT_RANGE),
        default=DEFAULT_WAYBACK_TIMEOUT,
        metavar="S",
        help=f"tempo máximo da consulta em segundos ({WAYBACK_TIMEOUT_RANGE[0]} a {WAYBACK_TIMEOUT_RANGE[1]}, "
        f"padrão {DEFAULT_WAYBACK_TIMEOUT})",
    )
    scope = parser.add_argument_group("Escopo")
    scope.add_argument("--domain", metavar="DOMÍNIO", help="domínio do escopo; o resto é contado e descartado")
    scope.add_argument("--subdomains", action="store_true", help="inclui os subdomínios no escopo")
    output = parser.add_argument_group("Saída")
    output.add_argument("--plan", action="store_true", help="mostra o que seria feito e sai, sem rede")
    output.add_argument("--format", choices=OUTPUT_FORMATS, default="text", help="formato da saída padrão")
    output.add_argument(
        "--export-dir",
        type=Path,
        metavar="PASTA",
        help="cria nesta pasta um arquivo novo com a lista limpa de URLs (0600, valores sensíveis mascarados)",
    )
    general = parser.add_argument_group("Geral")
    general.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    general.add_argument(
        "--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}", help="mostra a versão e sai"
    )
    return parser
