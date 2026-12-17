from __future__ import annotations

import ipaddress
import secrets
import socket
import struct
import time
from collections.abc import Callable
from typing import Protocol

from atrox_recon.domain.dns import DnsResponse, DnsStatus, RecordType
from atrox_recon.domain.errors import ConfigurationError, NetworkError, ProtocolError, QueryTimeoutError
from atrox_recon.infrastructure.dns_wire import DecodedMessage, TransactionMismatchError, decode_message, encode_query

DNS_PORT = 53
UDP_BUFFER_SIZE = 65_535
TCP_LENGTH = struct.Struct("!H")
TRANSACTION_ID_LIMIT = 65_536
RCODE_STATUS: dict[int, DnsStatus] = {
    0: DnsStatus.NOERROR,
    2: DnsStatus.SERVFAIL,
    3: DnsStatus.NXDOMAIN,
    5: DnsStatus.REFUSED,
}


class DatagramSocket(Protocol):
    def settimeout(self, value: float | None, /) -> None: ...

    def connect(self, address: tuple[str, int], /) -> None: ...

    def send(self, data: bytes, /) -> int: ...

    def recv(self, size: int, /) -> bytes: ...

    def close(self) -> None: ...


class StreamSocket(Protocol):
    def settimeout(self, value: float | None, /) -> None: ...

    def sendall(self, data: bytes, /) -> None: ...

    def recv(self, size: int, /) -> bytes: ...

    def close(self) -> None: ...


DatagramFactory = Callable[[int, int], DatagramSocket]
StreamConnector = Callable[[tuple[str, int], float], StreamSocket]


def random_transaction_id() -> int:
    return secrets.randbelow(TRANSACTION_ID_LIMIT)


class SocketDnsResolver:
    def __init__(
        self,
        address: str,
        *,
        port: int = DNS_PORT,
        retries: int = 1,
        datagram_factory: DatagramFactory = socket.socket,
        stream_connector: StreamConnector = socket.create_connection,
        transaction_ids: Callable[[], int] = random_transaction_id,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        try:
            parsed = ipaddress.ip_address(address)
        except ValueError:
            raise ConfigurationError(f"Resolvedor DNS inválido: {address!r}; informe um endereço IP") from None
        self._address = str(parsed)
        self._family = socket.AF_INET6 if parsed.version == 6 else socket.AF_INET
        self._port = port
        self._retries = retries
        self._datagram_factory = datagram_factory
        self._stream_connector = stream_connector
        self._transaction_ids = transaction_ids
        self._monotonic = monotonic

    @property
    def server(self) -> str:
        if self._port == DNS_PORT:
            return self._address
        return f"{self._address} porta {self._port}"

    def resolve(self, name: str, rtype: RecordType, *, timeout: float) -> DnsResponse:
        transaction_id = self._transaction_ids()
        query = encode_query(transaction_id, name, rtype)
        message = self._over_udp(query, transaction_id, name, rtype, timeout)
        if message.truncated:
            message = self._over_tcp(query, transaction_id, name, rtype, timeout)
        return DnsResponse(RCODE_STATUS.get(message.rcode, DnsStatus.OTHER), message.records)

    def _over_udp(
        self,
        query: bytes,
        transaction_id: int,
        name: str,
        rtype: RecordType,
        timeout: float,
    ) -> DecodedMessage:
        attempts = self._retries + 1
        for attempt in range(1, attempts + 1):
            try:
                return self._udp_exchange(query, transaction_id, name, rtype, timeout)
            except QueryTimeoutError:
                if attempt == attempts:
                    raise
        raise QueryTimeoutError(f"Sem resposta do resolvedor {self.server}")

    def _udp_exchange(
        self,
        query: bytes,
        transaction_id: int,
        name: str,
        rtype: RecordType,
        timeout: float,
    ) -> DecodedMessage:
        deadline = self._monotonic() + timeout
        sock = self._datagram_factory(self._family, socket.SOCK_DGRAM)
        try:
            sock.settimeout(timeout)
            sock.connect((self._address, self._port))
            sock.send(query)
            while True:
                remaining = deadline - self._monotonic()
                if remaining <= 0:
                    raise QueryTimeoutError(f"Sem resposta do resolvedor {self.server}")
                sock.settimeout(remaining)
                data = sock.recv(UDP_BUFFER_SIZE)
                try:
                    return decode_message(data, transaction_id=transaction_id, name=name, rtype=rtype)
                except TransactionMismatchError:
                    continue
        except TimeoutError:
            raise QueryTimeoutError(f"Sem resposta do resolvedor {self.server}") from None
        except OSError as error:
            raise NetworkError(f"Falha de comunicação com o resolvedor {self.server}: {_reason(error)}") from None
        finally:
            sock.close()

    def _over_tcp(
        self,
        query: bytes,
        transaction_id: int,
        name: str,
        rtype: RecordType,
        timeout: float,
    ) -> DecodedMessage:
        try:
            connection = self._stream_connector((self._address, self._port), timeout)
        except TimeoutError:
            raise QueryTimeoutError(f"Sem resposta TCP do resolvedor {self.server}") from None
        except OSError as error:
            raise NetworkError(f"Falha TCP com o resolvedor {self.server}: {_reason(error)}") from None
        try:
            connection.settimeout(timeout)
            connection.sendall(TCP_LENGTH.pack(len(query)) + query)
            (length,) = TCP_LENGTH.unpack(_receive_exact(connection, TCP_LENGTH.size))
            data = _receive_exact(connection, length)
        except TimeoutError:
            raise QueryTimeoutError(f"Sem resposta TCP do resolvedor {self.server}") from None
        except OSError as error:
            raise NetworkError(f"Falha TCP com o resolvedor {self.server}: {_reason(error)}") from None
        finally:
            connection.close()
        try:
            return decode_message(data, transaction_id=transaction_id, name=name, rtype=rtype)
        except TransactionMismatchError as error:
            raise ProtocolError(str(error)) from None


def _receive_exact(connection: StreamSocket, size: int) -> bytes:
    buffer = bytearray()
    while len(buffer) < size:
        chunk = connection.recv(size - len(buffer))
        if not chunk:
            raise ProtocolError("Conexão DNS encerrada antes do fim da resposta")
        buffer.extend(chunk)
    return bytes(buffer)


def _reason(error: OSError) -> str:
    return error.strerror or type(error).__name__
