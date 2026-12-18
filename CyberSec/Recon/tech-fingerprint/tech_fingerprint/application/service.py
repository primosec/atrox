from __future__ import annotations

from collections.abc import Sequence

from tech_fingerprint.analysis.html_document import HtmlDocument, parse_html
from tech_fingerprint.analysis.matcher import identify, unidentified_declarations
from tech_fingerprint.application.options import FingerprintOptions
from tech_fingerprint.application.planner import build_plan
from tech_fingerprint.application.ports import Clock, PageFetcher
from tech_fingerprint.domain.errors import NetworkError
from tech_fingerprint.domain.result import FingerprintResult, PlannedRequest
from tech_fingerprint.domain.signatures import Technology
from tech_fingerprint.domain.target import WebTarget, parse_target


class FingerprintService:
    def __init__(self, fetcher: PageFetcher, technologies: Sequence[Technology], clock: Clock) -> None:
        self._fetcher = fetcher
        self._technologies = tuple(technologies)
        self._clock = clock

    @property
    def technologies(self) -> tuple[Technology, ...]:
        return self._technologies

    def plan(self, target: WebTarget | str, options: FingerprintOptions | None = None) -> tuple[PlannedRequest, ...]:
        return build_plan(_as_target(target), options or FingerprintOptions())

    def fingerprint(self, target: WebTarget | str, options: FingerprintOptions | None = None) -> FingerprintResult:
        resolved = _as_target(target)
        chosen = options or FingerprintOptions()
        plan = build_plan(resolved, chosen)
        started = self._clock.now()
        try:
            page = self._fetcher.fetch(resolved, chosen)
        except NetworkError as error:
            return FingerprintResult(
                resolved, started, self._clock.now(), plan, chosen.verify_tls, errors=(str(error),)
            )
        document = parse_html(page.body) if page.is_html else HtmlDocument()
        detections = identify(self._technologies, page, document)
        return FingerprintResult(
            resolved,
            started,
            self._clock.now(),
            plan,
            chosen.verify_tls,
            page=page,
            detections=detections,
            declarations=unidentified_declarations(page, document, detections),
        )


def _as_target(target: WebTarget | str) -> WebTarget:
    return target if isinstance(target, WebTarget) else parse_target(target)
