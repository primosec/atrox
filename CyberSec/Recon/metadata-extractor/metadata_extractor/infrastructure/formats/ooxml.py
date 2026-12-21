from __future__ import annotations

import html
import re
from collections.abc import Callable

from metadata_extractor.domain.fields import FieldKind
from metadata_extractor.domain.file_types import FileType
from metadata_extractor.domain.text import collapse_spaces, shorten
from metadata_extractor.infrastructure.formats.collector import FieldCollector
from metadata_extractor.infrastructure.formats.guard import guarded
from metadata_extractor.infrastructure.formats.safe_xml import ensure_safe, local_name, parse_xml
from metadata_extractor.infrastructure.formats.zip_container import MAX_SCAN_BYTES, SafeZip

MAX_PARTS_PER_KIND = 50
MAX_RELATIONSHIP_PARTS = 200
MAX_EXCERPTS = 3
EXCERPT_LENGTH = 160
CORE = "docProps/core.xml"
APP = "docProps/app.xml"
CUSTOM = "docProps/custom.xml"
CORE_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DC = "http://purl.org/dc/elements/1.1/"
DCTERMS = "http://purl.org/dc/terms/"
APP_NS = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
SHEET = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
CORE_FIELDS: dict[tuple[str, str], tuple[FieldKind, str]] = {
    (DC, "creator"): (FieldKind.PERSON, "Autor"),
    (CORE_NS, "lastModifiedBy"): (FieldKind.PERSON, "Último a modificar"),
    (DC, "title"): (FieldKind.DESCRIPTION, "Título"),
    (DC, "subject"): (FieldKind.DESCRIPTION, "Assunto"),
    (CORE_NS, "keywords"): (FieldKind.DESCRIPTION, "Palavras-chave"),
    (DC, "description"): (FieldKind.COMMENT, "Comentários das propriedades"),
    (CORE_NS, "category"): (FieldKind.DESCRIPTION, "Categoria"),
    (CORE_NS, "contentStatus"): (FieldKind.DESCRIPTION, "Status"),
    (CORE_NS, "revision"): (FieldKind.OTHER, "Número da revisão (salvamentos)"),
    (CORE_NS, "version"): (FieldKind.OTHER, "Versão"),
    (DC, "language"): (FieldKind.OTHER, "Idioma"),
    (DC, "identifier"): (FieldKind.IDENTIFIER, "Identificador"),
    (DCTERMS, "created"): (FieldKind.DATE, "Criado em"),
    (DCTERMS, "modified"): (FieldKind.DATE, "Modificado em"),
    (CORE_NS, "lastPrinted"): (FieldKind.DATE, "Impresso em"),
}
APP_FIELDS: dict[str, tuple[FieldKind, str]] = {
    "Application": (FieldKind.SOFTWARE, "Aplicativo"),
    "AppVersion": (FieldKind.SOFTWARE, "Versão do aplicativo"),
    "Company": (FieldKind.ORGANIZATION, "Empresa"),
    "Manager": (FieldKind.PERSON, "Gerente"),
    "Template": (FieldKind.OTHER, "Modelo"),
    "HyperlinkBase": (FieldKind.PATH, "Base dos hiperlinks"),
    "TotalTime": (FieldKind.OTHER, "Tempo total de edição (minutos)"),
}
_RELATIONSHIP = re.compile(rb"<Relationship\b[^>]*>")
_ATTRIBUTE = re.compile(rb'\s([A-Za-z_][\w:.-]*)="([^"]*)"')
_LOCAL_TARGET = re.compile(r"(?i)^(?:file:|\\\\|[a-z]:[\\/])")
_WORD_REVISION = re.compile(rb"<w:(ins|del|moveFrom|moveTo)\b([^>]*)>")
_WORD_DELETED_TEXT = re.compile(rb"<w:delText\b[^>]*>([^<]{1,2000})</w:delText>")
_WORD_PERSON = re.compile(rb'<w15:person\b[^>]*\bw15:author="([^"]*)"')
_TRACKING_ON = re.compile(rb"<w:trackRevisions\b(?![^>]*w:val=\"(?:false|0)\")")
_SHEET = re.compile(rb"<sheet\b[^>]*>")
_DISPLAY_NAME = re.compile(rb'\bdisplayName="([^"]*)"')
_USER_NAME = re.compile(rb'\buserName="([^"]*)"')
_REVISION_HEADER = re.compile(rb"<header\b")
_THREADED = re.compile(rb"<threadedComment\b")
_SLIDE_COMMENT = re.compile(rb"<(?:p|p188):cm\b")
_SLIDE_AUTHOR = re.compile(rb'<(?:p:cmAuthor|p188:author)\b[^>]*\bname="([^"]*)"')
_HIDDEN_SLIDE = re.compile(rb'<p:sld\b[^>]*\bshow="(?:0|false)"')
_DRAWING_TEXT = re.compile(rb"<a:t>([^<]{1,2000})</a:t>")
_SHEET_COMMENTS = re.compile(r"^xl/comments\d*\.xml$")
_THREADED_PARTS = re.compile(r"^xl/threadedComments/[^/]+\.xml$")
_SLIDE_COMMENT_PARTS = re.compile(r"^ppt/comments/[^/]+\.xml$")
_NOTES_PARTS = re.compile(r"^ppt/notesSlides/notesSlide\d+\.xml$")
_SLIDE_PARTS = re.compile(r"^ppt/slides/slide\d+\.xml$")
SLIDE_AUTHOR_PARTS = ("ppt/commentAuthors.xml", "ppt/authors.xml")


