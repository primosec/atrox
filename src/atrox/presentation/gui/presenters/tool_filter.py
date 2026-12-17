from __future__ import annotations

from dataclasses import dataclass, field

from atrox.domain.value_objects import Language, RiskLevel
from atrox.presentation.gui.presenters.tool_rows import ToolRow


@dataclass(frozen=True, slots=True)
class ToolFilter:
    text: str = ""
    category_ids: frozenset[int] = field(default_factory=frozenset)
    language: Language | None = None
    risk: RiskLevel | None = None
    tag: str | None = None
    favorites_only: bool = False

    def matches(self, row: ToolRow) -> bool:
        tool = row.tool
        if self.category_ids and tool.category_id not in self.category_ids:
            return False
        if self.language is not None and tool.language is not self.language:
            return False
        if self.risk is not None and tool.risk_level is not self.risk:
            return False
        if self.tag is not None and self.tag not in tool.tags:
            return False
        if self.favorites_only and not tool.favorite:
            return False
        return self._matches_text(row)

    def _matches_text(self, row: ToolRow) -> bool:
        needle = self.text.strip().lower()
        if not needle:
            return True
        tool = row.tool
        haystack = " ".join(
            (tool.name, tool.description, row.category, str(tool.root_path), " ".join(tool.tags), tool.notes)
        )
        return needle in haystack.lower()
