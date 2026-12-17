from __future__ import annotations

import re
from pathlib import Path, PurePath

from atrox.domain.value_objects import Language
from atrox.infrastructure.filesystem.safe_file import open_regular_file

HEADER_BYTES = 256

EXTENSION_LANGUAGES: dict[str, Language] = {
    ".py": Language.PYTHON,
    ".sh": Language.SHELL,
    ".bash": Language.SHELL,
    ".js": Language.JAVASCRIPT,
    ".mjs": Language.JAVASCRIPT,
    ".cjs": Language.JAVASCRIPT,
    ".ts": Language.TYPESCRIPT,
    ".rb": Language.RUBY,
    ".go": Language.GO,
    ".rs": Language.RUST,
    ".ps1": Language.POWERSHELL,
    ".java": Language.JAVA,
    ".jar": Language.JAVA,
    ".md": Language.DOCUMENTATION,
    ".txt": Language.DOCUMENTATION,
    ".pdf": Language.DOCUMENTATION,
    ".toml": Language.CONFIGURATION,
    ".yaml": Language.CONFIGURATION,
    ".yml": Language.CONFIGURATION,
    ".json": Language.CONFIGURATION,
}

BINARY_SIGNATURES: tuple[bytes, ...] = (b"\x7fELF", b"MZ")
_PATH_SEPARATORS = re.compile(r"[\\/]")

_SHEBANG_INTERPRETERS: tuple[tuple[re.Pattern[str], Language], ...] = (
    (re.compile(r"(python|pypy)[0-9.]*"), Language.PYTHON),
    (re.compile(r"(ba|da|k|z|a)?sh"), Language.SHELL),
    (re.compile(r"node|nodejs"), Language.JAVASCRIPT),
    (re.compile(r"ruby[0-9.]*"), Language.RUBY),
    (re.compile(r"pwsh|powershell"), Language.POWERSHELL),
)


class LanguageDetector:
    def detect(self, path: Path) -> Language:
        by_name = self.from_name(path.name)
        if by_name is not None:
            return by_name
        return self.from_header(self._read_header(path))

    @staticmethod
    def from_name(name: str) -> Language | None:
        return EXTENSION_LANGUAGES.get(PurePath(name).suffix.lower())

    def from_header(self, header: bytes) -> Language:
        if header.startswith(BINARY_SIGNATURES):
            return Language.BINARY
        if header.startswith(b"#!"):
            return self._from_shebang(header)
        return Language.UNKNOWN

    @staticmethod
    def _from_shebang(header: bytes) -> Language:
        first_line = header[2:].split(b"\n", 1)[0].decode("utf-8", errors="replace").strip()
        program = _shebang_program(first_line.split())
        for pattern, language in _SHEBANG_INTERPRETERS:
            if pattern.fullmatch(program):
                return language
        return Language.UNKNOWN

    @staticmethod
    def _read_header(path: Path) -> bytes:
        try:
            with open_regular_file(path) as opened:
                return opened.read_at_most(HEADER_BYTES)
        except OSError:
            return b""


def _shebang_program(tokens: list[str]) -> str:
    if not tokens:
        return ""
    program = _program_name(tokens[0])
    if program != "env":
        return program
    arguments = [token for token in tokens[1:] if not token.startswith("-") and "=" not in token]
    return _program_name(arguments[0]) if arguments else ""


def _program_name(token: str) -> str:
    name = _PATH_SEPARATORS.split(token)[-1].lower()
    return name.removesuffix(".exe")