def read_ooxml(archive: SafeZip, file_type: FileType, collector: FieldCollector) -> None:
    steps: list[tuple[str, Callable[[], None]]] = [
        (CORE, lambda: _core(archive, collector)),
        (APP, lambda: _app(archive, collector)),
        (CUSTOM, lambda: _custom(archive, collector)),
        ("Relações (.rels)", lambda: _relationships(archive, collector)),
    ]
    steps.extend(_type_steps(archive, file_type, collector))
    for part, step in steps:
        guarded(collector, part, step)


def _type_steps(
    archive: SafeZip, file_type: FileType, collector: FieldCollector
) -> list[tuple[str, Callable[[], None]]]:
    if file_type is FileType.DOCX:
        return [
            ("word/comments.xml", lambda: _word_comments(archive, collector)),
            ("word/document.xml", lambda: _word_revisions(archive, collector)),
            ("word/people.xml", lambda: _word_people(archive, collector)),
            ("word/settings.xml", lambda: _word_settings(archive, collector)),
        ]
    if file_type is FileType.XLSX:
        return [
            ("Comentários da planilha", lambda: _sheet_comments(archive, collector)),
            ("xl/workbook.xml", lambda: _hidden_sheets(archive, collector)),
            ("xl/revisions", lambda: _sheet_revisions(archive, collector)),
        ]
    if file_type is FileType.PPTX:
        return [
            ("Comentários dos slides", lambda: _slide_comments(archive, collector)),
            ("Anotações do apresentador", lambda: _speaker_notes(archive, collector)),
            ("Slides ocultos", lambda: _hidden_slides(archive, collector)),
        ]
    return []


def _core(archive: SafeZip, collector: FieldCollector) -> None:
    if not archive.has(CORE):
        return
    for element in parse_xml(archive.read(CORE)):
        spec = CORE_FIELDS.get(local_name(element.tag))
        if spec is not None:
            text = element.text or ""
            collector.add(spec[0], spec[1], iso_date(text) if spec[0] is FieldKind.DATE else text, CORE)


def _app(archive: SafeZip, collector: FieldCollector) -> None:
    if not archive.has(APP):
        return
    for element in parse_xml(archive.read(APP)):
        namespace, name = local_name(element.tag)
        spec = APP_FIELDS.get(name) if namespace == APP_NS else None
        if spec is not None:
            collector.add(spec[0], spec[1], element.text or "", APP)


def _custom(archive: SafeZip, collector: FieldCollector) -> None:
    if not archive.has(CUSTOM):
        return
    for element in parse_xml(archive.read(CUSTOM)):
        name = element.attrib.get("name", "")
        value = " ".join(child.text or "" for child in element)
        collector.add(FieldKind.OTHER, f"Propriedade personalizada: {name}", value, CUSTOM)


