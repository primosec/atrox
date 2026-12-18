from __future__ import annotations

import re
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from tech_fingerprint.domain.errors import SignatureError
from tech_fingerprint.domain.signatures import Category, EvidenceSource, Rule, Technology

SIGNATURES_FILE = Path(__file__).resolve().parent.parent / "data" / "signatures.toml"
MAX_NAME_LENGTH = 80
MAX_PATTERN_LENGTH = 300
MAX_WEIGHT = 100
TECHNOLOGY_FIELDS = frozenset({"name", "category", "implies", "rules"})
RULE_FIELDS = frozenset({"source", "pattern", "key", "version", "weight"})


def load_technologies(path: Path = SIGNATURES_FILE) -> tuple[Technology, ...]:
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise SignatureError(f"Não foi possível ler as assinaturas em {path.name}: {error}") from None
    entries = data.get("technology")
    if not isinstance(entries, list) or not entries:
        raise SignatureError(f"{path.name} não declara nenhum [[technology]]")
    technologies = tuple(_technology(entry, position) for position, entry in enumerate(entries, start=1))
    validate_catalog(technologies)
    return technologies


def validate_catalog(technologies: Sequence[Technology]) -> None:
    names = [technology.name for technology in technologies]
    duplicated = sorted({name for name in names if names.count(name) > 1})
    if duplicated:
        raise SignatureError(f"Tecnologias repetidas: {', '.join(duplicated)}")
    known = set(names)
    implied = {child for technology in technologies for child in technology.implies}
    for technology in technologies:
        unknown = sorted(set(technology.implies) - known)
        if unknown:
            raise SignatureError(f"{technology.name} implica tecnologias inexistentes: {', '.join(unknown)}")
        if technology.name in technology.implies:
            raise SignatureError(f"{technology.name} implica a si mesma")
        if not technology.rules and technology.name not in implied:
            raise SignatureError(f"{technology.name} não tem regras e nenhuma tecnologia a implica")


def _technology(entry: object, position: int) -> Technology:
    table = _table(entry, f"technology #{position}", TECHNOLOGY_FIELDS)
    name = _text(table, "name", f"technology #{position}")
    if len(name) > MAX_NAME_LENGTH:
        raise SignatureError(f"Nome acima de {MAX_NAME_LENGTH} caracteres: {name[:MAX_NAME_LENGTH]}")
    try:
        category = Category(_text(table, "category", name))
    except ValueError:
        raise SignatureError(f"{name}: categoria desconhecida {table['category']!r}") from None
    implies = table.get("implies", [])
    if not isinstance(implies, list) or not all(isinstance(item, str) and item for item in implies):
        raise SignatureError(f"{name}: implies deve ser uma lista de nomes")
    rules = table.get("rules", [])
    if not isinstance(rules, list):
        raise SignatureError(f"{name}: rules deve ser uma lista de regras")
    return Technology(name, category, tuple(_rule(rule, name) for rule in rules), tuple(implies))


def _rule(entry: object, owner: str) -> Rule:
    table = _table(entry, f"regra de {owner}", RULE_FIELDS)
    try:
        source = EvidenceSource(_text(table, "source", owner))
    except ValueError:
        raise SignatureError(f"{owner}: fonte desconhecida {table['source']!r}") from None
    key = table.get("key", "")
    if not isinstance(key, str) or key != key.lower():
        raise SignatureError(f"{owner}: key deve ser texto em minúsculas")
    if source.keyed != bool(key):
        expectation = "exige" if source.keyed else "não aceita"
        raise SignatureError(f"{owner}: a fonte {source.value} {expectation} key")
    pattern = _compile(_text(table, "pattern", owner), owner)
    version = _integer(table, "version", owner, default=0, minimum=0, maximum=pattern.groups)
    weight = _integer(table, "weight", owner, default=MAX_WEIGHT, minimum=1, maximum=MAX_WEIGHT)
    return Rule(source, pattern, key, version, weight)


def _compile(pattern: str, owner: str) -> re.Pattern[str]:
    if len(pattern) > MAX_PATTERN_LENGTH:
        raise SignatureError(f"{owner}: padrão acima de {MAX_PATTERN_LENGTH} caracteres")
    try:
        return re.compile(pattern, re.IGNORECASE)
    except re.error as error:
        raise SignatureError(f"{owner}: padrão inválido ({error})") from None


def _table(entry: object, label: str, allowed: frozenset[str]) -> dict[str, Any]:
    if not isinstance(entry, dict):
        raise SignatureError(f"{label} não é uma tabela")
    unknown = sorted(set(entry) - allowed)
    if unknown:
        raise SignatureError(f"{label}: campos desconhecidos {', '.join(unknown)}")
    return entry


def _text(table: dict[str, Any], field: str, owner: str) -> str:
    value = table.get(field)
    if not isinstance(value, str) or not value:
        raise SignatureError(f"{owner}: campo {field} obrigatório")
    return value


def _integer(table: dict[str, Any], field: str, owner: str, *, default: int, minimum: int, maximum: int) -> int:
    value = table.get(field, default)
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise SignatureError(f"{owner}: {field} deve ser inteiro entre {minimum} e {maximum}")
    return value
