from __future__ import annotations

import html
import re

from metadata_extractor.domain.fields import FieldKind
from metadata_extractor.infrastructure.formats.collector import FieldCollector
from metadata_extractor.infrastructure.formats.guard import guarded
from metadata_extractor.infrastructure.formats.ooxml import iso_date
from metadata_extractor.infrastructure.formats.safe_xml import ensure_safe, local_name, parse_xml
from metadata_extractor.infrastructure.formats.zip_container import MAX_SCAN_BYTES, SafeZip

META = "meta.xml"
CONTENT = "content.xml"
META_NS = "urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
DC = "http://purl.org/dc/elements/1.1/"
XLINK = "http://www.w3.org/1999/xlink"
META_FIELDS: dict[tuple[str, str], tuple[FieldKind, str]] = {
    (META_NS, "generator"): (FieldKind.SOFTWARE, "Gerado por"),
    (META_NS, "initial-creator"): (FieldKind.PERSON, "Autor original"),
    (DC, "creator"): (FieldKind.PERSON, "Último a modificar"),
    (META_NS, "printed-by"): (FieldKind.PERSON, "Impresso por"),
    (DC, "title"): (FieldKind.DESCRIPTION, "Título"),
    (DC, "subject"): (FieldKind.DESCRIPTION, "Assunto"),
    (DC, "description"): (FieldKind.COMMENT, "Comentários das propriedades"),
    (META_NS, "keyword"): (FieldKind.DESCRIPTION, "Palavras-chave"),
    (DC, "language"): (FieldKind.OTHER, "Idioma"),
    (META_NS, "creation-date"): (FieldKind.DATE, "Criado em"),
    (DC, "date"): (FieldKind.DATE, "Modificado em"),
    (META_NS, "print-date"): (FieldKind.DATE, "Impresso em"),
    (META_NS, "editing-cycles"): (FieldKind.OTHER, "Ciclos de edição"),
    (META_NS, "editing-duration"): (FieldKind.OTHER, "Tempo de edição"),
}
MAX_AUTHORS = 50
_ANNOTATION = re.compile(rb"<office:annotation\b")
_ANNOTATION_AUTHOR = re.compile(rb"<office:annotation\b.{0,4000}?<dc:creator>([^<]{0,300})</dc:creator>", re.DOTALL)
_CHANGE = re.compile(rb"<text:changed-region\b")
_CHANGE_AUTHOR = re.compile(rb"<text:changed-region\b.{0,4000}?<dc:creator>([^<]{0,300})</dc:creator>", re.DOTALL)
_HIDDEN = re.compile(rb"<text:hidden-(?:paragraph|text)\b|<text:section\b[^>]*text:display=\"none\"")


def read_odf(archive: SafeZip, collector: FieldCollector) -> None:
    guarded(collector, META, lambda: _meta(archive, collector))
    guarded(collector, CONTENT, lambda: _content(archive, collector))


def _meta(archive: SafeZip, collector: FieldCollector) -> None:
    if not archive.has(META):
        return
    for element in parse_xml(archive.read(META)).iter():
        key = local_name(element.tag)
        spec = META_FIELDS.get(key)
        if spec is not None:
            text = element.text or ""
            collector.add(spec[0], spec[1], iso_date(text) if spec[0] is FieldKind.DATE else text, META)
        elif key == (META_NS, "template"):
            collector.add(FieldKind.PATH, "Modelo", element.attrib.get(f"{{{XLINK}}}href", ""), META)
        elif key == (META_NS, "user-defined"):
            name = element.attrib.get(f"{{{META_NS}}}name", "")
            collector.add(FieldKind.OTHER, f"Propriedade personalizada: {name}", element.text or "", META)


def _content(archive: SafeZip, collector: FieldCollector) -> None:
    if not archive.has(CONTENT):
        return
    content = archive.read(CONTENT, MAX_SCAN_BYTES)
    ensure_safe(content, MAX_SCAN_BYTES)
    annotations = len(_ANNOTATION.findall(content))
    if annotations:
        collector.add(FieldKind.COMMENT, "Comentários", f"{annotations} comentário(s)", CONTENT)
        _authors(_ANNOTATION_AUTHOR, content, "Autor de comentário", collector)
    changes = len(_CHANGE.findall(content))
    if changes:
        collector.add(FieldKind.REVISION, "Alterações registradas", f"{changes} alteração(ões) não aceitas", CONTENT)
        _authors(_CHANGE_AUTHOR, content, "Autor de alteração", collector)
    hidden = len(_HIDDEN.findall(content))
    if hidden:
        collector.add(FieldKind.HIDDEN, "Texto ou seção oculta", f"{hidden} trecho(s)", CONTENT)


def _authors(pattern: re.Pattern[bytes], content: bytes, label: str, collector: FieldCollector) -> None:
    for raw in pattern.findall(content)[:MAX_AUTHORS]:
        collector.add(FieldKind.PERSON, label, html.unescape(raw.decode("utf-8", errors="replace")), CONTENT)
