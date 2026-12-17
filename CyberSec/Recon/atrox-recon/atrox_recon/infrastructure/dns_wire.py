from __future__ import annotations

import ipaddress
import struct
from dataclasses import dataclass

from atrox_recon.domain.dns import DnsRecord, RecordType
from atrox_recon.domain.errors import ProtocolError
from atrox_recon.domain.text import printable

HEADER = struct.Struct("!HHHHHH")
QUESTION_TAIL = struct.Struct("!HH")
RECORD_HEAD = struct.Struct("!HHIH")
PREFERENCE = struct.Struct("!H")
SOA_TIMERS = struct.Struct("!IIIII")
CLASS_IN = 1
OPT_TYPE = 41
EDNS_PAYLOAD_SIZE = 1_232
FLAG_RESPONSE = 0x8000
FLAG_TRUNCATED = 0x0200
FLAG_RECURSION_DESIRED = 0x0100
RCODE_MASK = 0x000F
POINTER_MASK = 0xC0
POINTER_OFFSET_MASK = 0x3F
MAX_LABEL_LENGTH = 63
MAX_NAME_LENGTH = 255
MAX_POINTER_JUMPS = 32
MAX_TEXT_LENGTH = 4_096
IPV4_LENGTH = 4
IPV6_LENGTH = 16
PRINTABLE_LOW = 0x21
PRINTABLE_HIGH = 0x7E
DOT = 0x2E
BACKSLASH = 0x5C
ROOT_NAME = "."
TRUNCATED_MESSAGE = "Resposta DNS truncada ou malformada"


class TransactionMismatchError(ProtocolError):
    pass


@dataclass(frozen=True, slots=True)
class DecodedMessage:
    transaction_id: int
    rcode: int
    truncated: bool
    records: tuple[DnsRecord, ...]


def encode_query(transaction_id: int, name: str, rtype: RecordType) -> bytes:
    header = HEADER.pack(transaction_id, FLAG_RECURSION_DESIRED, 1, 0, 0, 1)
    question = encode_name(name) + QUESTION_TAIL.pack(rtype.code, CLASS_IN)
    edns = b"\x00" + RECORD_HEAD.pack(OPT_TYPE, EDNS_PAYLOAD_SIZE, 0, 0)
    return header + question + edns


def encode_name(name: str) -> bytes:
    encoded = bytearray()
    for label in name.rstrip(".").split("."):
        try:
            raw = label.encode("ascii")
        except UnicodeEncodeError:
            raise ProtocolError("Nome DNS precisa estar em ASCII (IDNA)") from None
        if not 1 <= len(raw) <= MAX_LABEL_LENGTH:
            raise ProtocolError("Rótulo DNS vazio ou com mais de 63 caracteres")
        encoded.append(len(raw))
        encoded.extend(raw)
    encoded.append(0)
    if len(encoded) > MAX_NAME_LENGTH:
        raise ProtocolError("Nome DNS com mais de 255 bytes")
    return bytes(encoded)


def decode_message(data: bytes, *, transaction_id: int, name: str, rtype: RecordType) -> DecodedMessage:
    reader = _Reader(data)
    identifier, flags, questions, answers, _authority, _additional = reader.unpack(HEADER)
    if identifier != transaction_id:
        raise TransactionMismatchError("Identificador de transação DNS divergente")
    if not flags & FLAG_RESPONSE:
        raise ProtocolError("O pacote DNS recebido não é uma resposta")
    if questions != 1:
        raise TransactionMismatchError("Resposta DNS com número inesperado de perguntas")
    question_name = reader.name()
    question_type, question_class = reader.unpack(QUESTION_TAIL)
    expected_name = name.rstrip(".").lower()
    if question_name != expected_name or question_type != rtype.code or question_class != CLASS_IN:
        raise TransactionMismatchError("A pergunta da resposta DNS não confere com a consulta")
    truncated = bool(flags & FLAG_TRUNCATED)
    records: list[DnsRecord] = []
    if not truncated:
        for _ in range(answers):
            record = reader.record()
            if record is not None:
                records.append(record)
    return DecodedMessage(identifier, flags & RCODE_MASK, truncated, tuple(records))


