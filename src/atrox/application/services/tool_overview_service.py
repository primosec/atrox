from __future__ import annotations

import re

from atrox.application.dto import ToolOverview
from atrox.application.services.catalog_service import CatalogService
from atrox.application.settings import SettingsStore
from atrox.domain.entities import ExecutionRecord, Tool
from atrox.domain.errors import PathOutsideRootError
from atrox.domain.ports import ExecutionLogStore, FileHasher, PathInspector
from atrox.domain.services import SecretRedactor, assess_integrity, derive_state, ensure_within
from atrox.domain.value_objects import ContentHash, SemanticVersion

LAST_OUTPUT_BYTES = 8_192
LAST_OUTPUT_LINES = 20
MAX_OUTPUT_LINE_LENGTH = 400
_TERMINAL_SEQUENCES = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])")
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


class ToolOverviewService:
    def __init__(
        self,
        *,
        catalog: CatalogService,
        hasher: FileHasher,
        paths: PathInspector,
        logs: ExecutionLogStore,
        redactor: SecretRedactor,
        settings: SettingsStore,
        app_version: SemanticVersion,
    ) -> None:
        self._catalog = catalog
        self._hasher = hasher
        self._paths = paths
        self._logs = logs
        self._redactor = redactor
        self._settings = settings
        self._app_version = app_version

    def overview(self, tool_id: int) -> ToolOverview:
        details = self._catalog.details(tool_id)
        tool = details.tool
        entry_exists, current_hash = self._inspect_entrypoint(tool)
        integrity = assess_integrity(tool, entry_exists=entry_exists, current_hash=current_hash)
        last_execution = details.recent_executions[0] if details.recent_executions else None
        return ToolOverview(
            details=details,
            state=derive_state(tool, integrity, self._app_version),
            integrity=integrity,
            current_hash=current_hash,
            last_execution=last_execution,
            last_output=self._last_output(last_execution),
        )

    def _inspect_entrypoint(self, tool: Tool) -> tuple[bool, ContentHash | None]:
        entry = tool.entrypoint_path
        if entry is None or not self._paths.is_file(entry):
            return False, None
        try:
            resolved = ensure_within(entry, tool.root_path)
        except PathOutsideRootError:
            return True, None
        max_bytes = self._settings.load().scanner.max_hash_megabytes * 1_024 * 1_024
        return True, self._hasher.hash_file(resolved, max_bytes)

    def _last_output(self, record: ExecutionRecord | None) -> tuple[str, ...]:
        if record is None or record.log_path is None:
            return ()
        text = self._logs.read_tail(record.log_path, LAST_OUTPUT_BYTES)
        if not text:
            return ()
        lines = self._redactor.redact_text(strip_terminal_controls(text)).splitlines()[-LAST_OUTPUT_LINES:]
        return tuple(fit_line(line) for line in lines)


def strip_terminal_controls(text: str) -> str:
    return _CONTROL_CHARACTERS.sub("", _TERMINAL_SEQUENCES.sub("", text))


def fit_line(line: str) -> str:
    fitted = line.expandtabs(4).rstrip()
    if len(fitted) <= MAX_OUTPUT_LINE_LENGTH:
        return fitted
    return f"{fitted[: MAX_OUTPUT_LINE_LENGTH - 3]}..."
