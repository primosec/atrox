from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from exposure_report.domain.findings import Finding


def merge_findings(findings: Iterable[Finding], max_findings: int) -> tuple[tuple[Finding, ...], int]:
    merged: dict[tuple[str, str, str, str], Finding] = {}
    omitted = 0
    for finding in findings:
        existing = merged.get(finding.key)
        if existing is not None:
            merged[finding.key] = _combine(existing, finding)
            continue
        if len(merged) >= max_findings:
            omitted += 1
            continue
        merged[finding.key] = finding
    return tuple(sorted(merged.values(), key=Finding.sort_key)), omitted


def _combine(existing: Finding, other: Finding) -> Finding:
    sources = tuple(sorted(set(existing.sources) | set(other.sources)))
    stronger = other if other.severity.rank > existing.severity.rank else existing
    return replace(stronger, sources=sources)
