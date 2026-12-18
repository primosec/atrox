from __future__ import annotations

import socket
from collections.abc import Callable, Iterator
from typing import NoReturn

import pytest

from tests.fakes import LocalServer

LOOPBACK = frozenset({"127.0.0.1", "::1"})


def _refuse_network(*_args: object, **_kwargs: object) -> NoReturn:
    raise RuntimeError("Acesso à rede bloqueado durante os testes")


@pytest.fixture(autouse=True)
def only_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    original = socket.socket.connect

    def connect(self: socket.socket, address: tuple[str, int]) -> None:
        if address[0] not in LOOPBACK:
            _refuse_network()
        original(self, address)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", _refuse_network)
    monkeypatch.setattr(socket.socket, "sendto", _refuse_network)
    monkeypatch.setattr(socket, "create_connection", _refuse_network)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse_network)


@pytest.fixture
def serve() -> Iterator[Callable[[bytes], int]]:
    servers: list[LocalServer] = []

    def start(greeting: bytes) -> int:
        server = LocalServer(greeting)
        servers.append(server)
        return server.port

    yield start
    for server in servers:
        server.close()
