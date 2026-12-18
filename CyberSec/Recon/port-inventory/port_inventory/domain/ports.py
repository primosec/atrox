from __future__ import annotations

import re
from collections.abc import Sequence

from port_inventory.domain.errors import InvalidOptionError
from port_inventory.domain.text import printable

MAX_PORT = 65_535
MAX_SPEC_LENGTH = 1_024
PART = re.compile(r"(\d{1,5})(?:-(\d{1,5}))?", re.ASCII)


def parse_ports(spec: str) -> tuple[int, ...]:
    text = spec.strip()
    if not text:
        raise InvalidOptionError("Lista de portas vazia: use por exemplo 22,80,8000-8100")
    if len(text) > MAX_SPEC_LENGTH:
        raise InvalidOptionError(f"Lista de portas acima de {MAX_SPEC_LENGTH} caracteres")
    ports: set[int] = set()
    for part in text.split(","):
        ports.update(_part(part.strip()))
    return tuple(sorted(ports))


def describe_ports(ports: Sequence[int]) -> str:
    ordered = sorted(set(ports))
    groups: list[tuple[int, int]] = []
    for port in ordered:
        if groups and port == groups[-1][1] + 1:
            groups[-1] = (groups[-1][0], port)
        else:
            groups.append((port, port))
    return ",".join(str(first) if first == last else f"{first}-{last}" for first, last in groups)


def _part(text: str) -> range:
    match = PART.fullmatch(text)
    if match is None:
        raise InvalidOptionError(f"Porta ou faixa inválida: {printable(text, 40) or 'vazia'}")
    first = int(match.group(1))
    last = int(match.group(2) or match.group(1))
    if not 1 <= first <= MAX_PORT or not 1 <= last <= MAX_PORT:
        raise InvalidOptionError(f"Porta fora da faixa 1 a {MAX_PORT}: {text}")
    if first > last:
        raise InvalidOptionError(f"Faixa de portas invertida: {text}")
    return range(first, last + 1)
