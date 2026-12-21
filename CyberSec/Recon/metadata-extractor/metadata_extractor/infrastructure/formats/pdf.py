from __future__ import annotations

import re
from collections.abc import Iterator

from metadata_extractor.domain.errors import MalformedContentError, UnsafeContentError
from metadata_extractor.domain.fields import FieldKind
from metadata_extractor.infrastructure.formats.collector import FieldCollector
from metadata_extractor.infrastructure.formats.compression import inflate
from metadata_extractor.infrastructure.formats.guard import MALFORMED_ERRORS, guarded
from metadata_extractor.infrastructure.formats.pdf_lexer import PdfLexer, PdfName, PdfReference, PdfValue
from metadata_extractor.infrastructure.formats.xmp import read_xmp

MAX_SCANNED_BYTES = 64 * 1_024 * 1_024
MAX_OBJECT_STREAMS = 256
MAX_OBJECTS_PER_STREAM = 100_000
MAX_METADATA_STREAMS = 16
MAX_VERSIONS = 16
MAX_STREAM_INFLATED = 8 * 1_024 * 1_024
MAX_TOTAL_INFLATED = 64 * 1_024 * 1_024
HEADER_LOOKBACK = 4_096
LINEARIZED_WINDOW = 4_096
SOURCE = "PDF Info"
INFO_FIELDS: dict[str, tuple[FieldKind, str]] = {
    "Title": (FieldKind.DESCRIPTION, "Título"),
    "Author": (FieldKind.PERSON, "Autor"),
    "Subject": (FieldKind.DESCRIPTION, "Assunto"),
    "Keywords": (FieldKind.DESCRIPTION, "Palavras-chave"),
    "Creator": (FieldKind.SOFTWARE, "Programa de criação"),
    "Producer": (FieldKind.SOFTWARE, "Produtor do PDF"),
    "CreationDate": (FieldKind.DATE, "Criado em"),
    "ModDate": (FieldKind.DATE, "Modificado em"),
    "Company": (FieldKind.ORGANIZATION, "Empresa"),
    "SourceModified": (FieldKind.DATE, "Original modificado em"),
}
IGNORED_INFO_KEYS = frozenset({"Trapped"})
_VERSION = re.compile(rb"%PDF-(\d\.\d)")
_ENCRYPT = re.compile(rb"/Encrypt\s*(?:\d+\s+\d+\s+R|<<)")
_INFO = re.compile(rb"/Info\s+(\d+)\s+(\d+)\s+R")
_OBJECT_HEADER = re.compile(rb"(\d+)\s+(\d+)\s+obj\b")
_OBJECT_STREAM = re.compile(rb"/Type\s*/ObjStm\b")
_METADATA = re.compile(rb"/Type\s*/Metadata\b")
_EMBEDDED = re.compile(rb"/Type\s*/EmbeddedFile\b")
_END_OF_FILE = re.compile(rb"%%EOF")
_STREAM_START = re.compile(rb"\s*stream(?:\r\n|\n|\r)")
_INTEGERS = re.compile(rb"\d+")
_DATE = re.compile(r"^D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?(?:(Z)|([+-])(\d{2})'?(\d{2})?'?)?")
_UTF16_BIG = b"\xfe\xff"
_UTF16_LITTLE = b"\xff\xfe"
_UTF8 = b"\xef\xbb\xbf"


