from __future__ import annotations

from dataclasses import dataclass
from typing import TypeGuard

from atrox.domain.entities import PathSkipped, ScanEvent, ScanFailed, ScanProgress, ScanWarning, ToolDiscovered


def is_scan_event(payload: object) -> TypeGuard[ScanEvent]:
    return isinstance(payload, (ToolDiscovered, PathSkipped, ScanProgress, ScanFailed, ScanWarning))


@dataclass(slots=True)
class ScanCounters:
    directories_visited: int = 0
    files_seen: int = 0
    discovered: int = 0
    skipped: int = 0
    failures: int = 0
    warnings: int = 0

    def register(self, event: ScanEvent) -> None:
        match event:
            case ScanProgress(directories_visited=directories, files_seen=files):
                self.directories_visited = directories
                self.files_seen = files
            case ToolDiscovered():
                self.discovered += 1
            case PathSkipped():
                self.skipped += 1
            case ScanFailed():
                self.failures += 1
            case ScanWarning():
                self.warnings += 1

    def rows(self) -> list[tuple[str, int]]:
        return [
            ("Diretórios visitados", self.directories_visited),
            ("Arquivos analisados", self.files_seen),
            ("Ferramentas encontradas", self.discovered),
            ("Itens ignorados", self.skipped),
            ("Falhas", self.failures),
            ("Avisos", self.warnings),
        ]
