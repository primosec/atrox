from __future__ import annotations

from collections.abc import Callable

import pytest

from tech_fingerprint.application.options import FingerprintOptions
from tech_fingerprint.domain.errors import InvalidOptionError, NetworkError
from tech_fingerprint.domain.target import parse_target
from tests.fakes import FakeFetcher, build_service, make_page


def test_fingerprint_returns_detections_and_plan() -> None:
    fetcher = FakeFetcher(make_page(headers=[("Server", "nginx/1.25.3")]))
    service = build_service(fetcher)

    result = service.fingerprint("example.com")

    assert result.succeeded
    assert [detection.label for detection in result.detections] == ["nginx 1.25.3"]
    assert result.plan[0].destination == "https://example.com/"
    assert result.duration_seconds == pytest.approx(0.25)
    assert fetcher.calls[0][0] == parse_target("example.com")


def test_network_failure_becomes_result_error() -> None:
    service = build_service(FakeFetcher(error=NetworkError("Falha de comunicação com example.com: recusada")))

    result = service.fingerprint("example.com")

    assert not result.succeeded
    assert result.errors == ("Falha de comunicação com example.com: recusada",)
    assert result.detections == ()


def test_non_html_body_is_not_parsed_as_html() -> None:
    page = make_page(content_type="application/json", body='{"generator": "<meta name=generator content=WordPress>"}')

    result = build_service(FakeFetcher(page)).fingerprint("example.com")

    assert "WordPress" not in {detection.name for detection in result.detections}


def test_plan_does_not_fetch() -> None:
    fetcher = FakeFetcher()

    plan = build_service(fetcher).plan("http://example.com/", FingerprintOptions(max_redirects=0))

    assert fetcher.calls == []
    assert len(plan) == 1
    assert "TLS" not in plan[0].description


def test_plan_warns_when_tls_is_not_verified() -> None:
    plan = build_service().plan("example.com", FingerprintOptions(verify_tls=False))

    assert "certificado TLS NÃO validado" in plan[0].description
    assert plan[1].destination == "mesmo site (example.com)"


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (lambda: FingerprintOptions(timeout=0.5), "tempo máximo"),
        (lambda: FingerprintOptions(max_bytes=8 * 1_024), "tamanho máximo do corpo"),
        (lambda: FingerprintOptions(max_bytes=20_000), "múltiplo de 1 KiB"),
        (lambda: FingerprintOptions(max_redirects=6), "redirecionamentos"),
    ],
)
def test_options_are_validated(build: Callable[[], FingerprintOptions], message: str) -> None:
    with pytest.raises(InvalidOptionError, match=message):
        build()