def _relationships(archive: SafeZip, collector: FieldCollector) -> None:
    parts = [name for name in archive.names if name.endswith(".rels")][:MAX_RELATIONSHIP_PARTS]
    for part in parts:
        content = archive.read(part)
        ensure_safe(content)
        for match in _RELATIONSHIP.finditer(content):
            _relationship(part, attributes(match.group(0)), collector)


def _relationship(part: str, values: dict[str, str], collector: FieldCollector) -> None:
    target, kind = values.get("Target", ""), values.get("Type", "")
    external = values.get("TargetMode", "") == "External"
    if kind.endswith("/attachedTemplate"):
        collector.add(FieldKind.PATH, "Modelo anexado", target, part)
    elif external and kind.endswith(("/oleObject", "/externalLinkPath", "/frame", "/subDocument")):
        collector.add(FieldKind.PATH, "Vínculo externo", target, part)
    elif external and _LOCAL_TARGET.match(target):
        collector.add(FieldKind.PATH, "Referência a arquivo local ou de rede", target, part)


def _word_comments(archive: SafeZip, collector: FieldCollector) -> None:
    part = "word/comments.xml"
    if not archive.has(part):
        return
    comments = parse_xml(archive.read(part)).findall(f"{{{WORD}}}comment")
    authors = [comment.attrib.get(f"{{{WORD}}}author", "") for comment in comments]
    texts = ["".join(item.text or "" for item in comment.iter(f"{{{WORD}}}t")) for comment in comments]
    _report_comments(collector, part, len(comments), authors, texts)


def _word_revisions(archive: SafeZip, collector: FieldCollector) -> None:
    part = "word/document.xml"
    if not archive.has(part):
        return
    content = archive.read(part, MAX_SCAN_BYTES)
    ensure_safe(content, MAX_SCAN_BYTES)
    changes = _WORD_REVISION.findall(content)
    if not changes:
        return
    insertions = sum(1 for kind, _ in changes if kind in {b"ins", b"moveTo"})
    deletions = len(changes) - insertions
    collector.add(
        FieldKind.REVISION,
        "Revisões controladas não aceitas",
        f"{insertions} inserção(ões) e {deletions} exclusão(ões)",
        part,
    )
    for _, raw in changes:
        collector.add(FieldKind.PERSON, "Autor de revisão", attributes(raw).get("w:author", ""), part)
    for raw in _WORD_DELETED_TEXT.findall(content)[:MAX_EXCERPTS]:
        collector.add(FieldKind.REVISION, "Trecho apagado que continua no arquivo", _excerpt(raw), part)


def _word_people(archive: SafeZip, collector: FieldCollector) -> None:
    part = "word/people.xml"
    if archive.has(part):
        for raw in _WORD_PERSON.findall(_scanned(archive, part)):
            collector.add(FieldKind.PERSON, "Pessoa registrada no documento", _unescaped(raw), part)


def _word_settings(archive: SafeZip, collector: FieldCollector) -> None:
    part = "word/settings.xml"
    if archive.has(part) and _TRACKING_ON.search(_scanned(archive, part)):
        collector.note("Controle de alterações ligado: novas edições ficam registradas no arquivo")


def _sheet_comments(archive: SafeZip, collector: FieldCollector) -> None:
    for part in _parts(archive, _SHEET_COMMENTS):
        root = parse_xml(archive.read(part))
        authors = [item.text or "" for item in root.iter(f"{{{SHEET}}}author")]
        comments = list(root.iter(f"{{{SHEET}}}comment"))
        texts = ["".join(item.text or "" for item in comment.iter(f"{{{SHEET}}}t")) for comment in comments]
        _report_comments(collector, part, len(comments), authors, texts)
    threaded = sum(len(_THREADED.findall(_scanned(archive, part))) for part in _parts(archive, _THREADED_PARTS))
    if threaded:
        collector.add(FieldKind.COMMENT, "Comentários em conversa", f"{threaded} comentário(s)", "xl/threadedComments")
    if archive.has("xl/persons/person.xml"):
        for raw in _DISPLAY_NAME.findall(_scanned(archive, "xl/persons/person.xml")):
            collector.add(FieldKind.PERSON, "Pessoa em comentários", _unescaped(raw), "xl/persons/person.xml")


