from __future__ import annotations

import re
from typing import NoReturn
from xml.etree.ElementTree import Element, TreeBuilder
from xml.parsers import expat

from metadata_extractor.domain.errors import MalformedContentError, UnsafeContentError

MAX_XML_BYTES = 8 * 1_024 * 1_024
MAX_ELEMENTS = 200_000
MAX_DEPTH = 256
_DECLARATIONS = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)", re.IGNORECASE)
_NAMESPACE_SEPARATOR = "}"


def ensure_safe(data: bytes, limit: int = MAX_XML_BYTES) -> None:
    if len(data) > limit:
        raise UnsafeContentError(f"XML acima do limite de {limit // 1_024} KiB")
    if b"\x00" in data:
        raise UnsafeContentError("XML em UTF-16 ou UTF-32 não é aceito")
    if _DECLARATIONS.search(data):
        raise UnsafeContentError("XML com DOCTYPE ou ENTITY recusado antes da leitura")


def parse_xml(data: bytes, limit: int = MAX_XML_BYTES) -> Element:
    ensure_safe(data, limit)
    builder = _BoundedBuilder()
    parser = expat.ParserCreate(namespace_separator=_NAMESPACE_SEPARATOR)
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.StartDoctypeDeclHandler = _refuse_declaration
    parser.EntityDeclHandler = _refuse_declaration
    parser.ExternalEntityRefHandler = _refuse_declaration
    parser.StartElementHandler = builder.start
    parser.EndElementHandler = builder.end
    parser.CharacterDataHandler = builder.data
    try:
        parser.Parse(data, True)
    except expat.ExpatError as error:
        raise MalformedContentError(f"XML inválido: {expat.ErrorString(error.code)}") from None
    return builder.close()


def local_name(tag: str) -> tuple[str, str]:
    if tag.startswith("{"):
        namespace, _, name = tag[1:].partition("}")
        return namespace, name
    return "", tag


class _BoundedBuilder:
    def __init__(self) -> None:
        self._builder = TreeBuilder()
        self._elements = 0
        self._depth = 0

    def start(self, name: str, attributes: dict[str, str]) -> None:
        self._elements += 1
        self._depth += 1
        if self._elements > MAX_ELEMENTS:
            raise UnsafeContentError(f"XML com mais de {MAX_ELEMENTS} elementos")
        if self._depth > MAX_DEPTH:
            raise UnsafeContentError(f"XML com mais de {MAX_DEPTH} níveis")
        self._builder.start(_qualified(name), {_qualified(key): value for key, value in attributes.items()})

    def end(self, name: str) -> None:
        self._depth -= 1
        self._builder.end(_qualified(name))

    def data(self, text: str) -> None:
        self._builder.data(text)

    def close(self) -> Element:
        return self._builder.close()


def _qualified(name: str) -> str:
    if _NAMESPACE_SEPARATOR not in name:
        return name
    namespace, _, local = name.rpartition(_NAMESPACE_SEPARATOR)
    return f"{{{namespace}}}{local}"


def _refuse_declaration(*_arguments: object) -> NoReturn:
    raise UnsafeContentError("XML com declaração de documento ou entidade recusado")
