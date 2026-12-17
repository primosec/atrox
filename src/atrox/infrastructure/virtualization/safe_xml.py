from __future__ import annotations

import re
from xml.etree import ElementTree

from atrox.domain.errors import HypervisorOperationError

MAX_XML_CHARACTERS = 4 * 1_024 * 1_024
_FORBIDDEN_DECLARATIONS = re.compile(r"<!\s*(DOCTYPE|ENTITY)", re.IGNORECASE)


def parse_untrusted_xml(document: str) -> ElementTree.Element:
    if len(document) > MAX_XML_CHARACTERS:
        raise HypervisorOperationError("XML retornado pelo libvirt excede o tamanho permitido")
    if _FORBIDDEN_DECLARATIONS.search(document):
        raise HypervisorOperationError("XML retornado pelo libvirt contém declarações não permitidas")
    try:
        return ElementTree.fromstring(document)
    except ElementTree.ParseError as error:
        raise HypervisorOperationError("XML inválido retornado pelo libvirt") from error
