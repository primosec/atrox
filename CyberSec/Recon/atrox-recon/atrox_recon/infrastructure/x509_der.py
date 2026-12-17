from __future__ import annotations

import hashlib
import ipaddress
from dataclasses import dataclass
from datetime import UTC, datetime

from atrox_recon.domain.errors import ProtocolError
from atrox_recon.domain.intel import CertificateInfo
from atrox_recon.domain.text import printable

TAG_SEQUENCE = 0x30
TAG_INTEGER = 0x02
TAG_OID = 0x06
TAG_UTC_TIME = 0x17
TAG_GENERALIZED_TIME = 0x18
TAG_VERSION = 0xA0
TAG_EXTENSIONS = 0xA3
TAG_SAN_DNS = 0x82
TAG_SAN_IP = 0x87
HIGH_TAG_MASK = 0x1F
LONG_LENGTH_FLAG = 0x80
LENGTH_COUNT_MASK = 0x7F
MAX_LENGTH_OCTETS = 4
MAX_CHILDREN = 512
MAX_NAMES = 500
MAX_VALUE_LENGTH = 256
OID_BASE = 128
OID_CONTINUATION = 0x80
OID_ROOT_LIMIT = 80
OID_ARC_SIZE = 40
UTC_CENTURY_PIVOT = 50
SAN_OID = "2.5.29.17"
INVALID_CERTIFICATE = "Certificado em formato não reconhecido"
STRING_ENCODINGS: dict[int, str] = {
    0x0C: "utf-8",
    0x13: "ascii",
    0x16: "ascii",
    0x14: "latin-1",
    0x1E: "utf-16-be",
    0x1C: "utf-32-be",
}
ATTRIBUTE_NAMES: dict[str, str] = {
    "2.5.4.3": "CN",
    "2.5.4.5": "serialNumber",
    "2.5.4.6": "C",
    "2.5.4.7": "L",
    "2.5.4.8": "ST",
    "2.5.4.10": "O",
    "2.5.4.11": "OU",
    "1.2.840.113549.1.9.1": "emailAddress",
}
SIGNATURE_ALGORITHMS: dict[str, str] = {
    "1.2.840.113549.1.1.4": "md5WithRSAEncryption",
    "1.2.840.113549.1.1.5": "sha1WithRSAEncryption",
    "1.2.840.113549.1.1.10": "rsassaPss",
    "1.2.840.113549.1.1.11": "sha256WithRSAEncryption",
    "1.2.840.113549.1.1.12": "sha384WithRSAEncryption",
    "1.2.840.113549.1.1.13": "sha512WithRSAEncryption",
    "1.2.840.10045.4.1": "ecdsa-with-SHA1",
    "1.2.840.10045.4.3.2": "ecdsa-with-SHA256",
    "1.2.840.10045.4.3.3": "ecdsa-with-SHA384",
    "1.2.840.10045.4.3.4": "ecdsa-with-SHA512",
    "1.3.101.112": "Ed25519",
    "1.3.101.113": "Ed448",
}


@dataclass(frozen=True, slots=True)
class _Element:
    tag: int
    content: bytes


def parse_certificate(der: bytes) -> CertificateInfo:
    try:
        return _parse(der)
    except (IndexError, ValueError) as error:
        raise ProtocolError(INVALID_CERTIFICATE) from error


def _parse(der: bytes) -> CertificateInfo:
    certificate, end = _read(der, 0)
    if certificate.tag != TAG_SEQUENCE or end != len(der):
        raise ProtocolError(INVALID_CERTIFICATE)
    parts = _children(certificate.content)
    if len(parts) < 3:
        raise ProtocolError(INVALID_CERTIFICATE)
    tbs = _children(_expect(parts[0], TAG_SEQUENCE).content)
    index = 1 if tbs and tbs[0].tag == TAG_VERSION else 0
    serial = _expect(tbs[index], TAG_INTEGER)
    issuer = _expect(tbs[index + 2], TAG_SEQUENCE)
    validity = _children(_expect(tbs[index + 3], TAG_SEQUENCE).content)
    subject = _expect(tbs[index + 4], TAG_SEQUENCE)
    extensions = next((element for element in tbs[index + 6 :] if element.tag == TAG_EXTENSIONS), None)
    algorithm = _children(_expect(parts[1], TAG_SEQUENCE).content)
    subject_attributes = _name_attributes(subject)
    return CertificateInfo(
        subject=_format_name(subject_attributes),
        issuer=_format_name(_name_attributes(issuer)),
        common_name=next((value for key, value in subject_attributes if key == "CN"), ""),
        subject_alternative_names=_alternative_names(extensions),
        not_before=_time(validity[0]),
        not_after=_time(validity[1]),
        serial_number=_hex(serial.content.lstrip(b"\x00") or b"\x00"),
        signature_algorithm=_algorithm_name(algorithm),
        sha256_fingerprint=_hex(hashlib.sha256(der).digest()),
        self_signed=issuer.content == subject.content,
    )


