from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable
from typing import NoReturn

from metadata_extractor import TOOL_NAME, TOOL_VERSION
from metadata_extractor.application.options import (
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_FILES,
    DEFAULT_MAX_SIZE_MIB,
    MAX_DEPTH_RANGE,
    MAX_FILES_RANGE,
    MAX_SIZE_MIB_RANGE,
)

PROGRAM = "metadata-extractor"
OUTPUT_FORMATS = ("text", "json")
INVALID_USAGE = 2
DESCRIPTION = (
    f"{TOOL_NAME} {TOOL_VERSION}: mostra o que um arquivo revela nos metadados antes de ser publicado.\n"
    "Lê imagens (JPEG, PNG, TIFF, WebP), PDF e documentos do Office e do LibreOffice.\n"
    "Somente leitura local: nenhum tráfego de rede, nenhum arquivo alterado, links simbólicos nunca seguidos."
)
EPILOG = (
    "Exemplos:\n"
    "  metadata-extractor foto.jpg\n"
    "  metadata-extractor --dir=./publicar --plan\n"
    "  metadata-extractor --file=relatorio.pdf --format=json\n"
    "  metadata-extractor ./documentos --max-files=300 --max-depth=2\n\n"
    "Códigos de saída: 0 análise feita (completa ou parcial por limite), 1 nenhum arquivo pôde ser lido,\n"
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


class ExtractorArgumentParser(argparse.ArgumentParser):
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


def build_parser() -> ExtractorArgumentParser:
    parser = ExtractorArgumentParser(
        prog=PROGRAM,
        description=DESCRIPTION,
        epilog=EPILOG,
        add_help=False,
        allow_abbrev=False,
        formatter_class=PortugueseHelpFormatter,
    )
    target = parser.add_argument_group("Alvo (informe só um)")
    target.add_argument("target", nargs="?", metavar="CAMINHO", help="arquivo ou pasta para analisar")
    target.add_argument("--file", metavar="ARQUIVO", help="arquivo para analisar")
    target.add_argument("--dir", dest="directory", metavar="PASTA", help="pasta para analisar, com subpastas")
    execution = parser.add_argument_group("Execução")
    execution.add_argument("--plan", action="store_true", help="lista o que seria lido e sai, sem abrir conteúdo")
    execution.add_argument(
        "--max-files",
        type=bounded_integer(MAX_FILES_RANGE),
        default=DEFAULT_MAX_FILES,
        metavar="N",
        help=f"máximo de arquivos ({MAX_FILES_RANGE[0]} a {MAX_FILES_RANGE[1]}, padrão {DEFAULT_MAX_FILES})",
    )
    execution.add_argument(
        "--max-depth",
        type=bounded_integer(MAX_DEPTH_RANGE),
        default=DEFAULT_MAX_DEPTH,
        metavar="N",
        help=f"níveis de subpasta ({MAX_DEPTH_RANGE[0]} a {MAX_DEPTH_RANGE[1]}, padrão {DEFAULT_MAX_DEPTH})",
    )
    execution.add_argument(
        "--max-size-mib",
        type=bounded_integer(MAX_SIZE_MIB_RANGE),
        default=DEFAULT_MAX_SIZE_MIB,
        metavar="MIB",
        help=(
            f"tamanho máximo lido por arquivo ({MAX_SIZE_MIB_RANGE[0]} a {MAX_SIZE_MIB_RANGE[1]}, "
            f"padrão {DEFAULT_MAX_SIZE_MIB})"
        ),
    )
    output = parser.add_argument_group("Saída")
    output.add_argument("--format", choices=OUTPUT_FORMATS, default="text", help="formato da saída padrão")
    general = parser.add_argument_group("Geral")
    general.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    general.add_argument(
        "--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}", help="mostra a versão e sai"
    )
    return parser
