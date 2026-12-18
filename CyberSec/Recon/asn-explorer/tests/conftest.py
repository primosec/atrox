from __future__ import annotations

import socket
from typing import NoReturn

import pytest


def _refuse_network(*_args: object, **_kwargs: object) -> NoReturn:
    raise RuntimeError("Acesso à rede bloqueado durante os testes")


@pytest.fixture(autouse=True)
def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _refuse_network)
    monkeypatch.setattr(socket.socket, "connect_ex", _refuse_network)
    monkeypatch.setattr(socket.socket, "sendto", _refuse_network)
    monkeypatch.setattr(socket, "create_connection", _refuse_network)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse_network)
