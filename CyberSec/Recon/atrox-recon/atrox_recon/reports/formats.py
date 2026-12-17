from __future__ import annotations

from enum import StrEnum


class ReportFormat(StrEnum):
    JSON = "json"
    TXT = "txt"
    HTML = "html"

    @property
    def extension(self) -> str:
        return self.value


ALL_FORMATS = (ReportFormat.JSON, ReportFormat.TXT, ReportFormat.HTML)
