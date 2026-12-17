from __future__ import annotations

from atrox_recon.domain.result import ReconResult
from atrox_recon.domain.text import printable
from atrox_recon.reports.sections import Row, Section, build_sections, report_title

MAX_LABEL_WIDTH = 34
MAX_VALUE_LENGTH = 4_096
EMPTY_SECTION = "  nenhum item"


def render_text(result: ReconResult) -> str:
    title = report_title(result)
    lines = [title, "=" * len(title)]
    for section in build_sections(result):
        lines.append("")
        lines.extend(_section_lines(section))
    return "\n".join(lines) + "\n"


def _section_lines(section: Section) -> list[str]:
    lines = [section.title, "-" * len(section.title)]
    if not section.rows:
        return [*lines, EMPTY_SECTION]
    width = min(MAX_LABEL_WIDTH, max(len(row.label) for row in section.rows))
    lines.extend(_row_line(row, width) for row in section.rows)
    return lines


def _row_line(row: Row, width: int) -> str:
    value = printable(row.value, MAX_VALUE_LENGTH)
    marker = f"[{row.severity.label.upper()}] " if row.severity is not None else ""
    if not row.label:
        return f"  {marker}{value}"
    return f"  {marker}{printable(row.label, MAX_LABEL_WIDTH * 2).ljust(width)}  {value}"
