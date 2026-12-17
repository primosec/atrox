from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field


@dataclass
class FakeResponse:
    status: int = 200
    reason: str = "OK"
    headers: Sequence[tuple[str, str]] = ()
    body: bytes = b""
    position: int = 0

    def getheaders(self) -> list[tuple[str, str]]:
        return list(self.headers)

    def read(self, amount: int | None = None, /) -> bytes:
        end = len(self.body) if amount is None else self.position + amount
        chunk = self.body[self.position : end]
        self.position += len(chunk)
        return chunk


@dataclass
class FakeConnection:
    response: FakeResponse | Exception
    requests: list[tuple[str, str, dict[str, str]]] = field(default_factory=list)
    closed: bool = False

    def request(self, method: str, url: str, *, headers: Mapping[str, str]) -> None:
        self.requests.append((method, url, dict(headers)))

    def getresponse(self) -> FakeResponse:
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def close(self) -> None:
        self.closed = True


@dataclass
class ConnectionScript:
    responses: dict[tuple[str, str, int], list[FakeResponse | Exception]]
    opened: list[tuple[str, str, int]] = field(default_factory=list)
    connections: list[FakeConnection] = field(default_factory=list)

    def __call__(self, scheme: str, host: str, port: int, timeout: float) -> FakeConnection:
        key = (scheme, host, port)
        self.opened.append(key)
        connection = FakeConnection(self.responses[key].pop(0))
        self.connections.append(connection)
        return connection