def read_name(data: bytes, offset: int) -> tuple[str, int]:
    labels: list[str] = []
    position = offset
    resume: int | None = None
    jumps = 0
    total = 0
    while True:
        if position >= len(data):
            raise ProtocolError(TRUNCATED_MESSAGE)
        length = data[position]
        if length & POINTER_MASK == POINTER_MASK:
            if position + 1 >= len(data):
                raise ProtocolError(TRUNCATED_MESSAGE)
            if resume is None:
                resume = position + 2
            jumps += 1
            if jumps > MAX_POINTER_JUMPS:
                raise ProtocolError("Compressão de nome DNS em laço")
            position = ((length & POINTER_OFFSET_MASK) << 8) | data[position + 1]
            continue
        if length & POINTER_MASK:
            raise ProtocolError("Tipo de rótulo DNS desconhecido")
        position += 1
        if length == 0:
            break
        end = position + length
        if end > len(data):
            raise ProtocolError(TRUNCATED_MESSAGE)
        total += length + 1
        if total > MAX_NAME_LENGTH:
            raise ProtocolError("Nome DNS com mais de 255 bytes")
        labels.append(_label_text(data[position:end]))
        position = end
    return ".".join(labels).lower(), resume if resume is not None else position


def _label_text(raw: bytes) -> str:
    return "".join(
        chr(byte) if PRINTABLE_LOW <= byte <= PRINTABLE_HIGH and byte not in {DOT, BACKSLASH} else f"\\{byte:03d}"
        for byte in raw
    )


class _Reader:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self._offset = 0

    def unpack(self, layout: struct.Struct) -> tuple[int, ...]:
        end = self._offset + layout.size
        if end > len(self._data):
            raise ProtocolError(TRUNCATED_MESSAGE)
        values: tuple[int, ...] = layout.unpack_from(self._data, self._offset)
        self._offset = end
        return values

    def name(self) -> str:
        text, self._offset = read_name(self._data, self._offset)
        return text

    def record(self) -> DnsRecord | None:
        owner = self.name()
        code, record_class, ttl, length = self.unpack(RECORD_HEAD)
        start = self._offset
        end = start + length
        if end > len(self._data):
            raise ProtocolError(TRUNCATED_MESSAGE)
        self._offset = end
        rtype = RecordType.from_code(code)
        if rtype is None or record_class != CLASS_IN:
            return None
        return DnsRecord(owner or ROOT_NAME, rtype, ttl, _rdata(self._data, start, end, rtype))


def _rdata(data: bytes, start: int, end: int, rtype: RecordType) -> str:
    match rtype:
        case RecordType.A:
            return str(ipaddress.IPv4Address(_exact(data, start, end, IPV4_LENGTH)))
        case RecordType.AAAA:
            return str(ipaddress.IPv6Address(_exact(data, start, end, IPV6_LENGTH)))
        case RecordType.NS | RecordType.CNAME:
            return _name_or_root(data, start)
        case RecordType.MX:
            if end - start < PREFERENCE.size:
                raise ProtocolError(TRUNCATED_MESSAGE)
            (preference,) = PREFERENCE.unpack_from(data, start)
            return f"{preference} {_name_or_root(data, start + PREFERENCE.size)}"
        case RecordType.TXT:
            return _text_strings(data[start:end])
        case RecordType.SOA:
            return _soa(data, start, end)


def _exact(data: bytes, start: int, end: int, size: int) -> bytes:
    if end - start != size:
        raise ProtocolError("Endereço com tamanho inválido na resposta DNS")
    return data[start:end]


def _name_or_root(data: bytes, offset: int) -> str:
    name, _ = read_name(data, offset)
    return name or ROOT_NAME


def _text_strings(raw: bytes) -> str:
    parts: list[bytes] = []
    position = 0
    while position < len(raw):
        length = raw[position]
        position += 1
        if position + length > len(raw):
            raise ProtocolError(TRUNCATED_MESSAGE)
        parts.append(raw[position : position + length])
        position += length
    return printable(b"".join(parts).decode("utf-8", "replace"), MAX_TEXT_LENGTH)


def _soa(data: bytes, start: int, end: int) -> str:
    primary, offset = read_name(data, start)
    mailbox, offset = read_name(data, offset)
    if offset + SOA_TIMERS.size > end:
        raise ProtocolError(TRUNCATED_MESSAGE)
    timers = SOA_TIMERS.unpack_from(data, offset)
    return " ".join((primary or ROOT_NAME, mailbox or ROOT_NAME, *(str(value) for value in timers)))
