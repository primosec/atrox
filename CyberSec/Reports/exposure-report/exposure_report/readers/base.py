from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from exposure_report.domain.extraction import Extraction

SUPPORTED_SCHEMAS = frozenset({1})


@dataclass(frozen=True, slots=True)
class FormatReader:
    tool_id: str
    tool_name: str
    parse: Callable[[Mapping[str, object], int, str], Extraction]
    schema_versions: frozenset[int] = SUPPORTED_SCHEMAS

    def read(self, document: Mapping[str, object], source: int) -> Extraction:
        return self.parse(document, source, self.tool_name)