class PdfDocument:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self._inflated = 0
        self._compressed: dict[int, tuple[bytes, int]] | None = None

    def find(self, number: int, generation: int = 0) -> PdfValue:
        versions = self.versions(number, generation)
        return versions[-1] if versions else None

    def versions(self, number: int, generation: int = 0) -> list[PdfValue]:
        found: list[PdfValue] = []
        located = self._compressed_objects().get(number)
        if located is not None:
            found.append(PdfLexer(*located).value())
        pattern = re.compile(rb"(?<![0-9])%d\s+%d\s+obj\b" % (number, generation))
        for match in list(pattern.finditer(self.data))[-MAX_VERSIONS:]:
            try:
                found.append(PdfLexer(self.data, match.end()).value())
            except MALFORMED_ERRORS:
                continue
        return found

    def resolve(self, value: PdfValue) -> PdfValue:
        if isinstance(value, PdfReference):
            return self.find(value.number, value.generation)
        return value

    def objects_matching(self, pattern: re.Pattern[bytes], limit: int) -> Iterator[tuple[dict[str, PdfValue], int]]:
        for count, match in enumerate(pattern.finditer(self.data)):
            if count >= limit:
                return
            try:
                located = self._enclosing_dictionary(match.start())
            except MALFORMED_ERRORS:
                continue
            if located is not None:
                yield located

    def stream(self, dictionary: dict[str, PdfValue], end: int) -> bytes | None:
        start = _STREAM_START.match(self.data, end)
        if start is None:
            return None
        length = self.resolve(dictionary.get("Length"))
        if isinstance(length, int) and 0 <= length <= len(self.data) - start.end():
            raw = self.data[start.end() : start.end() + length]
        else:
            finish = self.data.find(b"endstream", start.end())
            raw = self.data[start.end() : finish if finish >= 0 else len(self.data)]
        return self._decoded(raw, self.resolve(dictionary.get("Filter")))

    def _decoded(self, raw: bytes, filters: PdfValue) -> bytes | None:
        names = [
            item.value for item in (filters if isinstance(filters, list) else [filters]) if isinstance(item, PdfName)
        ]
        if not names:
            return raw
        if names != ["FlateDecode"]:
            return None
        budget = min(MAX_STREAM_INFLATED, MAX_TOTAL_INFLATED - self._inflated)
        if budget <= 0:
            raise UnsafeContentError("limite total de descompressão do PDF atingido")
        content = inflate(raw, budget)
        self._inflated += len(content)
        return content

    def _enclosing_dictionary(self, position: int) -> tuple[dict[str, PdfValue], int] | None:
        window_start = max(0, position - HEADER_LOOKBACK)
        headers = list(_OBJECT_HEADER.finditer(self.data, window_start, position))
        if not headers:
            return None
        lexer = PdfLexer(self.data, headers[-1].end())
        value = lexer.value()
        if not isinstance(value, dict):
            return None
        return value, lexer.position

    def _compressed_objects(self) -> dict[int, tuple[bytes, int]]:
        if self._compressed is None:
            self._compressed = {}
            for dictionary, end in self.objects_matching(_OBJECT_STREAM, MAX_OBJECT_STREAMS):
                try:
                    self._index_object_stream(dictionary, end)
                except MALFORMED_ERRORS:
                    continue
        return self._compressed

    def _index_object_stream(self, dictionary: dict[str, PdfValue], end: int) -> None:
        count, first = dictionary.get("N"), dictionary.get("First")
        if not isinstance(count, int) or not isinstance(first, int) or not 0 < count <= MAX_OBJECTS_PER_STREAM:
            return
        content = self.stream(dictionary, end)
        if content is None:
            return
        numbers = [int(item) for item in _INTEGERS.findall(content[:first])][: count * 2]
        for number, offset in zip(numbers[::2], numbers[1::2], strict=False):
            if self._compressed is not None:
                self._compressed.setdefault(number, (content, first + offset))


def read_pdf(content: bytes, collector: FieldCollector) -> None:
    data = _scanned_window(content, collector)
    version = _VERSION.search(data[:1_024])
    if version is not None:
        collector.add(FieldKind.OTHER, "Versão do formato PDF", version.group(1).decode(), "PDF")
    _incremental_updates(data, collector)
    if _ENCRYPT.search(data):
        collector.note("PDF cifrado: o dicionário Info e o XMP cifrados não foram lidos")
        return
    document = PdfDocument(data)
    guarded(collector, "Dicionário Info do PDF", lambda: _read_info(document, collector))
    guarded(collector, "Metadados XMP do PDF", lambda: _read_metadata_streams(document, collector))
    embedded = len(_EMBEDDED.findall(data))
    if embedded:
        collector.add(FieldKind.EMBEDDED, "Arquivos anexados", f"{embedded} anexo(s) dentro do PDF", "PDF")


