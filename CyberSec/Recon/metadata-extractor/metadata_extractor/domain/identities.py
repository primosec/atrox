from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from urllib.parse import unquote

from metadata_extractor.domain.fields import FieldKind, MetadataField

MAX_PATHS_PER_VALUE = 5
_PATH_STOP = r"[^\r\n\"<>|*?,;]"
_PATH_PATTERN = re.compile(
    r"(?i)(?:"
    rf"file:/{{1,3}}{_PATH_STOP}+"
    rf"|\b[a-z]:[\\/]{_PATH_STOP}+"
    rf"|\\\\[a-z0-9][a-z0-9._$-]*\\{_PATH_STOP}*"
    rf"|(?<![\w.:/])/(?:home|users|root|var|tmp|mnt|media|opt|srv|volumes|private|net)/{_PATH_STOP}+"
    r")"
)
_WINDOWS_USER = re.compile(r"(?i)\b[a-z]:[\\/]+(?:users|documents and settings)[\\/]+([^\\/:*?\"<>|]+)")
_UNIX_USER = re.compile(r"(?i)(?<![\w.])/(?:home|users)/([^/\\:*?\"<>|]+)")
_UNC_HOST = re.compile(r"(?i)(?:^|[^\\])\\\\([a-z0-9][a-z0-9._-]{0,62})\\")
_FILE_URL_HOST = re.compile(r"(?i)\bfile://([a-z0-9][a-z0-9._-]{0,62})/")
_GENERIC_USERS = frozenset({"public", "default", "default user", "all users", "shared", "guest", "administrator"})
_GENERIC_HOSTS = frozenset({"localhost", "?", "."})


@dataclass(frozen=True, slots=True)
class Identities:
    paths: tuple[str, ...] = ()
    users: tuple[str, ...] = ()
    machines: tuple[str, ...] = ()


def find_paths(text: str) -> tuple[str, ...]:
    found = (match.group(0).rstrip(" .") for match in _PATH_PATTERN.finditer(text))
    return tuple(dict.fromkeys(path for path in found if len(path) > 3))[:MAX_PATHS_PER_VALUE]


def identities_in(text: str) -> Identities:
    readable = unquote(text) if "%" in text else text
    users = [match.group(1).strip() for pattern in (_WINDOWS_USER, _UNIX_USER) for match in pattern.finditer(readable)]
    machines = [match.group(1) for pattern in (_UNC_HOST, _FILE_URL_HOST) for match in pattern.finditer(readable)]
    return Identities(
        paths=find_paths(readable),
        users=_unique(user for user in users if user and user.lower() not in _GENERIC_USERS),
        machines=_unique(host for host in machines if host.lower() not in _GENERIC_HOSTS),
    )


def derived_identity_fields(fields: Iterable[MetadataField]) -> tuple[MetadataField, ...]:
    originals = tuple(fields)
    known = {(field.kind, field.value) for field in originals}
    derived: list[MetadataField] = []
    for field in originals:
        for candidate in _identity_fields(field):
            key = (candidate.kind, candidate.value)
            if key not in known:
                known.add(key)
                derived.append(candidate)
    return tuple(derived)


def _identity_fields(field: MetadataField) -> Iterator[MetadataField]:
    if field.kind in {FieldKind.USER, FieldKind.MACHINE, FieldKind.GPS, FieldKind.ALTITUDE, FieldKind.DATE}:
        return
    found = identities_in(field.value)
    if field.kind is not FieldKind.PATH:
        for path in found.paths:
            yield MetadataField(FieldKind.PATH, f"Caminho citado em {field.label}", path, field.source)
    for user in found.users:
        yield MetadataField(FieldKind.USER, "Usuário do sistema (de um caminho)", user, field.source)
    for machine in found.machines:
        yield MetadataField(FieldKind.MACHINE, "Máquina ou servidor (de um caminho)", machine, field.source)


def _unique(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(values))