def _read(data: bytes, offset: int) -> tuple[_Element, int]:
    if offset + 2 > len(data):
        raise ProtocolError(INVALID_CERTIFICATE)
    tag = data[offset]
    if tag & HIGH_TAG_MASK == HIGH_TAG_MASK:
        raise ProtocolError(INVALID_CERTIFICATE)
    first = data[offset + 1]
    position = offset + 2
    if first < LONG_LENGTH_FLAG:
        length = first
    else:
        count = first & LENGTH_COUNT_MASK
        if not 1 <= count <= MAX_LENGTH_OCTETS or position + count > len(data):
            raise ProtocolError(INVALID_CERTIFICATE)
        length = int.from_bytes(data[position : position + count], "big")
        position += count
    end = position + length
    if end > len(data):
        raise ProtocolError(INVALID_CERTIFICATE)
    return _Element(tag, data[position:end]), end


def _children(content: bytes) -> list[_Element]:
    items: list[_Element] = []
    offset = 0
    while offset < len(content):
        element, offset = _read(content, offset)
        items.append(element)
        if len(items) > MAX_CHILDREN:
            raise ProtocolError(INVALID_CERTIFICATE)
    return items


def _expect(element: _Element, tag: int) -> _Element:
    if element.tag != tag:
        raise ProtocolError(INVALID_CERTIFICATE)
    return element


def _oid(element: _Element) -> str:
    content = _expect(element, TAG_OID).content
    if not content:
        raise ProtocolError(INVALID_CERTIFICATE)
    first = content[0]
    arcs = [first // OID_ARC_SIZE, first % OID_ARC_SIZE] if first < OID_ROOT_LIMIT else [2, first - OID_ROOT_LIMIT]
    value = 0
    for byte in content[1:]:
        value = value * OID_BASE + (byte & ~OID_CONTINUATION & 0xFF)
        if not byte & OID_CONTINUATION:
            arcs.append(value)
            value = 0
    return ".".join(str(arc) for arc in arcs)


def _name_attributes(name: _Element) -> list[tuple[str, str]]:
    attributes: list[tuple[str, str]] = []
    for relative in _children(name.content):
        for pair in _children(relative.content):
            fields = _children(pair.content)
            if len(fields) < 2:
                continue
            oid = _oid(fields[0])
            attributes.append((ATTRIBUTE_NAMES.get(oid, oid), _string(fields[1])))
    return attributes


def _string(element: _Element) -> str:
    encoding = STRING_ENCODINGS.get(element.tag)
    if encoding is None:
        return _hex(element.content)
    return printable(element.content.decode(encoding, "replace"), MAX_VALUE_LENGTH)


def _format_name(attributes: list[tuple[str, str]]) -> str:
    return ", ".join(f"{key}={value}" for key, value in attributes)


def _time(element: _Element) -> datetime:
    text = element.content.decode("ascii")
    if not text.endswith("Z"):
        raise ProtocolError(INVALID_CERTIFICATE)
    if element.tag == TAG_UTC_TIME:
        year = int(text[:2])
        century = 2000 if year < UTC_CENTURY_PIVOT else 1900
        text = f"{century + year}{text[2:]}"
    elif element.tag != TAG_GENERALIZED_TIME:
        raise ProtocolError(INVALID_CERTIFICATE)
    return datetime.strptime(text, "%Y%m%d%H%M%SZ").replace(tzinfo=UTC)


def _alternative_names(extensions: _Element | None) -> tuple[str, ...]:
    if extensions is None:
        return ()
    sequence, _ = _read(extensions.content, 0)
    for extension in _children(_expect(sequence, TAG_SEQUENCE).content):
        fields = _children(extension.content)
        if len(fields) >= 2 and _oid(fields[0]) == SAN_OID:
            names, _ = _read(fields[-1].content, 0)
            return _general_names(_expect(names, TAG_SEQUENCE))
    return ()


def _general_names(sequence: _Element) -> tuple[str, ...]:
    names: list[str] = []
    for item in _children(sequence.content)[:MAX_NAMES]:
        if item.tag == TAG_SAN_DNS:
            names.append("DNS:" + printable(item.content.decode("ascii", "replace"), MAX_VALUE_LENGTH))
        elif item.tag == TAG_SAN_IP:
            names.append("IP:" + str(ipaddress.ip_address(item.content)))
    return tuple(names)


def _algorithm_name(algorithm: list[_Element]) -> str:
    if not algorithm:
        return ""
    oid = _oid(algorithm[0])
    return SIGNATURE_ALGORITHMS.get(oid, oid)


def _hex(raw: bytes) -> str:
    return ":".join(f"{byte:02X}" for byte in raw)
