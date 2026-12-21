from __future__ import annotations

import socket
from pathlib import Path
from typing import NoReturn

import pytest

from tests import builders


def _refuse_network(*_args: object, **_kwargs: object) -> NoReturn:
    raise RuntimeError("Acesso à rede bloqueado: a ferramenta não usa rede")


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("connect", "connect_ex", "sendto", "sendall", "send", "bind"):
        monkeypatch.setattr(socket.socket, name, _refuse_network)
    monkeypatch.setattr(socket, "create_connection", _refuse_network)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse_network)
    monkeypatch.setattr(socket, "gethostbyname", _refuse_network)


@pytest.fixture
def sample_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "publicar"
    folder.mkdir()
    (folder / "foto.jpg").write_bytes(builders.photo_jpeg())
    (folder / "proposta.docx").write_bytes(builders.docx_bytes())
    (folder / "relatorio.pdf").write_bytes(builders.pdf_bytes({"Author": "Fulano de Tal", "Producer": "Gerador 1.0"}))
    (folder / "leia.txt").write_text("sem metadados", encoding="utf-8")
    return folder
