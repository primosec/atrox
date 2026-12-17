from __future__ import annotations

from dataclasses import dataclass

from atrox.presentation.gui.theme import Level


@dataclass(frozen=True, slots=True)
class KeyValue:
    label: str
    value: str
    monospace: bool = False
    level: Level | None = None
