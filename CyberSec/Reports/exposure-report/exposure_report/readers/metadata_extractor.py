from __future__ import annotations

from collections.abc import Mapping

from exposure_report.domain.assets import Asset, AssetKind
from exposure_report.domain.extraction import Extraction, ToolSection
from exposure_report.domain.findings import Finding, FindingCategory
from exposure_report.domain.severity import Severity, SeverityBasis, declared_severity
from exposure_report.readers.base import FormatReader
from exposure_report.readers.fields import child, integer, items, joined, mappings, text, texts

TOOL_ID = "recon.metadata_extractor"
TOOL_NAME = "ATROX Metadata Extractor"
DEFAULT_RECOMMENDATION = "Remova os metadados antes de publicar (exportação limpa ou ferramenta de remoção)."
RECOMMENDATIONS = {
    "gps": "Remova a localização (EXIF GPS e XMP) antes de publicar a imagem.",
    "revisions": "Aceite ou rejeite as revisões e salve uma cópia limpa antes de publicar.",
    "hidden_content": "Remova o conteúdo oculto e salve uma cópia limpa antes de publicar.",
    "comments": "Apague os comentários antes de publicar.",
    "internal_paths": "Remova caminhos internos (modelos e vínculos) antes de publicar.",
    "embedded_files": "Confira e remova arquivos incorporados que não devam ser publicados.",
}


def parse(document: Mapping[str, object], source: int, tool_name: str) -> Extraction:
    target = child(document, "target")
    label = text(target.get("path"))
    assets: list[Asset] = []
    findings: list[Finding] = []
    omitted = 0
    for entry in mappings(document.get("files")):
        path = text(entry.get("path"))
        entry_findings = mappings(entry.get("findings"))
        omitted += 1 if entry.get("details_omitted") is True else 0
        if text(entry.get("status")) != "analyzed" and not entry_findings:
            continue
        assets.append(Asset.of(AssetKind.DOCUMENT, path, _reveals(entry, entry_findings), source))
        findings.extend(_finding(path, item, source) for item in entry_findings)
    summary = child(document, "summary")
    counts = child(summary, "findings")
    status = text(document.get("status"))
    highlights = (
        f"Arquivos lidos: {text(summary.get('files_read'))} de {text(summary.get('files_planned'))}; "
        f"com metadados: {text(summary.get('files_with_metadata'))}",
        f"Achados declarados: {text(counts.get('high')) or '0'} alto(s), {text(counts.get('medium')) or '0'} "
        f"médio(s), {text(counts.get('low')) or '0'} baixo(s)",
    )
    notes = list(texts(document.get("observations"), 30))
    if omitted:
        notes.append(f"{omitted} arquivo(s) com detalhes omitidos pela ferramenta (limite de saída)")
    section = ToolSection(source, tool_name, label, status, highlights, tuple(notes))
    return Extraction(label, status, tuple(assets), tuple(findings), section)


def _reveals(entry: Mapping[str, object], findings: tuple[Mapping[str, object], ...]) -> str:
    titles = [text(item.get("title"), 80) for item in findings]
    gps = len(items(entry.get("gps")))
    counted = integer(entry.get("finding_count"))
    revealed = joined(titles, ", ") or (f"{counted} achado(s), detalhes omitidos" if counted else "nada sensível")
    return joined(
        [text(entry.get("type_label")), f"revela: {revealed}", f"{gps} posição(ões) GPS" if gps else ""],
        "; ",
    )


def _finding(path: str, item: Mapping[str, object], source: int) -> Finding:
    severity = declared_severity(text(item.get("severity")))
    kind = text(item.get("kind"))
    explanation = text(item.get("explanation"), 300)
    return Finding.of(
        severity or Severity.INFO,
        SeverityBasis.DECLARED if severity else SeverityBasis.MAPPED,
        FindingCategory.METADATA,
        asset=path,
        title=text(item.get("title")) or kind or "metadado",
        evidence=joined([text(item.get("evidence"), 400), explanation]),
        recommendation=RECOMMENDATIONS.get(kind, DEFAULT_RECOMMENDATION),
        source=source,
    )


READER = FormatReader(TOOL_ID, TOOL_NAME, parse)
