from __future__ import annotations

from enum import StrEnum


class Language(StrEnum):
    PYTHON = "python"
    SHELL = "shell"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    RUBY = "ruby"
    GO = "go"
    RUST = "rust"
    POWERSHELL = "powershell"
    JAVA = "java"
    BINARY = "binary"
    DOCUMENTATION = "documentation"
    CONFIGURATION = "configuration"
    UNKNOWN = "unknown"

    @property
    def is_source_code(self) -> bool:
        return self not in _NON_CODE

    @property
    def is_runnable_candidate(self) -> bool:
        return self in _RUNNABLE


_NON_CODE: frozenset[Language] = frozenset(
    {Language.DOCUMENTATION, Language.CONFIGURATION, Language.UNKNOWN, Language.BINARY}
)

_RUNNABLE: frozenset[Language] = frozenset(
    {
        Language.PYTHON,
        Language.SHELL,
        Language.JAVASCRIPT,
        Language.RUBY,
        Language.POWERSHELL,
        Language.JAVA,
        Language.BINARY,
    }
)
