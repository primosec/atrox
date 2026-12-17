from __future__ import annotations

import os
import re
from collections.abc import Mapping

POSIX_ALLOWED_VARIABLES: frozenset[str] = frozenset(
    {"PATH", "LANG", "LC_ALL", "LC_CTYPE", "TERM", "TZ", "HOME", "USER", "LOGNAME", "TMPDIR"}
)
WINDOWS_EXTRA_VARIABLES: frozenset[str] = frozenset(
    {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA"}
)
ALLOWED_VARIABLES_BY_PLATFORM: dict[str, frozenset[str]] = {
    "posix": POSIX_ALLOWED_VARIABLES,
    "nt": POSIX_ALLOWED_VARIABLES | WINDOWS_EXTRA_VARIABLES,
}
FORCED_VARIABLES: dict[str, str] = {"PYTHONIOENCODING": "utf-8"}
DEFAULT_POSIX_PATH = "/usr/local/bin:/usr/bin:/bin"
RESERVED_PREFIX = "ATROX_"
_SECRET_NAME = re.compile(r"PASS|SECRET|TOKEN|KEY|CREDENTIAL|AUTH|COOKIE|SESSION|PRIVATE", re.IGNORECASE)


class MinimalEnvironmentProvider:
    def __init__(self, source: Mapping[str, str] | None = None, platform_name: str = os.name) -> None:
        self._source = source
        self._platform_name = platform_name

    def minimal_environment(self) -> Mapping[str, str]:
        source = os.environ if self._source is None else self._source
        allowed = ALLOWED_VARIABLES_BY_PLATFORM.get(self._platform_name, POSIX_ALLOWED_VARIABLES)
        environment = {
            name: value for name, value in source.items() if name.upper() in allowed and is_shareable_variable(name)
        }
        environment.update(self._sanitized_path(source))
        environment.update(FORCED_VARIABLES)
        return environment

    def _sanitized_path(self, source: Mapping[str, str]) -> dict[str, str]:
        path_name, raw_path = _find_path_variable(source)
        entries = sanitize_search_path(raw_path, self._platform_name)
        if entries:
            return {path_name: entries}
        if self._platform_name == "posix":
            return {path_name: DEFAULT_POSIX_PATH}
        return {}


def is_shareable_variable(name: str) -> bool:
    return not name.upper().startswith(RESERVED_PREFIX) and not _SECRET_NAME.search(name)


def sanitize_search_path(raw_path: str, platform_name: str = os.name) -> str:
    separator = ";" if platform_name == "nt" else ":"
    unique: dict[str, None] = {}
    for entry in raw_path.split(separator):
        cleaned = entry.strip().strip('"')
        if cleaned and _is_absolute(cleaned, platform_name):
            unique.setdefault(cleaned, None)
    return separator.join(unique)


def _find_path_variable(source: Mapping[str, str]) -> tuple[str, str]:
    for name, value in source.items():
        if name.upper() == "PATH":
            return name, value
    return "PATH", ""


def _is_absolute(entry: str, platform_name: str) -> bool:
    if platform_name == "nt":
        return re.match(r"[A-Za-z]:[\\/]", entry) is not None or entry.startswith("\\\\")
    return entry.startswith("/")