def _hidden_sheets(archive: SafeZip, collector: FieldCollector) -> None:
    part = "xl/workbook.xml"
    if not archive.has(part):
        return
    for match in _SHEET.finditer(_scanned(archive, part)):
        values = attributes(match.group(0))
        if values.get("state") in {"hidden", "veryHidden"}:
            collector.add(FieldKind.HIDDEN, "Planilha oculta", values.get("name", "sem nome"), part)


def _sheet_revisions(archive: SafeZip, collector: FieldCollector) -> None:
    part = "xl/revisions/revisionHeaders.xml"
    if not archive.has(part):
        return
    content = _scanned(archive, part)
    count = len(_REVISION_HEADER.findall(content))
    collector.add(FieldKind.REVISION, "Histórico de alterações compartilhadas", f"{count} registro(s)", part)
    for raw in _USER_NAME.findall(content):
        collector.add(FieldKind.PERSON, "Autor de alteração", _unescaped(raw), part)


def _slide_comments(archive: SafeZip, collector: FieldCollector) -> None:
    count = sum(len(_SLIDE_COMMENT.findall(_scanned(archive, part))) for part in _parts(archive, _SLIDE_COMMENT_PARTS))
    if count:
        collector.add(FieldKind.COMMENT, "Comentários", f"{count} comentário(s)", "ppt/comments")
    for part in SLIDE_AUTHOR_PARTS:
        if archive.has(part):
            for raw in _SLIDE_AUTHOR.findall(_scanned(archive, part)):
                collector.add(FieldKind.PERSON, "Autor de comentário", _unescaped(raw), part)


def _speaker_notes(archive: SafeZip, collector: FieldCollector) -> None:
    parts = _parts(archive, _NOTES_PARTS)
    texts = [" ".join(_unescaped(raw) for raw in _DRAWING_TEXT.findall(_scanned(archive, part))) for part in parts]
    written = [text for text in texts if text.strip()]
    if not written:
        return
    collector.add(
        FieldKind.HIDDEN, "Anotações do apresentador", f"{len(written)} slide(s) com anotações", "ppt/notesSlides"
    )
    for text in written[:MAX_EXCERPTS]:
        collector.add(
            FieldKind.HIDDEN, "Trecho de anotação", shorten(collapse_spaces(text), EXCERPT_LENGTH), "ppt/notesSlides"
        )


def _hidden_slides(archive: SafeZip, collector: FieldCollector) -> None:
    hidden = [part for part in _parts(archive, _SLIDE_PARTS) if _HIDDEN_SLIDE.search(_scanned(archive, part))]
    if hidden:
        names = ", ".join(part.rsplit("/", 1)[-1] for part in hidden)
        collector.add(FieldKind.HIDDEN, "Slides ocultos", f"{len(hidden)}: {names}", "ppt/slides")


def _report_comments(collector: FieldCollector, part: str, count: int, authors: list[str], texts: list[str]) -> None:
    if not count:
        return
    collector.add(FieldKind.COMMENT, "Comentários", f"{count} comentário(s)", part)
    for author in authors:
        collector.add(FieldKind.PERSON, "Autor de comentário", author, part)
    for text in [text for text in texts if text.strip()][:MAX_EXCERPTS]:
        collector.add(FieldKind.COMMENT, "Trecho de comentário", shorten(collapse_spaces(text), EXCERPT_LENGTH), part)


def _parts(archive: SafeZip, pattern: re.Pattern[str]) -> list[str]:
    return sorted(name for name in archive.names if pattern.match(name))[:MAX_PARTS_PER_KIND]


def _scanned(archive: SafeZip, part: str) -> bytes:
    content = archive.read(part)
    ensure_safe(content)
    return content


def _excerpt(raw: bytes) -> str:
    return shorten(collapse_spaces(_unescaped(raw)), EXCERPT_LENGTH)


def _unescaped(raw: bytes) -> str:
    return html.unescape(raw.decode("utf-8", errors="replace"))


def attributes(tag: bytes) -> dict[str, str]:
    return {name.decode("ascii"): _unescaped(value) for name, value in _ATTRIBUTE.findall(tag)}


def iso_date(text: str) -> str:
    return text.strip().replace("T", " ").replace("Z", " UTC")
