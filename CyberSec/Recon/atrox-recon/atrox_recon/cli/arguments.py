from __future__ import annotations

import argparse
import ipaddress
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NoReturn

from atrox_recon import TOOL_NAME, TOOL_VERSION
from atrox_recon.reports.formats import ReportFormat

PROGRAM = "atrox-recon"
SKIPPABLE_MODULES = ("dns", "rdap", "ip")
OUTPUT_FORMATS = ("text", "json")
INVALID_USAGE = 2
DESCRIPTION = (
    f"{TOOL_NAME} {TOOL_VERSION}: reconhecimento técnico autorizado de domínios e endereços IP.\n"
    "Por padrão faz somente consultas passivas (DNS, RDAP e ASN). Consultas que tocam o alvo diretamente\n"
    "(TLS e HTTP) e fontes de terceiros para subdomínios só rodam com as opções explícitas abaixo."
)
EPILOG = (
    "Exemplos:\n"
    "  atrox-recon example.com --plan\n"
    "  atrox-recon example.com --tls --http\n"
    "  atrox-recon example.com --subdomains=www.example.com,api.example.com --passive-sources\n"
    "  atrox-recon 192.0.2.10 --format=json --no-report\n\n"
    "Códigos de saída: 0 completo, 1 parcial ou com falhas, 2 entrada inválida, 3 cancelado."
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


class ReconArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.print_usage()
        self.exit(INVALID_USAGE, f"Erro nos argumentos: {message}\n")


def build_parser() -> ReconArgumentParser:
    parser = ReconArgumentParser(
        prog=PROGRAM,
        description=DESCRIPTION,
        epilog=EPILOG,
        add_help=False,
        formatter_class=PortugueseHelpFormatter,
    )
    target = parser.add_argument_group("Alvo")
    target.add_argument("target", nargs="?", metavar="ALVO", help="domínio, endereço IP ou URL http(s) a analisar")
    target.add_argument(
        "--subdomain",
        action="append",
        default=[],
        metavar="NOME",
        help="subdomínio conhecido a verificar (pode repetir)",
    )
    target.add_argument("--subdomains", default="", metavar="LISTA", help="subdomínios separados por vírgula")
    modules = parser.add_argument_group("Módulos")
    modules.add_argument(
        "--skip",
        action="append",
        default=[],
        choices=SKIPPABLE_MODULES,
        help="desativa um módulo passivo (pode repetir)",
    )
    modules.add_argument(
        "--passive-sources",
        action="store_true",
        help="busca subdomínios em logs públicos de Certificate Transparency (crt.sh, serviço de terceiros)",
    )
    modules.add_argument("--tls", action="store_true", help="ATIVO: handshake TLS com o alvo na porta 443")
    modules.add_argument(
        "--tls-inspect-invalid",
        action="store_true",
        help="ATIVO: se a validação falhar, faz um segundo handshake sem validação só para ler o certificado",
    )
    modules.add_argument("--http", action="store_true", help="ATIVO: lê os cabeçalhos HTTP e HTTPS do alvo")
    execution = parser.add_argument_group("Execução")
    execution.add_argument(
        "--plan",
        action="store_true",
        help="lista as consultas que seriam feitas e sai sem acessar a rede",
    )
    execution.add_argument("--resolver", type=_ip_address, metavar="IP", help="resolvedor DNS a usar")
    execution.add_argument(
        "--timeout",
        type=_bounded_integer(1, 60),
        metavar="SEGUNDOS",
        help="tempo máximo por consulta (1 a 60)",
    )
    execution.add_argument(
        "--budget",
        type=_bounded_integer(10, 3_600),
        metavar="SEGUNDOS",
        help="tempo máximo total da análise (10 a 3600, padrão 240)",
    )
    output = parser.add_argument_group("Saída")
    output.add_argument("--format", choices=OUTPUT_FORMATS, default="text", help="formato da saída padrão")
    output.add_argument("--output-dir", type=Path, metavar="DIRETÓRIO", help="diretório dos relatórios")
    output.add_argument(
        "--report-format",
        action="append",
        default=[],
        choices=[report_format.value for report_format in ReportFormat],
        help="formato de relatório a gravar (pode repetir; padrão: json, txt e html)",
    )
    output.add_argument("--no-report", action="store_true", help="não grava arquivos de relatório")
    output.add_argument("-v", "--verbose", action="count", default=0, help="mais diagnóstico no stderr (-v, -vv)")
    general = parser.add_argument_group("Geral")
    general.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    general.add_argument(
        "--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}", help="mostra a versão e sai"
    )
    return parser


def split_list(text: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in text.split(",") if item.strip())


def _ip_address(text: str) -> str:
    try:
        return str(ipaddress.ip_address(text.strip()))
    except ValueError:
        raise argparse.ArgumentTypeError(f"endereço IP inválido: {text!r}") from None


def _bounded_integer(minimum: int, maximum: int) -> Callable[[str], int]:
    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"informe um número inteiro entre {minimum} e {maximum}") from None
        if not minimum <= value <= maximum:
            raise argparse.ArgumentTypeError(f"informe um número inteiro entre {minimum} e {maximum}")
        return value

    return parse