def _scanned_window(content: bytes, collector: FieldCollector) -> bytes:
    if len(content) <= MAX_SCANNED_BYTES:
        return content
    half = MAX_SCANNED_BYTES // 2
    collector.note(f"PDF grande: analisados só os primeiros e os últimos {half // (1_024 * 1_024)} MiB")
    return content[:half] + b"\n" + content[-half:]


def _incremental_updates(data: bytes, collector: FieldCollector) -> None:
    endings = len(_END_OF_FILE.findall(data))
    linearized = b"/Linearized" in data[:LINEARIZED_WINDOW]
    updates = endings - 1 - (1 if linearized and endings >= 2 else 0)
    if updates > 0:
        collector.add(
            FieldKind.REVISION,
            "Atualizações incrementais",
            f"{updates} atualização(ões); versões anteriores do conteúdo podem continuar no arquivo",
            "PDF",
        )


def _read_info(document: PdfDocument, collector: FieldCollector) -> None:
    references = dict.fromkeys(_INFO.findall(document.data))
    versions = [
        version
        for number, generation in references
        for version in document.versions(int(number), int(generation))
        if isinstance(version, dict)
    ]
    if not versions:
        if references:
            raise MalformedContentError("dicionário Info não encontrado")
        return
    current = _info_values(document, versions[-1])
    for key, text in current:
        kind, label = _info_spec(key)
        collector.add(kind, label, text, SOURCE)
    for previous in versions[:-1]:
        for key, text in _info_values(document, previous):
            if (key, text) not in current:
                kind, label = _info_spec(key)
                collector.add(kind, f"{label} (versão anterior)", text, SOURCE)


def _info_values(document: PdfDocument, info: dict[str, PdfValue]) -> list[tuple[str, str]]:
    values: list[tuple[str, str]] = []
    for key, raw in info.items():
        value = document.resolve(raw)
        if key in IGNORED_INFO_KEYS or not isinstance(value, bytes):
            continue
        text = pdf_text(value)
        values.append((key, pdf_date(text) if _info_spec(key)[0] is FieldKind.DATE else text))
    return values


def _info_spec(key: str) -> tuple[FieldKind, str]:
    return INFO_FIELDS.get(key, (FieldKind.OTHER, f"Campo personalizado: {key}"))


def _read_metadata_streams(document: PdfDocument, collector: FieldCollector) -> None:
    for dictionary, end in document.objects_matching(_METADATA, MAX_METADATA_STREAMS):
        content = document.stream(dictionary, end)
        if content is None:
            collector.note("Fluxo de metadados do PDF com filtro não suportado")
            continue
        read_xmp(content, collector, "XMP (PDF)")


def pdf_text(raw: bytes) -> str:
    if raw.startswith(_UTF16_BIG):
        return raw[2:].decode("utf-16-be", errors="replace")
    if raw.startswith(_UTF16_LITTLE):
        return raw[2:].decode("utf-16-le", errors="replace")
    if raw.startswith(_UTF8):
        return raw[3:].decode("utf-8", errors="replace")
    return raw.decode("latin-1")


def pdf_date(text: str) -> str:
    match = _DATE.match(text.strip())
    if match is None:
        return text
    year, month, day, hour, minute, second, utc, sign, zone_hour, zone_minute = match.groups()
    date = f"{year}-{month or '01'}-{day or '01'} {hour or '00'}:{minute or '00'}:{second or '00'}"
    if utc:
        return f"{date} UTC"
    if sign:
        return f"{date} {sign}{zone_hour}:{zone_minute or '00'}"
    return date
