from __future__ import annotations

import struct
from collections.abc import Sequence
from pathlib import Path

import pytest

from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.dns import DnsResponse, DnsStatus, RecordType
from atrox_recon.domain.errors import ConfigurationError, NetworkError, ProtocolError, QueryTimeoutError
from atrox_recon.domain.modules import ModuleStatus
from atrox_recon.infrastructure.dns_client import SocketDnsResolver
from atrox_recon.infrastructure.dns_wire import (
    TransactionMismatchError,
    decode_message,
    encode_name,
    encode_query,
    read_name,
)
from atrox_recon.infrastructure.resolv_conf import read_system_resolver
from atrox_recon.modules.dns_mapper import inspect_dns, map_dns
from tests.fakes import FakeResolver, make_context, populated_resolver, record

TRANSACTION_ID = 0x1234
FLAG_RESPONSE = 0x8180
FLAG_TRUNCATED = 0x0200
QUESTION_POINTER = b"\xc0\x0c"

Answer = tuple[bytes, int, int, bytes]


def response(
    name: str,
    rtype: RecordType,
    answers: Sequence[Answer] = (),
    *,
    transaction_id: int = TRANSACTION_ID,
    flags: int = FLAG_RESPONSE,
    rcode: int = 0,
) -> bytes:
    header = struct.pack("!HHHHHH", transaction_id, flags | rcode, 1, len(answers), 0, 0)
    question = encode_name(name) + struct.pack("!HH", rtype.code, 1)
    body = b"".join(
        owner + struct.pack("!HHIH", code, 1, ttl, len(rdata)) + rdata for owner, code, ttl, rdata in answers
    )
    return header + question + body


def text_rdata(*parts: bytes) -> bytes:
    return b"".join(bytes([len(part)]) + part for part in parts)


def test_encode_query_has_header_question_and_edns() -> None:
    query = encode_query(TRANSACTION_ID, "example.com", RecordType.MX)

    identifier, flags, questions, _answers, _authority, additional = struct.unpack("!HHHHHH", query[:12])
    assert (identifier, flags, questions, additional) == (TRANSACTION_ID, 0x0100, 1, 1)
    assert query[12:25] == b"\x07example\x03com\x00"
    assert struct.unpack("!HH", query[25:29]) == (15, 1)
    assert query[29:32] == b"\x00\x00\x29"


@pytest.mark.parametrize("name", ["a" * 64 + ".com", "exämple.com", "a..com"])
def test_encode_name_rejects_invalid_labels(name: str) -> None:
    with pytest.raises(ProtocolError):
        encode_name(name)


def test_decode_address_records_with_compression() -> None:
    data = response(
        "example.com",
        RecordType.A,
        [
            (QUESTION_POINTER, 1, 300, bytes([93, 184, 216, 34])),
            (QUESTION_POINTER, 28, 60, bytes(15) + b"\x01"),
        ],
    )

    message = decode_message(data, transaction_id=TRANSACTION_ID, name="example.com", rtype=RecordType.A)

    assert message.rcode == 0
    assert [(record.name, record.rtype, record.ttl, record.value) for record in message.records] == [
        ("example.com", RecordType.A, 300, "93.184.216.34"),
        ("example.com", RecordType.AAAA, 60, "::1"),
    ]


def test_decode_mx_txt_soa_and_cname() -> None:
    mx = struct.pack("!H", 10) + b"\x04mail" + QUESTION_POINTER
    soa = b"\x02ns" + QUESTION_POINTER + b"\x05admin" + QUESTION_POINTER + struct.pack("!IIIII", 1, 2, 3, 4, 5)
    data = response(
        "example.com",
        RecordType.MX,
        [
            (QUESTION_POINTER, 15, 300, mx),
            (QUESTION_POINTER, 16, 300, text_rdata(b"v=spf1 ", b"-all")),
            (QUESTION_POINTER, 6, 300, soa),
            (QUESTION_POINTER, 5, 300, b"\x03www" + QUESTION_POINTER),
            (QUESTION_POINTER, 46, 300, b"\x00\x01"),
        ],
    )

    message = decode_message(data, transaction_id=TRANSACTION_ID, name="example.com", rtype=RecordType.MX)

    assert [record.value for record in message.records] == [
        "10 mail.example.com",
        "v=spf1 -all",
        "ns.example.com admin.example.com 1 2 3 4 5",
        "www.example.com",
    ]


def test_decode_escapes_control_characters_in_txt() -> None:
    data = response("example.com", RecordType.TXT, [(QUESTION_POINTER, 16, 1, text_rdata(b"a\x1b[2Jb"))])

    message = decode_message(data, transaction_id=TRANSACTION_ID, name="example.com", rtype=RecordType.TXT)

    assert message.records[0].value == "a\\x1b[2Jb"


def test_decode_rejects_mismatched_transaction_and_question() -> None:
    data = response("example.com", RecordType.A)

    with pytest.raises(TransactionMismatchError):
        decode_message(data, transaction_id=1, name="example.com", rtype=RecordType.A)
    with pytest.raises(TransactionMismatchError):
        decode_message(data, transaction_id=TRANSACTION_ID, name="other.com", rtype=RecordType.A)
    with pytest.raises(TransactionMismatchError):
        decode_message(data, transaction_id=TRANSACTION_ID, name="example.com", rtype=RecordType.MX)


