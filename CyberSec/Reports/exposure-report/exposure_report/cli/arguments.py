from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NoReturn

from exposure_report import TOOL_NAME, TOOL_VERSION
from exposure_report.application.options import (
    DEFAULT_MAX_AGE_DAYS,
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_FILES,
    DEFAULT_TITLE,
    MAX_AGE_RANGE,
    MAX_DEPTH_RANGE,
    MAX_FILES_RANGE,
)
from exposure_report.domain.severity import Severity

PROGRAM = "exposure-report"
OUTPUT_FORMATS = ("text", "json")
SEVERITY_CHOICES = tuple(severity.value for severity in Severity)
INVALID_USAGE = 2
DESCRIPTION = (
    f"{TOOL_NAME} {TOOL_VERSION}: relatório consolidado da superfície de exposição.\n"
    "Lê os arquivos JSON salvos pelas ferramentas do ATROX (--format=json) em uma pasta local e monta o\n"
    "inventário de ativos e os achados com fonte, data e severidade. Nenhum tráfego de rede: só leitura local.\n"
    "Os achados são indícios para revisão em escopo autorizado, não vulnerabilidades confirmadas."
)
EPILOG = (
    "Ferramentas reconhecidas: ATROX Recon, Tech Fingerprint, ASN Explorer, Port Inventory, Network Mapper,\n"
    "URL Collector e Metadata Extractor (schema_version 1).\n\n"
    "Exemplos:\n"
    "  exposure-report --input-dir=resultados --plan\n"
    "  exposure-report --input-dir=resultados --output-dir=/tmp/relatorios\n"
    "  exposure-report --input-dir=resultados --min-severity=medium --title='Cliente X, dezembro'\n"
    "  exposure-report --input-dir=resultados --max-age-days=7 --format=json\n\n"
    "Severidade mínima: high (alta), medium (média), low (baixa) ou info (informativa, padrão).\n"
    "Códigos de saída: 0 relatório montado (completo ou parcial), 1 nenhuma fonte reconhecida,\n"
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


class ReportArgumentParser(argparse.ArgumentParser):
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


def build_parser() -> ReportArgumentParser:
    parser = ReportArgumentParser(
        prog=PROGRAM,
        description=DESCRIPTION,
        epilog=EPILOG,
        add_help=False,
        allow_abbrev=False,
        formatter_class=PortugueseHelpFormatter,
    )
    source = parser.add_argument_group("Entrada")
    source.add_argument(
        "--input-dir",
        type=Path,
        required=True,
        metavar="PASTA",
        help="pasta com os JSON das ferramentas; links simbólicos não são seguidos",
    )
    source.add_argument(
        "--max-files",
        type=bounded_integer(MAX_FILES_RANGE),
        default=DEFAULT_MAX_FILES,
        metavar="N",
        help=f"máximo de arquivos JSON lidos ({MAX_FILES_RANGE[0]} a {MAX_FILES_RANGE[1]}, padrão {DEFAULT_MAX_FILES})",
    )
    source.add_argument(
        "--max-depth",
        type=bounded_integer(MAX_DEPTH_RANGE),
        default=DEFAULT_MAX_DEPTH,
        metavar="N",
        help=f"níveis de subpasta ({MAX_DEPTH_RANGE[0]} a {MAX_DEPTH_RANGE[1]}, padrão {DEFAULT_MAX_DEPTH})",
    )
    content = parser.add_argument_group("Conteúdo")
    content.add_argument(
        "--title", default=DEFAULT_TITLE, metavar="TEXTO", help="título do relatório (até 120 caracteres)"
    )
    content.add_argument(
        "--min-severity",
        choices=SEVERITY_CHOICES,
        default=Severity.INFO.value,
        help="severidade mínima dos achados listados (padrão info)",
    )
    content.add_argument(
        "--max-age-days",
        type=bounded_integer(MAX_AGE_RANGE),
        default=DEFAULT_MAX_AGE_DAYS,
        metavar="DIAS",
        help=f"resultados mais velhos que isso ficam marcados como antigos ({MAX_AGE_RANGE[0]} a "
        f"{MAX_AGE_RANGE[1]}, padrão {DEFAULT_MAX_AGE_DAYS})",
    )
    output = parser.add_argument_group("Saída")
    output.add_argument(
        "--output-dir",
        type=Path,
        metavar="PASTA",
        help="cria nesta pasta um relatório Markdown novo (0600, sem sobrescrever)",
    )
    output.add_argument("--plan", action="store_true", help="lista o que seria lido e gerado e sai, sem abrir os JSON")
    output.add_argument("--format", choices=OUTPUT_FORMATS, default="text", help="formato da saída padrão")
    general = parser.add_argument_group("Geral")
    general.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    general.add_argument(
        "--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}", help="mostra a versão e sai"
    )
    return parser
