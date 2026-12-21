from __future__ import annotations

import io
import zipfile

from metadata_extractor.domain.errors import UnsafeContentError
from metadata_extractor.domain.file_types import FileType
from metadata_extractor.infrastructure.formats.safe_xml import MAX_XML_BYTES

MAX_MEMBERS = 10_000
MAX_SCAN_BYTES = 32 * 1_024 * 1_024
MAX_TOTAL_BYTES = 64 * 1_024 * 1_024
MAX_RATIO = 200
RATIO_CHECK_FROM = 64 * 1_024
MIMETYPE_LIMIT = 256
ENCRYPTED_FLAG = 0x1
ODF_TYPES = {
    b"application/vnd.oasis.opendocument.text": FileType.ODT,
    b"application/vnd.oasis.opendocument.text-template": FileType.ODT,
    b"application/vnd.oasis.opendocument.spreadsheet": FileType.ODS,
    b"application/vnd.oasis.opendocument.spreadsheet-template": FileType.ODS,
    b"application/vnd.oasis.opendocument.presentation": FileType.ODP,
    b"application/vnd.oasis.opendocument.presentation-template": FileType.ODP,
    b"application/vnd.oasis.opendocument.graphics": FileType.ODG,
    b"application/vnd.oasis.opendocument.graphics-template": FileType.ODG,
}
OOXML_MAIN_PARTS = (
    ("word/document.xml", FileType.DOCX),
    ("xl/workbook.xml", FileType.XLSX),
    ("ppt/presentation.xml", FileType.PPTX),
)


class SafeZip:
    def __init__(self, content: bytes) -> None:
        self._archive = zipfile.ZipFile(io.BytesIO(content))
        members = self._archive.infolist()
        if len(members) > MAX_MEMBERS:
            raise UnsafeContentError(f"ZIP com mais de {MAX_MEMBERS} membros")
        self._members = {member.filename: member for member in members}
        self._consumed = 0

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self._members)

    def has(self, name: str) -> bool:
        return name in self._members

    def read(self, name: str, limit: int = MAX_XML_BYTES) -> bytes:
        member = self._members[name]
        _ensure_member_is_safe(member, limit)
        remaining = MAX_TOTAL_BYTES - self._consumed
        if member.file_size > remaining:
            raise UnsafeContentError("limite total de descompressão do ZIP atingido")
        with self._archive.open(member) as stream:
            data = stream.read(min(limit, remaining) + 1)
        if len(data) > min(limit, remaining):
            raise UnsafeContentError(f"{name} passa do limite ao descomprimir")
        self._consumed += len(data)
        return data

    def container_type(self) -> FileType:
        if self.has("mimetype"):
            return ODF_TYPES.get(self.read("mimetype", MIMETYPE_LIMIT).strip(), FileType.ZIP)
        if self.has("[Content_Types].xml"):
            for part, file_type in OOXML_MAIN_PARTS:
                if self.has(part):
                    return file_type
        return FileType.ZIP


def _ensure_member_is_safe(member: zipfile.ZipInfo, limit: int) -> None:
    if member.flag_bits & ENCRYPTED_FLAG:
        raise UnsafeContentError(f"{member.filename} está cifrado")
    if member.file_size > limit:
        raise UnsafeContentError(f"{member.filename} tem {member.file_size} bytes, acima do limite de {limit}")
    if member.file_size >= RATIO_CHECK_FROM and member.file_size > MAX_RATIO * max(member.compress_size, 1):
        raise UnsafeContentError(f"{member.filename} tem razão de compressão acima de {MAX_RATIO}:1")