def test_decode_reports_truncation_and_rcode() -> None:
    truncated = response("example.com", RecordType.TXT, flags=FLAG_RESPONSE | FLAG_TRUNCATED)
    missing = response("example.com", RecordType.A, rcode=3)

    assert decode_message(truncated, transaction_id=TRANSACTION_ID, name="example.com", rtype=RecordType.TXT).truncated
    assert decode_message(missing, transaction_id=TRANSACTION_ID, name="example.com", rtype=RecordType.A).rcode == 3


@pytest.mark.parametrize(
    "data",
    [
        b"\x12\x34",
        response("example.com", RecordType.A, [(QUESTION_POINTER, 1, 300, b"\x01\x02")]),
        response("example.com", RecordType.A, [(QUESTION_POINTER, 1, 300, b"\x01\x02\x03\x04")])[:-2],
        response("example.com", RecordType.A, flags=0),
    ],
)
def test_decode_rejects_malformed_messages(data: bytes) -> None:
    with pytest.raises(ProtocolError):
        decode_message(data, transaction_id=TRANSACTION_ID, name="example.com", rtype=RecordType.A)


def test_read_name_detects_pointer_loop() -> None:
    with pytest.raises(ProtocolError):
        read_name(b"\xc0\x00", 0)


class FakeDatagram:
    def __init__(self, replies: Sequence[bytes | Exception]) -> None:
        self.replies = list(replies)
        self.sent: list[bytes] = []
        self.address: tuple[str, int] | None = None
        self.closed = False

    def settimeout(self, value: float | None, /) -> None:
        return None

    def connect(self, address: tuple[str, int], /) -> None:
        self.address = address

    def send(self, data: bytes, /) -> int:
        self.sent.append(data)
        return len(data)

    def recv(self, size: int, /) -> bytes:
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def close(self) -> None:
        self.closed = True


class FakeStream:
    def __init__(self, payload: bytes) -> None:
        self.buffer = struct.pack("!H", len(payload)) + payload
        self.sent = b""

    def settimeout(self, value: float | None, /) -> None:
        return None

    def sendall(self, data: bytes, /) -> None:
        self.sent += data

    def recv(self, size: int, /) -> bytes:
        chunk, self.buffer = self.buffer[:size], self.buffer[size:]
        return chunk

    def close(self) -> None:
        return None


def resolver_with(
    sockets: list[FakeDatagram],
    stream: FakeStream | None = None,
    *,
    retries: int = 0,
) -> SocketDnsResolver:
    def datagram_factory(family: int, kind: int) -> FakeDatagram:
        return sockets.pop(0)

    def stream_connector(address: tuple[str, int], timeout: float) -> FakeStream:
        if stream is None:
            raise AssertionError("TCP inesperado")
        return stream

    return SocketDnsResolver(
        "192.0.2.53",
        retries=retries,
        datagram_factory=datagram_factory,
        stream_connector=stream_connector,
        transaction_ids=lambda: TRANSACTION_ID,
    )


def test_resolver_returns_records_and_closes_socket() -> None:
    sock = FakeDatagram([response("example.com", RecordType.A, [(QUESTION_POINTER, 1, 30, bytes([192, 0, 2, 1]))])])

    result = resolver_with([sock]).resolve("example.com", RecordType.A, timeout=1)

    assert result.status is DnsStatus.NOERROR
    assert result.records[0].value == "192.0.2.1"
    assert sock.address == ("192.0.2.53", 53)
    assert sock.closed


def test_resolver_ignores_spoofed_transaction_id() -> None:
    spoofed = response("example.com", RecordType.A, [(QUESTION_POINTER, 1, 30, bytes(4))], transaction_id=9)
    valid = response("example.com", RecordType.A, [(QUESTION_POINTER, 1, 30, bytes([192, 0, 2, 7]))])

    result = resolver_with([FakeDatagram([spoofed, valid])]).resolve("example.com", RecordType.A, timeout=1)

    assert result.records[0].value == "192.0.2.7"


def test_resolver_maps_nxdomain() -> None:
    sock = FakeDatagram([response("nada.example.com", RecordType.A, rcode=3)])

    result = resolver_with([sock]).resolve("nada.example.com", RecordType.A, timeout=1)

    assert result == DnsResponse(DnsStatus.NXDOMAIN)


def test_resolver_retries_then_reports_timeout() -> None:
    sockets = [FakeDatagram([TimeoutError()]), FakeDatagram([TimeoutError()])]

    with pytest.raises(QueryTimeoutError):
        resolver_with(sockets, retries=1).resolve("example.com", RecordType.A, timeout=1)
    assert sockets == []


def test_resolver_falls_back_to_tcp_when_truncated() -> None:
    truncated = response("example.com", RecordType.TXT, flags=FLAG_RESPONSE | FLAG_TRUNCATED)
    full = response("example.com", RecordType.TXT, [(QUESTION_POINTER, 16, 30, text_rdata(b"grande"))])
    stream = FakeStream(full)

    result = resolver_with([FakeDatagram([truncated])], stream).resolve("example.com", RecordType.TXT, timeout=1)

    assert result.records[0].value == "grande"
    assert stream.sent[:2] == struct.pack("!H", len(stream.sent) - 2)


