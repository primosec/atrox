from __future__ import annotations

import hashlib

from metadata_extractor.application.contracts import FileSystem, MetadataReader
from metadata_extractor.domain.fields import Extraction
from metadata_extractor.domain.file_types import SIGNATURE_BYTES, FileType, detect_type, extension_mismatch
from metadata_extractor.domain.identities import derived_identity_fields
from metadata_extractor.domain.privacy import assess
from metadata_extractor.domain.report import FileReport, FileStatus, PlannedAction, PlannedFile
from metadata_extractor.domain.text import printable

MAX_FIELDS_PER_FILE = 120
MEDIA_NOTE = "Áudio e vídeo não têm extração de metadados nesta versão; só tipo, tamanho e SHA-256."
UNSUPPORTED_NOTE = "Formato sem extração de metadados nesta versão; só tipo, tamanho e SHA-256."


class FileAnalyzer:
    def __init__(self, files: FileSystem, reader: MetadataReader) -> None:
        self._files = files
        self._reader = reader

    def analyze(self, planned: PlannedFile, max_size: int) -> FileReport:
        if planned.action is PlannedAction.TOO_LARGE:
            return self._too_large(planned, planned.size, max_size)
        try:
            content = self._files.read(planned.path, max_size)
        except OSError as error:
            return self._unreadable(planned, error)
        if len(content) > max_size:
            return self._too_large(planned, len(content), max_size)
        return self._report(planned, content)

    def _report(self, planned: PlannedFile, content: bytes) -> FileReport:
        if not content:
            return self._empty(planned)
        detected = detect_type(content[:SIGNATURE_BYTES])
        digest = hashlib.sha256(content).hexdigest()
        extraction = self._reader.read(content, detected) if detected.readable else Extraction()
        final_type = extraction.refined_type or detected
        fields = (*extraction.fields, *derived_identity_fields(extraction.fields))
        notes = [*_mismatch(planned.extension, final_type), *extraction.notes]
        if not final_type.supported:
            notes.append(MEDIA_NOTE if final_type.is_media else UNSUPPORTED_NOTE)
        if len(fields) > MAX_FIELDS_PER_FILE:
            notes.append(
                f"{len(fields) - MAX_FIELDS_PER_FILE} campo(s) além do limite de {MAX_FIELDS_PER_FILE} omitido(s)"
            )
            fields = fields[:MAX_FIELDS_PER_FILE]
        return FileReport(
            display=planned.display,
            size=len(content),
            extension=planned.extension,
            status=FileStatus.ANALYZED if final_type.supported else FileStatus.UNSUPPORTED,
            detected=final_type,
            sha256=digest,
            fields=fields,
            positions=extraction.positions,
            findings=assess(fields),
            notes=tuple(notes),
        )

    def _too_large(self, planned: PlannedFile, size: int, max_size: int) -> FileReport:
        try:
            detected = detect_type(self._files.read(planned.path, SIGNATURE_BYTES)[:SIGNATURE_BYTES])
        except OSError as error:
            return self._unreadable(planned, error)
        note = f"Maior que o limite de leitura ({max_size // (1_024 * 1_024)} MiB): metadados não analisados."
        return FileReport(
            display=planned.display,
            size=size,
            extension=planned.extension,
            status=FileStatus.TOO_LARGE,
            detected=detected,
            notes=(*_mismatch(planned.extension, detected), note),
        )

    @staticmethod
    def _empty(planned: PlannedFile) -> FileReport:
        return FileReport(
            display=planned.display,
            size=0,
            extension=planned.extension,
            status=FileStatus.EMPTY,
            sha256=hashlib.sha256(b"").hexdigest(),
        )

    @staticmethod
    def _unreadable(planned: PlannedFile, error: OSError) -> FileReport:
        reason = printable(error.strerror or type(error).__name__, 120)
        return FileReport(
            display=planned.display,
            size=planned.size,
            extension=planned.extension,
            status=FileStatus.UNREADABLE,
            notes=(f"Não foi possível ler o arquivo: {reason}",),
        )


def _mismatch(extension: str, detected: FileType) -> tuple[str, ...]:
    expected = extension_mismatch(extension, detected)
    if expected is None:
        return ()
    shown = printable(extension, 40)
    if detected is FileType.UNKNOWN:
        return (f"A extensão {shown} indica {expected.label}, mas o conteúdo não tem assinatura reconhecida.",)
    return (f"A extensão {shown} indica {expected.label}, mas o conteúdo é {detected.label}.",)
