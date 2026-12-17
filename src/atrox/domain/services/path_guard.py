from __future__ import annotations

from pathlib import Path

from atrox.domain.errors import PathOutsideRootError


def ensure_within(candidate: Path, root: Path) -> Path:
    resolved_root = root.resolve(strict=False)
    resolved = candidate.resolve(strict=False)
    if resolved != resolved_root and resolved_root not in resolved.parents:
        raise PathOutsideRootError(f"Caminho fora da raiz autorizada: {candidate}")
    return resolved
