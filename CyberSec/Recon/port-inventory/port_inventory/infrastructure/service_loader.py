from __future__ import annotations

import tomllib
from pathlib import Path

from port_inventory.domain.errors import ServiceCatalogError
from port_inventory.domain.ports import MAX_PORT
from port_inventory.domain.services import ServiceCatalog, ServiceGroup, ServiceInfo

SERVICES_FILE = Path(__file__).resolve().parent.parent / "data" / "services.toml"
KNOWN_FIELDS = frozenset({"port", "name", "group", "attention"})
GROUPS = {group.value: group for group in ServiceGroup}
MAX_TEXT_LENGTH = 120


def load_services(path: Path = SERVICES_FILE) -> ServiceCatalog:
    try:
        with path.open("rb") as stream:
            document = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ServiceCatalogError(f"Catálogo de serviços ilegível: {error}") from None
    entries = document.get("services")
    if set(document) != {"services"} or not isinstance(entries, list) or not entries:
        raise ServiceCatalogError("Catálogo de serviços sem a lista [[services]]")
    return ServiceCatalog([_service(entry) for entry in entries])


def _service(entry: object) -> ServiceInfo:
    if not isinstance(entry, dict) or not set(entry) <= KNOWN_FIELDS:
        raise ServiceCatalogError("Serviço com campos desconhecidos no catálogo")
    port, name, group = entry.get("port"), entry.get("name"), entry.get("group")
    attention = entry.get("attention", "")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= MAX_PORT:
        raise ServiceCatalogError(f"Porta inválida no catálogo de serviços: {port!r}")
    if not _is_text(name) or not name or not _is_text(attention):
        raise ServiceCatalogError(f"Texto inválido na porta {port} do catálogo de serviços")
    if not isinstance(group, str) or group not in GROUPS:
        raise ServiceCatalogError(f"Grupo desconhecido na porta {port} do catálogo de serviços")
    return ServiceInfo(port, str(name), GROUPS[group], str(attention))


def _is_text(value: object) -> bool:
    return isinstance(value, str) and value.isprintable() and len(value) <= MAX_TEXT_LENGTH
