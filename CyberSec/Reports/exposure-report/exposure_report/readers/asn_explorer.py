from __future__ import annotations

from collections.abc import Mapping

from exposure_report.domain.assets import Asset, AssetKind
from exposure_report.domain.extraction import Extraction, ToolSection
from exposure_report.readers.base import FormatReader
from exposure_report.readers.fields import child, flag, integer, joined, mappings, text, texts

TOOL_ID = "recon.asn_explorer"
TOOL_NAME = "ATROX ASN Explorer"
MAX_PREFIXES = 2_000


def parse(document: Mapping[str, object], source: int, tool_name: str) -> Extraction:
    target = child(document, "target")
    label = text(target.get("value"))
    number = integer(document.get("asn"))
    registry = child(document, "registry")
    routing = child(document, "routing")
    prefixes = child(document, "prefixes")
    neighbours = child(document, "neighbours")
    assets: list[Asset] = []
    if number is not None:
        assets.append(Asset.of(AssetKind.ASN, f"AS{number}", _asn_detail(registry, routing), source))
    assets.extend(
        Asset.of(AssetKind.PREFIX, text(entry.get("prefix")), _prefix_detail(entry, number), source)
        for entry in mappings(prefixes.get("listed"), MAX_PREFIXES)
    )
    origin = child(document, "origin")
    if text(origin.get("address")):
        assets.append(
            Asset.of(AssetKind.ADDRESS, text(origin.get("address")), "endereço consultado no ASN Explorer", source)
        )
    status = text(document.get("status"))
    highlights = [
        line
        for line in (
            _registry_line(registry),
            _prefix_line(prefixes),
            f"Vizinhos observados: {text(neighbours.get('total'))}" if neighbours else "",
        )
        if line
    ]
    notes = [
        *(
            joined([text(entry.get("section")), text(entry.get("message"))], ": ")
            for entry in mappings(document.get("errors"), 30)
        ),
        *texts(document.get("notes"), 30),
    ]
    section = ToolSection(source, tool_name, label, status, tuple(highlights), tuple(notes))
    return Extraction(label, status, tuple(assets), (), section)


def _asn_detail(registry: Mapping[str, object], routing: Mapping[str, object]) -> str:
    announced = flag(routing.get("announced"))
    owner = text(registry.get("organization")) or text(registry.get("name")) or text(routing.get("holder"))
    return joined(
        [
            owner,
            text(registry.get("country")),
            text(registry.get("registry")),
            "" if announced is None else ("anunciado no BGP" if announced else "sem anúncio BGP visível"),
            f"abuso: {joined(list(texts(registry.get('abuse_emails'), 3)), ', ')}"
            if registry.get("abuse_emails")
            else "",
        ],
        ", ",
    )


def _prefix_detail(entry: Mapping[str, object], number: int | None) -> str:
    origin = f"anunciado por AS{number}" if number is not None else "prefixo do ASN"
    active = flag(entry.get("active"))
    state = "" if active is None else ("ativo na janela" if active else "retirado na janela")
    return joined([origin, state], ", ")


def _registry_line(registry: Mapping[str, object]) -> str:
    if not registry:
        return ""
    names = [text(registry.get(key)) for key in ("name", "organization", "registry")]
    return f"Registro: {joined(names, ', ')}"


def _prefix_line(prefixes: Mapping[str, object]) -> str:
    if not prefixes:
        return ""
    return (
        f"Prefixos: {text(prefixes.get('total'))} no total ({text(prefixes.get('ipv4'))} IPv4, "
        f"{text(prefixes.get('ipv6'))} IPv6), {text(prefixes.get('withdrawn'))} retirado(s)"
    )


READER = FormatReader(TOOL_ID, TOOL_NAME, parse)
