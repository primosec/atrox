from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from exposure_report.domain.assets import ORDERED_KINDS, Asset, AssetKind

MAX_DETAILS_PER_ASSET = 3


@dataclass(frozen=True, slots=True)
class InventoryEntry:
    kind: AssetKind
    value: str
    details: tuple[str, ...]
    sources: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Inventory:
    entries: tuple[InventoryEntry, ...]
    omitted: int = 0

    def of_kind(self, kind: AssetKind) -> tuple[InventoryEntry, ...]:
        return tuple(entry for entry in self.entries if entry.kind is kind)

    def counts(self) -> dict[AssetKind, int]:
        return {kind: len(self.of_kind(kind)) for kind in ORDERED_KINDS}


class InventoryBuilder:
    def __init__(self, max_entries: int) -> None:
        self._max_entries = max_entries
        self._values: dict[tuple[AssetKind, str], str] = {}
        self._details: dict[tuple[AssetKind, str], list[str]] = {}
        self._sources: dict[tuple[AssetKind, str], list[int]] = {}
        self._omitted = 0

    def add_all(self, assets: Iterable[Asset]) -> None:
        for asset in assets:
            self.add(asset)

    def add(self, asset: Asset) -> None:
        if not asset.value:
            return
        key = asset.key
        if key not in self._values:
            if len(self._values) >= self._max_entries:
                self._omitted += 1
                return
            self._values[key] = asset.value
            self._details[key] = []
            self._sources[key] = []
        details = self._details[key]
        if asset.detail and asset.detail not in details and len(details) < MAX_DETAILS_PER_ASSET:
            details.append(asset.detail)
        if asset.source not in self._sources[key]:
            self._sources[key].append(asset.source)

    def build(self) -> Inventory:
        order = {kind: position for position, kind in enumerate(ORDERED_KINDS)}
        entries = [
            InventoryEntry(key[0], value, tuple(self._details[key]), tuple(sorted(self._sources[key])))
            for key, value in self._values.items()
        ]
        entries.sort(key=lambda entry: (order[entry.kind], entry.value.lower()))
        return Inventory(tuple(entries), self._omitted)