def test_resolver_wraps_socket_errors() -> None:
    with pytest.raises(NetworkError):
        resolver_with([FakeDatagram([ConnectionRefusedError(111, "Conexão recusada")])]).resolve(
            "example.com", RecordType.A, timeout=1
        )


def test_resolver_rejects_invalid_address() -> None:
    with pytest.raises(ConfigurationError):
        SocketDnsResolver("dns.example.com")


def test_default_socket_is_blocked_in_tests() -> None:
    with pytest.raises((NetworkError, RuntimeError)):
        SocketDnsResolver("192.0.2.53", retries=0).resolve("example.com", RecordType.A, timeout=0.5)


def test_read_system_resolver(tmp_path: Path) -> None:
    path = tmp_path / "resolv.conf"
    path.write_text("# comentário\nnameserver invalido\nnameserver 127.0.0.53\nnameserver 1.1.1.1\n")

    assert read_system_resolver(path) == "127.0.0.53"
    assert read_system_resolver(tmp_path / "ausente") is None


def test_map_dns_collects_records_without_findings_for_healthy_domain() -> None:
    with make_context(populated_resolver()) as context:
        outcome = map_dns(context, "example.com")

    assert outcome.status is ModuleStatus.OK
    assert outcome.data is not None
    assert outcome.data.values("example.com", RecordType.NS) == ("a.iana-servers.net", "b.iana-servers.net")
    assert outcome.data.addresses("mail.example.com", RecordType.A) == ("192.0.2.25",)
    assert outcome.findings == ()


def test_map_dns_reports_partial_status_on_timeouts() -> None:
    resolver = populated_resolver()
    resolver.set("example.com", RecordType.TXT, QueryTimeoutError("lento"))
    resolver.set("example.com", RecordType.SOA, NetworkError("rede"))

    with make_context(resolver) as context:
        outcome = map_dns(context, "example.com")

    assert outcome.status is ModuleStatus.PARTIAL
    assert any("TXT example.com" in error for error in outcome.errors)
    assert not any(finding.code == "dns.spf_missing" for finding in outcome.findings)


def test_map_dns_limits_auxiliary_hosts() -> None:
    resolver = populated_resolver()
    resolver.add("example.com", RecordType.NS, *(f"ns{index}.example.net" for index in range(20)))

    with make_context(resolver, config=ReconConfig(max_auxiliary_hosts=3)) as context:
        outcome = map_dns(context, "example.com")

    assert outcome.data is not None
    assert len(outcome.data.auxiliary_answers) == 6


def codes(resolver: FakeResolver, domain: str = "example.com") -> set[str]:
    with make_context(resolver) as context:
        outcome = map_dns(context, domain)
    assert outcome.data is not None
    return {finding.code for finding in inspect_dns(domain, outcome.data)}


def test_mail_policy_findings() -> None:
    resolver = populated_resolver()
    resolver.add("example.com", RecordType.TXT, "v=spf1 +all", "v=spf1 -all")
    resolver.add("_dmarc.example.com", RecordType.TXT, "v=DMARC1; p=none")

    assert {"dns.spf_multiple", "dns.spf_pass_all", "dns.dmarc_none"} <= codes(resolver)


def test_missing_mail_policies() -> None:
    resolver = populated_resolver()
    resolver.add("example.com", RecordType.TXT, "google-site-verification=abc")
    resolver.set("_dmarc.example.com", RecordType.TXT, DnsResponse(DnsStatus.NXDOMAIN))

    assert {"dns.spf_missing", "dns.dmarc_missing"} <= codes(resolver)


def test_structural_dns_findings() -> None:
    resolver = populated_resolver()
    resolver.add("example.com", RecordType.CNAME, "outro.example.net")
    resolver.add("example.com", RecordType.NS, "a.iana-servers.net", ttl=0)
    resolver.set("a.iana-servers.net", RecordType.A, DnsResponse(DnsStatus.NOERROR))
    resolver.set(
        "mail.example.com",
        RecordType.AAAA,
        DnsResponse(DnsStatus.NOERROR, (record("mail.example.com", RecordType.CNAME, "mx.provedor.test"),)),
    )

    found = codes(resolver)

    assert {
        "dns.cname_conflict",
        "dns.zero_ttl",
        "dns.single_ns",
        "dns.host_without_address",
        "dns.host_cname",
    } <= found


def test_nxdomain_domain_short_circuits() -> None:
    resolver = FakeResolver()
    for rtype in (RecordType.A, RecordType.AAAA, RecordType.CNAME, RecordType.MX, RecordType.NS, RecordType.TXT):
        resolver.set("nada.example", rtype, DnsResponse(DnsStatus.NXDOMAIN))
    resolver.set("nada.example", RecordType.SOA, DnsResponse(DnsStatus.NXDOMAIN))

    assert codes(resolver, "nada.example") == {"dns.nxdomain"}
