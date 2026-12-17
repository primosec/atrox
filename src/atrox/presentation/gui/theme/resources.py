from __future__ import annotations

from importlib.resources import files

RESOURCES_PACKAGE = "atrox.presentation.gui.resources"


def read_text_resource(*parts: str) -> str:
    return files(RESOURCES_PACKAGE).joinpath(*parts).read_text(encoding="utf-8")


def read_binary_resource(*parts: str) -> bytes:
    return files(RESOURCES_PACKAGE).joinpath(*parts).read_bytes()
