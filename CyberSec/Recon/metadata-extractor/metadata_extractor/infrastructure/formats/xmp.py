from __future__ import annotations

import re
from xml.etree.ElementTree import Element

from metadata_extractor.domain.fields import FieldKind
from metadata_extractor.infrastructure.formats.collector import FieldCollector
from metadata_extractor.infrastructure.formats.safe_xml import local_name, parse_xml

MAX_XMP_BYTES = 4 * 1_024 * 1_024
MAX_LIST_ITEMS = 20
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
DC = "http://purl.org/dc/elements/1.1/"
XMP = "http://ns.adobe.com/xap/1.0/"
XMP_MM = "http://ns.adobe.com/xap/1.0/mm/"
XMP_RIGHTS = "http://ns.adobe.com/xap/1.0/rights/"
ST_REF = "http://ns.adobe.com/xap/1.0/sType/ResourceRef#"
ST_EVT = "http://ns.adobe.com/xap/1.0/sType/ResourceEvent#"
PDF = "http://ns.adobe.com/pdf/1.3/"
PHOTOSHOP = "http://ns.adobe.com/photoshop/1.0/"
IPTC_CORE = "http://iptc.org/std/Iptc4xmpCore/1.0/xmlns/"
EXIF = "http://ns.adobe.com/exif/1.0/"
EXIF_EX = "http://cipa.jp/exif/1.0/"
AUX = "http://ns.adobe.com/exif/1.0/aux/"
TIFF = "http://ns.adobe.com/tiff/1.0/"

XMP_FIELDS: dict[tuple[str, str], tuple[FieldKind, str]] = {
    (DC, "creator"): (FieldKind.PERSON, "Autor"),
    (DC, "contributor"): (FieldKind.PERSON, "Colaborador"),
    (DC, "publisher"): (FieldKind.ORGANIZATION, "Editora"),
    (DC, "rights"): (FieldKind.DESCRIPTION, "Direitos"),
    (DC, "title"): (FieldKind.DESCRIPTION, "Título"),
    (DC, "description"): (FieldKind.DESCRIPTION, "Descrição"),
    (DC, "subject"): (FieldKind.DESCRIPTION, "Palavras-chave"),
    (XMP, "CreatorTool"): (FieldKind.SOFTWARE, "Programa de criação"),
    (XMP, "CreateDate"): (FieldKind.DATE, "Criado em"),
    (XMP, "ModifyDate"): (FieldKind.DATE, "Modificado em"),
    (XMP, "MetadataDate"): (FieldKind.DATE, "Metadados alterados em"),
    (PDF, "Producer"): (FieldKind.SOFTWARE, "Produtor do PDF"),
    (PDF, "Keywords"): (FieldKind.DESCRIPTION, "Palavras-chave"),
    (XMP_MM, "DocumentID"): (FieldKind.IDENTIFIER, "Identificador do documento"),
    (XMP_MM, "OriginalDocumentID"): (FieldKind.IDENTIFIER, "Identificador do documento original"),
    (ST_REF, "filePath"): (FieldKind.PATH, "Arquivo de origem"),
    (ST_EVT, "softwareAgent"): (FieldKind.SOFTWARE, "Programa no histórico de edição"),
    (XMP_RIGHTS, "Owner"): (FieldKind.PERSON, "Titular dos direitos"),
    (PHOTOSHOP, "AuthorsPosition"): (FieldKind.PERSON, "Cargo do autor"),
    (PHOTOSHOP, "CaptionWriter"): (FieldKind.PERSON, "Autor da legenda"),
    (PHOTOSHOP, "Credit"): (FieldKind.PERSON, "Crédito"),
    (PHOTOSHOP, "City"): (FieldKind.PLACE, "Cidade"),
    (PHOTOSHOP, "State"): (FieldKind.PLACE, "Estado"),
    (PHOTOSHOP, "Country"): (FieldKind.PLACE, "País"),
    (PHOTOSHOP, "DateCreated"): (FieldKind.DATE, "Criado em (Photoshop)"),
    (IPTC_CORE, "Location"): (FieldKind.PLACE, "Local"),
    (IPTC_CORE, "CountryCode"): (FieldKind.PLACE, "Código do país"),
    (IPTC_CORE, "CiEmailWork"): (FieldKind.PERSON, "E-mail do autor"),
    (IPTC_CORE, "CiTelWork"): (FieldKind.PERSON, "Telefone do autor"),
    (IPTC_CORE, "CiAdrCity"): (FieldKind.PLACE, "Cidade do autor"),
    (IPTC_CORE, "CiAdrExtadr"): (FieldKind.PLACE, "Endereço do autor"),
    (EXIF, "DateTimeOriginal"): (FieldKind.DATE, "Capturado em"),
    (EXIF, "UserComment"): (FieldKind.COMMENT, "Comentário do usuário"),
    (EXIF_EX, "BodySerialNumber"): (FieldKind.SERIAL, "Número de série do corpo"),
    (EXIF_EX, "LensSerialNumber"): (FieldKind.SERIAL, "Número de série da lente"),
    (EXIF_EX, "CameraOwnerName"): (FieldKind.PERSON, "Dono da câmera"),
    (EXIF_EX, "LensModel"): (FieldKind.DEVICE, "Modelo da lente"),
    (AUX, "SerialNumber"): (FieldKind.SERIAL, "Número de série do corpo"),
    (AUX, "LensSerialNumber"): (FieldKind.SERIAL, "Número de série da lente"),
    (AUX, "OwnerName"): (FieldKind.PERSON, "Dono da câmera"),
    (AUX, "Lens"): (FieldKind.DEVICE, "Lente"),
    (TIFF, "Make"): (FieldKind.DEVICE, "Marca"),
    (TIFF, "Model"): (FieldKind.DEVICE, "Modelo"),
    (TIFF, "Artist"): (FieldKind.PERSON, "Autor (Artist)"),
    (TIFF, "Software"): (FieldKind.SOFTWARE, "Software"),
}
_PACKET_START = re.compile(rb"<x:x[am]pmeta\b|<rdf:RDF\b")
_PACKET_END = re.compile(rb"</x:x[am]pmeta\s*>|</rdf:RDF\s*>")
_XMP_COORDINATE = re.compile(r"^\s*(\d{1,3}),(\d{1,2}(?:\.\d+)?)(?:,(\d{1,2}(?:\.\d+)?))?\s*([NSEW])\s*$", re.I)


