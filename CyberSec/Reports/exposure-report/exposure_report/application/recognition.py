from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from exposure_report.application.contracts import ToolReader
from exposure_report.application.documents import RejectedDocumentError
from exposure_report.domain.sources import SkipReason
from exposure_report.domain.text import printable

MAX_SHOWN_ID = 64


@dataclass(frozen=True, slots=True)
class Recognized:
    reader: ToolReader
    tool_version: str
    schema_version: int


def recognize(document: Mapping[str, object], readers: Mapping[str, ToolReader]) -> Recognized:
    tool = document.get("tool")
    plan_only = "plan" in document and "status" not in document
    if not isinstance(tool, dict) or not isinstance(tool.get("id"), str):
        raise RejectedDocumentError(SkipReason.PLAN_ONLY if plan_only else SkipReason.NO_TOOL)
    tool_id = str(tool["id"])
    reader = readers.get(tool_id)
    if reader is None:
        raise RejectedDocumentError(SkipReason.UNKNOWN_TOOL, printable(tool_id, MAX_SHOWN_ID))
    schema = document.get("schema_version")
    if isinstance(schema, bool) or not isinstance(schema, int) or schema not in reader.schema_versions:
        shown = printable(str(schema), MAX_SHOWN_ID) if schema is not None else "ausente"
        raise RejectedDocumentError(SkipReason.UNSUPPORTED_SCHEMA, f"{reader.tool_name}: schema_version {shown}")
    if plan_only:
        raise RejectedDocumentError(SkipReason.PLAN_ONLY, reader.tool_name)
    if not isinstance(document.get("status"), str):
        raise RejectedDocumentError(SkipReason.NO_STATUS, reader.tool_name)
    version = tool.get("version")
    return Recognized(reader, version if isinstance(version, str) else "", schema)
