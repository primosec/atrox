from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable
from typing import NoReturn

from network_mapper import TOOL_NAME, TOOL_VERSION
from network_mapper.application.options import DEFAULT_RATE, DEFAULT_TIMEOUT_MS, RATE_RANGE, TIMEOUT_MS_RANGE

PROGRAM = "network-mapper"
OUTPUT_FORMATS = ("text", "json")
INVALID_USAGE = 2
DESCRIPTION = (
    f"{TOOL_NAME} {TOOL_VERSION}: mapeamento de redes privadas autorizadas, sem root.\n"
    "Responde quem está ativo na rede e o que é cada um (MAC, fabricante, gateway, este computador).\n"
    "Tráfego ativo: abre conexões TCP completas com poucas portas de cada host, com taxa limitada e sem enviar\n"
    "dados; depois lê o cache ARP do próprio computador. Só aceita redes privadas e o próprio computador."
)
EPILOG = (
    "Exemplos:\n"
    "  network-mapper --local --plan\n"
    "  network-mapper --local\n"
    "  network-mapper 192.168.1.0/24 --names\n"
    "  network-mapper 10.0.0.0/23 --rate=200 --timeout-ms=500 --format=json\n\n"
    "Códigos de saída: 0 mapa feito (completo ou parcial por tempo), 1 nenhuma conexão feita com sucesso,\n"
    "2 entrada inválida ou fora do escopo, 3 interrompido (com o resultado parcial)."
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


class MapperArgumentParser(argparse.ArgumentParser):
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


def build_parser() -> MapperArgumentParser:
    parser = MapperArgumentParser(
        prog=PROGRAM,
        description=DESCRIPTION,
        epilog=EPILOG,
        add_help=False,
        allow_abbrev=False,
        formatter_class=PortugueseHelpFormatter,
    )
    target = parser.add_argument_group("Alvo (informe um alvo ou --local)")
    target.add_argument(
        "target", nargs="?", metavar="ALVO", help="rede privada até /22 (IPv6 até /120) ou um IP privado"
    )
    target.add_argument(
        "--local",
        action="store_true",
        help="mapeia a rede privada da rota padrão deste computador, descoberta sem enviar pacotes",
    )
    execution = parser.add_argument_group("Execução")
    execution.add_argument("--plan", action="store_true", help="mostra o que seria testado e sai, sem rede")
    execution.add_argument(
        "--rate",
        type=bounded_integer(RATE_RANGE),
        default=DEFAULT_RATE,
        metavar="N",
        help=f"conexões por segundo ({RATE_RANGE[0]} a {RATE_RANGE[1]}, padrão {DEFAULT_RATE})",
    )
    execution.add_argument(
        "--timeout-ms",
        type=bounded_integer(TIMEOUT_MS_RANGE),
        default=DEFAULT_TIMEOUT_MS,
        metavar="MS",
        help=f"espera por conexão ({TIMEOUT_MS_RANGE[0]} a {TIMEOUT_MS_RANGE[1]}, padrão {DEFAULT_TIMEOUT_MS})",
    )
    execution.add_argument(
        "--names",
        action="store_true",
        help="consulta o nome reverso (PTR) dos hosts ativos no DNS configurado no sistema",
    )
    output = parser.add_argument_group("Saída")
    output.add_argument("--format", choices=OUTPUT_FORMATS, default="text", help="formato da saída padrão")
    general = parser.add_argument_group("Geral")
    general.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    general.add_argument(
        "--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}", help="mostra a versão e sai"
    )
    return parser
