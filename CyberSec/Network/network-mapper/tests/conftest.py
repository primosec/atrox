from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import NoReturn

import pytest

from tests.fakes import LocalServer
from tests.samples import ARP, FIB_TRIE, IF_INET6, ROUTE

LOOPBACK = (ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128"))


def _refuse_network(*_args: object, **_kwargs: object) -> NoReturn:
    raise RuntimeError("Acesso à rede bloqueado durante os testes")


def _is_loopback(host: str) -> bool:
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(address.version == network.version and address in network for network in LOOPBACK)


@pytest.fixture(autouse=True)
def only_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    original = socket.socket.connect

    def connect(self: socket.socket, address: tuple[str, int]) -> None:
        if not _is_loopback(address[0]):
            _refuse_network()
        original(self, address)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", _refuse_network)
    monkeypatch.setattr(socket.socket, "sendto", _refuse_network)
    monkeypatch.setattr(socket, "create_connection", _refuse_network)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse_network)
    monkeypatch.setattr(socket, "gethostbyaddr", _refuse_network)


@pytest.fixture
def serve() -> Iterator[Callable[[str, int], int]]:
    servers: list[LocalServer] = []

    def start(address: str = "127.0.0.1", port: int = 0) -> int:
        server = LocalServer(address, port)
        servers.append(server)
        return server.port

    yield start
    for server in servers:
        server.close()


@pytest.fixture
def proc_root(tmp_path: Path) -> Path:
    net = tmp_path / "net"
    net.mkdir()
    for name, content in {"route": ROUTE, "fib_trie": FIB_TRIE, "if_inet6": IF_INET6, "arp": ARP}.items():
        (net / name).write_text(content, encoding="utf-8")
    return tmp_path
