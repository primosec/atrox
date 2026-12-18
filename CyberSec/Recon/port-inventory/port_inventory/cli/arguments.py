from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable
from typing import NoReturn

from port_inventory import TOOL_NAME, TOOL_VERSION
from port_inventory.application.options import RATE_RANGE, TIMEOUT_MS_RANGE
from port_inventory.domain.services import PortSet

PROGRAM = "port-inventory"
OUTPUT_FORMATS = ("text", "json")
INVALID_USAGE = 2
DESCRIPTION = (
    f"{TOOL_NAME} {TOOL_VERSION}: inventário de portas TCP abertas em laboratório e redes próprias.\n"
    "Tráfego ativo: abre conexões TCP completas com o alvo, com taxa limitada, sem enviar dados e sem root.\n"
    "Por padrão só aceita redes privadas e o próprio computador."
)
EPILOG = (
    "Exemplos:\n"
    "  port-inventory 192.168.1.10 --plan\n"
    "  port-inventory 192.168.1.10 --banner\n"
    "  port-inventory 192.168.1.0/24 --port-set=web\n"
    "  port-inventory localhost --ports=22,80,8000-8100 --format=json\n\n"
    "Códigos de saída: 0 inventário feito (completo ou parcial por tempo), 1 nada testado com sucesso,\n"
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


class InventoryArgumentParser(argparse.ArgumentParser):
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


def build_parser() -> InventoryArgumentParser:
    parser = InventoryArgumentParser(
        prog=PROGRAM,
        description=DESCRIPTION,
        epilog=EPILOG,
        add_help=False,
        allow_abbrev=False,
        formatter_class=PortugueseHelpFormatter,
    )
    target = parser.add_argument_group("Alvo")
    target.add_argument("target", nargs="?", metavar="ALVO", help="IP, rede privada até /24 ou nome de host")
    target.add_argument(
        "--port-set",
        choices=[port_set.value for port_set in PortSet],
        default=PortSet.COMMON.value,
        help="conjunto de portas (padrão common); system testa de 1 a 1024",
    )
    target.add_argument("--ports", metavar="LISTA", help="portas e faixas, como 22,80,8000-8100; substitui --port-set")
    target.add_argument(
        "--authorized-public",
        action="store_true",
        help="declara que há autorização por escrito para testar um endereço público (um por vez)",
    )
    execution = parser.add_argument_group("Execução")
    execution.add_argument("--plan", action="store_true", help="mostra o que seria testado e sai, sem rede")
    execution.add_argument(
        "--rate",
        type=bounded_integer(RATE_RANGE),
        default=100,
        metavar="N",
        help=f"conexões por segundo ({RATE_RANGE[0]} a {RATE_RANGE[1]}, padrão 100)",
    )
    execution.add_argument(
        "--timeout-ms",
        type=bounded_integer(TIMEOUT_MS_RANGE),
        default=1_000,
        metavar="MS",
        help=f"espera por conexão ({TIMEOUT_MS_RANGE[0]} a {TIMEOUT_MS_RANGE[1]}, padrão 1000)",
    )
    execution.add_argument("--banner", action="store_true", help="lê o que o serviço enviar sozinho ao conectar")
    output = parser.add_argument_group("Saída")
    output.add_argument("--format", choices=OUTPUT_FORMATS, default="text", help="formato da saída padrão")
    general = parser.add_argument_group("Geral")
    general.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    general.add_argument(
        "--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}", help="mostra a versão e sai"
    )
    return parser
