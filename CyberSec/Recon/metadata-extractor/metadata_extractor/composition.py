from __future__ import annotations

from metadata_extractor.application.service import ExtractionService
from metadata_extractor.infrastructure.clock import SystemClock
from metadata_extractor.infrastructure.formats.reader import FormatMetadataReader
from metadata_extractor.infrastructure.local_filesystem import LocalFileSystem


def create_extraction_service() -> ExtractionService:
    return ExtractionService(LocalFileSystem(), FormatMetadataReader(), SystemClock())