def extract_packet(data: bytes) -> bytes | None:
    start = _PACKET_START.search(data)
    if start is None:
        return None
    ends = list(_PACKET_END.finditer(data, start.start()))
    if not ends:
        return None
    return data[start.start() : ends[-1].end()]


def read_xmp(data: bytes, collector: FieldCollector, source: str = "XMP") -> None:
    packet = extract_packet(data)
    if packet is None:
        return
    root = parse_xml(packet, MAX_XMP_BYTES)
    for element in root.iter():
        _read_element(element, collector, source)
        for key, value in element.attrib.items():
            spec = XMP_FIELDS.get(local_name(key))
            if spec is not None:
                collector.add(spec[0], spec[1], value, source)
    _read_gps(root, collector, source)


def _read_element(element: Element, collector: FieldCollector, source: str) -> None:
    spec = XMP_FIELDS.get(local_name(element.tag))
    if spec is None:
        return
    items = [item.text or "" for item in element.iter(f"{{{RDF}}}li")][:MAX_LIST_ITEMS]
    value = "; ".join(item.strip() for item in items if item.strip()) if items else (element.text or "")
    collector.add(spec[0], spec[1], value, source)


def _read_gps(root: Element, collector: FieldCollector, source: str) -> None:
    latitude = _xmp_coordinate(_value_of(root, "GPSLatitude"))
    longitude = _xmp_coordinate(_value_of(root, "GPSLongitude"))
    if latitude is not None and longitude is not None:
        collector.add_position(latitude, longitude, f"{source} GPS")


def _value_of(root: Element, name: str) -> str:
    for element in root.iter():
        for key, value in element.attrib.items():
            if local_name(key) == (EXIF, name):
                return value
        if local_name(element.tag) == (EXIF, name):
            return element.text or ""
    return ""


def _xmp_coordinate(text: str) -> float | None:
    match = _XMP_COORDINATE.match(text)
    if match is None:
        return None
    degrees, minutes, seconds, direction = match.groups()
    value = int(degrees) + float(minutes) / 60 + float(seconds or 0) / 3600
    return -value if direction.upper() in {"S", "W"} else value
