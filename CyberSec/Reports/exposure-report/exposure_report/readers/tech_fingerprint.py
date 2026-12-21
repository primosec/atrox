from __future__ import annotations

from collections.abc import Mapping

from exposure_report.domain.assets import Asset, AssetKind
from exposure_report.domain.extraction import Extraction, ToolSection
from exposure_report.domain.findings import Finding, FindingCategory
from exposure_report.domain.severity import Severity, SeverityBasis
from exposure_report.readers.base import FormatReader
from exposure_report.readers.fields import child, integer, joined, mapping, mappings, text, texts
from exposure_report.readers.web import host_of, is_plain_http

TOOL_ID = "recon.tech_fingerprint"
TOOL_NAME = "ATROX Tech Fingerprint"
VERSION_RECOMMENDATION = "Avalie ocultar a versão em cabeçalhos e páginas e mantenha a tecnologia atualizada."
PLAIN_HTTP_RECOMMENDATION = "Confira se o site oferece HTTPS e se o HTTP redireciona para ele."
NO_TLS_CHECK = "análise feita com --tls-no-verify: o certificado não foi validado"


def parse(document: Mapping[str, object], source: int, tool_name: str) -> Extraction:
    target = text(document.get("target"))
    response = child(document, "response")
    final_url = text(response.get("final_url")) or target
    assets: list[Asset] = []
    host = host_of(final_url)
    if host:
        assets.append(Asset.of(AssetKind.DOMAIN, host, "site analisado pelo Tech Fingerprint", source))
    if response:
        detail = joined([f"HTTP {text(response.get('status'))}", text(response.get("content_type"))], ", ")
        assets.append(Asset.of(AssetKind.URL, final_url, detail, source))
    technologies = mappings(document.get("technologies"))
    assets.extend(_technology(entry, source) for entry in technologies)
    assets.extend(
        Asset.of(
            AssetKind.TECHNOLOGY,
            f"{text(entry.get('key'))}: {text(entry.get('value'))}",
            "declaração do servidor sem assinatura",
            source,
        )
        for entry in mappings(document.get("unidentified_declarations"))
    )
    findings = [_version_finding(entry, final_url, source) for entry in technologies if text(entry.get("version"))]
    if response and is_plain_http(final_url):
        findings.append(
            Finding.of(
                Severity.LOW,
                SeverityBasis.MAPPED,
                FindingCategory.WEB,
                asset=final_url,
                title="Página final servida em HTTP, sem TLS",
                evidence=f"URL final {final_url}",
                recommendation=PLAIN_HTTP_RECOMMENDATION,
                source=source,
            )
        )
    status = text(document.get("status"))
    notes = [*texts(document.get("errors"), 30), *texts(response.get("notes"), 30)]
    if document.get("tls_verification") is False:
        notes.append(NO_TLS_CHECK)
    highlights = [f"{len(technologies)} tecnologia(s) identificada(s)"]
    if response:
        highlights.append(f"Resposta HTTP {text(response.get('status'))} de {final_url}")
    section = ToolSection(source, tool_name, target, status, tuple(highlights), tuple(notes))
    return Extraction(target, status, tuple(assets), tuple(findings), section)


def _technology(entry: Mapping[str, object], source: int) -> Asset:
    name = joined([text(entry.get("name")), text(entry.get("version"))], " ")
    confidence = integer(entry.get("confidence"))
    implied = texts(entry.get("implied_by"), 10)
    detail = joined(
        [
            text(entry.get("category_label")),
            f"confiança {confidence}%" if confidence is not None else "",
            f"inferida de {joined(list(implied), ', ')}" if implied else "",
        ],
        ", ",
    )
    return Asset.of(AssetKind.TECHNOLOGY, name, detail, source)


def _version_finding(entry: Mapping[str, object], url: str, source: int) -> Finding:
    name = text(entry.get("name"))
    version = text(entry.get("version"))
    where = text(entry.get("version_source"))
    evidence = joined(
        [
            f"{name} {version}",
            f"versão vista em {where}" if where else "",
            joined([text(mapping(item).get("value"), 120) for item in mappings(entry.get("evidence"), 3)], ", "),
        ]
    )
    return Finding.of(
        Severity.LOW,
        SeverityBasis.MAPPED,
        FindingCategory.TECHNOLOGY,
        asset=url,
        title=f"Versão de tecnologia exposta: {name} {version}",
        evidence=evidence,
        recommendation=VERSION_RECOMMENDATION,
        source=source,
    )


READER = FormatReader(TOOL_ID, TOOL_NAME, parse)
