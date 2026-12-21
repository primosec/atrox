from __future__ import annotations

import tomllib
from pathlib import Path

from network_mapper.domain.errors import VendorCatalogError
from network_mapper.domain.hardware import DeviceKind, Vendor, VendorCatalog

VENDORS_FILE = Path(__file__).resolve().parent.parent / "data" / "vendors.toml"
KNOWN_FIELDS = frozenset({"prefix", "name", "kind"})
KINDS = {kind.value: kind for kind in DeviceKind}
MAX_NAME_LENGTH = 60


def load_vendors(path: Path = VENDORS_FILE) -> VendorCatalog:
    try:
        with path.open("rb") as stream:
            document = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise VendorCatalogError(f"Tabela de fabricantes ilegível: {error}") from None
    entries = document.get("vendors")
    if set(document) != {"vendors"} or not isinstance(entries, list) or not entries:
        raise VendorCatalogError("Tabela de fabricantes sem a lista [[vendors]]")
    return VendorCatalog([_vendor(entry) for entry in entries])


def _vendor(entry: object) -> Vendor:
    if not isinstance(entry, dict) or set(entry) != KNOWN_FIELDS:
        raise VendorCatalogError("Fabricante com campos ausentes ou desconhecidos na tabela")
    prefix, name, kind = entry["prefix"], entry["name"], entry["kind"]
    if not isinstance(prefix, str) or prefix != prefix.lower():
        raise VendorCatalogError(f"Prefixo inválido na tabela de fabricantes: {prefix!r}")
    if not isinstance(name, str) or not name or not name.isprintable() or len(name) > MAX_NAME_LENGTH:
        raise VendorCatalogError(f"Nome inválido no prefixo {prefix} da tabela de fabricantes")
    if not isinstance(kind, str) or kind not in KINDS:
        raise VendorCatalogError(f"Tipo desconhecido no prefixo {prefix} da tabela de fabricantes")
    return Vendor(prefix, name, KINDS[kind])
