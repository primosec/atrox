from __future__ import annotations

from collections.abc import Callable

from metadata_extractor.domain.fields import Extraction
from metadata_extractor.domain.file_types import FileType
from metadata_extractor.infrastructure.formats.collector import FieldCollector
from metadata_extractor.infrastructure.formats.guard import guarded
from metadata_extractor.infrastructure.formats.jpeg import read_jpeg
from metadata_extractor.infrastructure.formats.odf import read_odf
from metadata_extractor.infrastructure.formats.ooxml import read_ooxml
from metadata_extractor.infrastructure.formats.pdf import read_pdf
from metadata_extractor.infrastructure.formats.png import read_png
from metadata_extractor.infrastructure.formats.tiff import read_tiff
from metadata_extractor.infrastructure.formats.webp import read_webp
from metadata_extractor.infrastructure.formats.zip_container import SafeZip

ODF_TYPES = frozenset({FileType.ODT, FileType.ODS, FileType.ODP, FileType.ODG})
OOXML_TYPES = frozenset({FileType.DOCX, FileType.XLSX, FileType.PPTX})
ImageReader = Callable[[bytes, FieldCollector], None]
BINARY_READERS: dict[FileType, ImageReader] = {
    FileType.JPEG: read_jpeg,
    FileType.PNG: read_png,
    FileType.TIFF: read_tiff,
    FileType.WEBP: read_webp,
    FileType.PDF: read_pdf,
}


class FormatMetadataReader:
    def read(self, content: bytes, detected: FileType) -> Extraction:
        collector = FieldCollector()
        reader = BINARY_READERS.get(detected)
        if reader is not None:
            guarded(collector, detected.label.capitalize(), lambda: reader(content, collector))
        elif detected is FileType.ZIP:
            guarded(collector, "Contêiner ZIP", lambda: _read_container(content, collector))
        return collector.result()


def _read_container(content: bytes, collector: FieldCollector) -> None:
    archive = SafeZip(content)
    file_type = archive.container_type()
    collector.refined_type = file_type
    if file_type in OOXML_TYPES:
        read_ooxml(archive, file_type, collector)
    elif file_type in ODF_TYPES:
        read_odf(archive, collector)
