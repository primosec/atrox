from __future__ import annotations

import re
from dataclasses import dataclass

from metadata_extractor.domain.errors import MalformedContentError

MAX_DEPTH = 32
MAX_ITEMS = 4_096
MAX_STRING_BYTES = 64 * 1_024
MAX_STRING_SCAN = 1_024 * 1_024
WHITESPACE = frozenset(b" \t\r\n\f\x00")
DELIMITERS = frozenset(b"()<>[]{}/%")
_ESCAPES = {ord("n"): b"\n", ord("r"): b"\r", ord("t"): b"\t", ord("b"): b"\b", ord("f"): b"\f"}
_NUMBER = re.compile(rb"[+-]?(?:\d+\.?\d*|\.\d+)")
_REFERENCE = re.compile(rb"(\d+)\s+(\d+)\s+R(?![^\s/<>\[\]()%])")
_KEYWORD = re.compile(rb"[A-Za-z]+")
_HEX_DIGITS = re.compile(rb"[^0-9A-Fa-f]")
_KEYWORDS: dict[bytes, bool | None] = {b"true": True, b"false": False, b"null": None}
_NAME_ESCAPE = re.compile(rb"#([0-9A-Fa-f]{2})")


@dataclass(frozen=True, slots=True)
class PdfName:
    value: str


@dataclass(frozen=True, slots=True)
class PdfReference:
    number: int
    generation: int


PdfValue = dict[str, "PdfValue"] | list["PdfValue"] | bytes | PdfName | PdfReference | int | float | bool | None


class PdfLexer:
    def __init__(self, data: bytes, position: int = 0) -> None:
        self.data = data
        self.position = position

    def value(self, depth: int = 0) -> PdfValue:
        if depth > MAX_DEPTH:
            raise MalformedContentError("objeto PDF aninhado demais")
        self.skip_space()
        current = self._peek()
        if self.data.startswith(b"<<", self.position):
            return self._dictionary(depth)
        if current == ord("<"):
            return self._hex_string()
        if current == ord("("):
            return self._literal_string()
        if current == ord("["):
            return self._array(depth)
        if current == ord("/"):
            return self._name()
        if current in b"+-.0123456789":
            return self._number_or_reference()
        return self._keyword()

    def skip_space(self) -> None:
        data = self.data
        while self.position < len(data):
            byte = data[self.position]
            if byte in WHITESPACE:
                self.position += 1
            elif byte == ord("%"):
                end = data.find(b"\n", self.position)
                self.position = len(data) if end < 0 else end + 1
            else:
                return

    def _peek(self) -> int:
        if self.position >= len(self.data):
            raise MalformedContentError("fim inesperado do objeto PDF")
        return self.data[self.position]

    def _dictionary(self, depth: int) -> dict[str, PdfValue]:
        self.position += 2
        entries: dict[str, PdfValue] = {}
        while True:
            self.skip_space()
            if self.data.startswith(b">>", self.position):
                self.position += 2
                return entries
            key = self.value(depth + 1)
            if not isinstance(key, PdfName):
                raise MalformedContentError("chave de dicionário PDF inválida")
            entries[key.value] = self.value(depth + 1)
            if len(entries) > MAX_ITEMS:
                raise MalformedContentError("dicionário PDF grande demais")

    def _array(self, depth: int) -> list[PdfValue]:
        self.position += 1
        items: list[PdfValue] = []
        while True:
            self.skip_space()
            if self._peek() == ord("]"):
                self.position += 1
                return items
            items.append(self.value(depth + 1))
            if len(items) > MAX_ITEMS:
                raise MalformedContentError("lista PDF grande demais")

    def _name(self) -> PdfName:
        start = self.position + 1
        end = start
        while end < len(self.data) and self.data[end] not in WHITESPACE and self.data[end] not in DELIMITERS:
            end += 1
        self.position = end
        return PdfName(_decode_name(self.data[start:end]))

    def _number_or_reference(self) -> PdfValue:
        reference = _REFERENCE.match(self.data, self.position)
        if reference is not None:
            self.position = reference.end()
            return PdfReference(int(reference.group(1)), int(reference.group(2)))
        number = _NUMBER.match(self.data, self.position)
        if number is None:
            raise MalformedContentError("número PDF inválido")
        self.position = number.end()
        text = number.group(0)
        return float(text) if b"." in text else int(text)

    def _keyword(self) -> PdfValue:
        match = _KEYWORD.match(self.data, self.position)
        if match is None or match.group(0) not in _KEYWORDS:
            raise MalformedContentError("símbolo PDF inesperado")
        self.position = match.end()
        return _KEYWORDS[match.group(0)]

    def _hex_string(self) -> bytes:
        end = self.data.find(b">", self.position)
        if end < 0 or end - self.position > MAX_STRING_SCAN:
            raise MalformedContentError("texto hexadecimal PDF sem fim")
        digits = _HEX_DIGITS.sub(b"", self.data[self.position + 1 : end])
        self.position = end + 1
        if len(digits) % 2:
            digits += b"0"
        return bytes.fromhex(digits.decode("ascii"))[:MAX_STRING_BYTES]

    def _literal_string(self) -> bytes:
        output = bytearray()
        data = self.data
        position = self.position + 1
        nesting = 1
        limit = min(len(data), position + MAX_STRING_SCAN)
        while position < limit:
            byte = data[position]
            if byte == ord("\\"):
                position = self._escape(position + 1, output)
                continue
            if byte == ord("("):
                nesting += 1
            elif byte == ord(")"):
                nesting -= 1
                if nesting == 0:
                    self.position = position + 1
                    return bytes(output[:MAX_STRING_BYTES])
            output.append(byte)
            position += 1
        raise MalformedContentError("texto PDF sem fim")

    def _escape(self, position: int, output: bytearray) -> int:
        if position >= len(self.data):
            return position
        byte = self.data[position]
        if byte in _ESCAPES:
            output += _ESCAPES[byte]
            return position + 1
        if byte in b"01234567":
            octal = re.match(rb"[0-7]{1,3}", self.data[position : position + 3])
            digits = octal.group(0) if octal else b"0"
            output.append(int(digits, 8) & 0xFF)
            return position + len(digits)
        if byte == ord("\r"):
            return position + (2 if self.data[position + 1 : position + 2] == b"\n" else 1)
        if byte == ord("\n"):
            return position + 1
        output.append(byte)
        return position + 1


def _decode_name(raw: bytes) -> str:
    return _NAME_ESCAPE.sub(lambda match: bytes.fromhex(match.group(1).decode("ascii")), raw).decode("latin-1")
