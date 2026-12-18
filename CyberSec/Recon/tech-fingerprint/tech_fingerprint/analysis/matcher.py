from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from tech_fingerprint.analysis.html_document import HtmlDocument
from tech_fingerprint.domain.detection import Detection, Evidence
from tech_fingerprint.domain.page import Page
from tech_fingerprint.domain.signatures import EvidenceSource, Rule, Technology
from tech_fingerprint.domain.text import printable

MAX_CONFIDENCE = 100
EVIDENCE_LENGTH = 160
VERSION_LENGTH = 40
BODY_KEY = "corpo"
DECLARATION_SOURCES: tuple[tuple[EvidenceSource, str], ...] = (
    (EvidenceSource.HEADER, "server"),
    (EvidenceSource.HEADER, "x-powered-by"),
    (EvidenceSource.HEADER, "x-generator"),
    (EvidenceSource.HEADER, "x-aspnet-version"),
    (EvidenceSource.HEADER, "x-aspnetmvc-version"),
    (EvidenceSource.META, "generator"),
)


def identify(technologies: Sequence[Technology], page: Page, document: HtmlDocument) -> tuple[Detection, ...]:
    catalog = {technology.name: technology for technology in technologies}
    direct = {
        detection.name: detection
        for detection in (_detect(technology, page, document) for technology in technologies)
        if detection is not None
    }
    detections = [*direct.values(), *_implied(direct, catalog)]
    return tuple(sorted(detections, key=lambda detection: (detection.category.order, detection.name.lower())))


def unidentified_declarations(
    page: Page, document: HtmlDocument, detections: Sequence[Detection]
) -> tuple[Evidence, ...]:
    explained = {(evidence.source, evidence.key) for detection in detections for evidence in detection.evidence}
    declarations: list[Evidence] = []
    for source, key in DECLARATION_SOURCES:
        if (source, key) in explained:
            continue
        values = page.header_values(key) if source is EvidenceSource.HEADER else document.meta_values(key)
        declarations.extend(Evidence(source, key, printable(value, EVIDENCE_LENGTH)) for value in values if value)
    return tuple(declarations)


def _detect(technology: Technology, page: Page, document: HtmlDocument) -> Detection | None:
    evidence: list[Evidence] = []
    confidence = 0
    version = ""
    version_source: EvidenceSource | None = None
    for rule in technology.rules:
        for key, value in _candidates(rule, page, document):
            match = rule.pattern.search(value)
            if match is None:
                continue
            captured = match.group(rule.version_group) if rule.version_group else None
            if captured and not version:
                version = printable(captured, VERSION_LENGTH)
                version_source = rule.source
            observed = match.group(0) if rule.source is EvidenceSource.HTML else value
            item = Evidence(rule.source, key, printable(observed, EVIDENCE_LENGTH))
            if item not in evidence:
                evidence.append(item)
                confidence += rule.weight
            break
    if not evidence:
        return None
    return Detection(
        technology.name,
        technology.category,
        min(confidence, MAX_CONFIDENCE),
        version,
        version_source,
        tuple(evidence),
    )


def _candidates(rule: Rule, page: Page, document: HtmlDocument) -> Iterable[tuple[str, str]]:
    match rule.source:
        case EvidenceSource.HEADER:
            return ((rule.key, value) for value in page.header_values(rule.key))
        case EvidenceSource.COOKIE:
            return (("", name) for name in page.cookie_names)
        case EvidenceSource.META:
            return ((rule.key, value) for value in document.meta_values(rule.key))
        case EvidenceSource.SCRIPT:
            return (("", source) for source in document.scripts)
        case EvidenceSource.LINK:
            return (("", reference) for reference in document.links)
        case EvidenceSource.HTML:
            return ((BODY_KEY, page.body),) if page.body else ()


def _implied(direct: Mapping[str, Detection], catalog: Mapping[str, Technology]) -> list[Detection]:
    parents: dict[str, list[str]] = {}
    confidence: dict[str, int] = {}
    pending = list(direct)
    seen = set(direct)
    while pending:
        name = pending.pop()
        source_confidence = direct[name].confidence if name in direct else confidence[name]
        for child in catalog[name].implies:
            if child in direct:
                continue
            parents.setdefault(child, []).append(name)
            confidence[child] = max(confidence.get(child, 0), source_confidence)
            if child not in seen:
                seen.add(child)
                pending.append(child)
    return [
        Detection(name, catalog[name].category, confidence[name], implied_by=tuple(sorted(parents[name])))
        for name in parents
    ]
