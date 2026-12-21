from __future__ import annotations

from collections.abc import Mapping

from exposure_report.application.contracts import ToolReader
from exposure_report.readers import (
    asn_explorer,
    atrox_recon,
    metadata_extractor,
    network_mapper,
    port_inventory,
    tech_fingerprint,
    url_collector,
)

READERS: tuple[ToolReader, ...] = (
    atrox_recon.READER,
    tech_fingerprint.READER,
    asn_explorer.READER,
    port_inventory.READER,
    network_mapper.READER,
    url_collector.READER,
    metadata_extractor.READER,
)


def default_readers() -> Mapping[str, ToolReader]:
    return {reader.tool_id: reader for reader in READERS}
