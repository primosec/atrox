from __future__ import annotations

import pytest

from atrox_recon.domain.errors import NetworkError, ProtocolError
from atrox_recon.domain.modules import ModuleStatus
from atrox_recon.domain.target import parse_target
from atrox_recon.infrastructure.http_probe import HttpHeaderProbe
from atrox_recon.modules.header_analysis import analyze_headers, detect_technologies
from atrox_recon.modules.http_headers import collect_headers, in_scope
from tests.fakes import FakeHttpProbe, http_response, make_context
from tests.http_fakes import ConnectionScript, FakeResponse

SECURE_HEADERS = (
    ("strict-transport-security", "max-age=31536000; includeSubDomains"),
    ("content-security-policy", "default-src 'self'; frame-ancestors 'none'"),
    ("x-content-type-options", "nosniff"),
    ("referrer-policy", "no-referrer"),
    ("permissions-policy", "camera=()"),
)


def codes(headers: tuple[tuple[str, str], ...], *, https: bool = True) -> set[str]:
    analysis = analyze_headers(http_response("https://example.com/", headers=headers), https=https)
    return {finding.code for finding in analysis.findings}


def test_hardened_response_has_no_findings() -> None:
    analysis = analyze_headers(http_response("https://example.com/", headers=SECURE_HEADERS), https=True)

    assert analysis.findings == ()
    assert analysis.missing == ()
    assert "x-frame-options" in analysis.present


def test_missing_headers_are_reported() -> None:
    found = codes(())

    assert {
        "http.missing.strict-transport-security",
        "http.missing.content-security-policy",
        "http.missing.x-content-type-options",
        "http.missing.x-frame-options",
        "http.missing.referrer-policy",
        "http.missing.permissions-policy",
    } == found


def test_hsts_is_not_expected_over_plain_http() -> None:
    assert "http.missing.strict-transport-security" not in codes((), https=False)


def test_weak_policies_and_disclosure() -> None:
    headers = (
        ("strict-transport-security", "max-age=300"),
        ("content-security-policy", "script-src 'self' 'unsafe-inline'"),
        ("x-content-type-options", "sniff"),
        ("server", "Apache/2.4.41 (Ubuntu)"),
        ("x-powered-by", "PHP/7.4.3"),
        ("access-control-allow-origin", "*"),
        ("access-control-allow-credentials", "true"),
    )

    found = codes(headers)

    assert {
        "http.hsts_short",
        "http.csp_unsafe",
        "http.nosniff",
        "http.server_version",
        "http.disclosure.x-powered-by",
        "http.cors_wildcard",
    } <= found


def test_cookie_flags() -> None:
    analysis = analyze_headers(
        http_response(
            "https://example.com/",
            headers=(
                ("set-cookie", "PHPSESSID=abc; path=/"),
                ("set-cookie", "seguro=1; Secure; HttpOnly; SameSite=Lax"),
            ),
        ),
        https=True,
    )

    cookie_findings = [finding for finding in analysis.findings if finding.code == "http.cookie_flags"]
    assert len(cookie_findings) == 1
    assert "PHPSESSID" in cookie_findings[0].message
    assert "PHP" in analysis.technologies


def test_detect_technologies() -> None:
    response = http_response(
        "https://example.com/",
        headers=(("server", "cloudflare"), ("cf-ray", "123"), ("set-cookie", "JSESSIONID=1")),
    )

    assert detect_technologies(response) == ("cloudflare", "Java (Servlet)")


def test_in_scope_rules() -> None:
    domain = parse_target("www.example.com")
    address = parse_target("192.0.2.10")

    assert in_scope("https://login.example.com/", domain)
    assert not in_scope("https://example.org/", domain)
    assert not in_scope("ftp://example.com/", domain)
    assert in_scope("https://192.0.2.10/x", address)
    assert not in_scope("https://192.0.2.11/", address)


def test_collect_headers_follows_redirect_to_https() -> None:
    probe = FakeHttpProbe(
        {
            "https://example.com/": http_response("https://example.com/", headers=SECURE_HEADERS),
            "http://example.com/": http_response("http://example.com/", 301, (("location", "https://example.com/"),)),
        }
    )

    with make_context() as context:
        outcome = collect_headers(context, probe, parse_target("example.com"))

    assert outcome.status is ModuleStatus.OK
    assert outcome.data is not None
    assert outcome.data.plain_http_redirects_to_https is True
    assert outcome.findings == ()
    assert probe.calls == ["https://example.com/", "http://example.com/", "https://example.com/"]


def test_collect_headers_does_not_follow_malformed_redirect() -> None:
    probe = FakeHttpProbe(
        {
            "https://example.com/": http_response("https://example.com/", 302, (("location", "http://["),)),
            "http://example.com/": http_response("http://example.com/", 200),
        }
    )

    with make_context() as context:
        outcome = collect_headers(context, probe, parse_target("example.com"))

    assert outcome.data is not None
    assert "destino inválido" in outcome.note


def test_collect_headers_does_not_follow_redirect_out_of_scope() -> None:
    probe = FakeHttpProbe(
        {
            "https://example.com/": http_response("https://example.com/", 302, (("location", "https://evil.test/"),)),
            "http://example.com/": http_response("http://example.com/", 200),
        }
    )

    with make_context() as context:
        outcome = collect_headers(context, probe, parse_target("example.com"))

    assert "evil.test" not in "".join(probe.calls)
    assert "fora do escopo" in outcome.note
    assert "http.no_redirect" in {finding.code for finding in outcome.findings}


def test_collect_headers_with_only_plain_http() -> None:
    probe = FakeHttpProbe(
        {
            "https://example.com/": NetworkError("recusado"),
            "http://example.com/": http_response("http://example.com/", 200),
        }
    )

    with make_context() as context:
        outcome = collect_headers(context, probe, parse_target("example.com"))

    assert outcome.status is ModuleStatus.PARTIAL
    assert "http.no_https" in {finding.code for finding in outcome.findings}


def test_collect_headers_fails_when_nothing_answers() -> None:
    probe = FakeHttpProbe({"https://example.com/": NetworkError("a"), "http://example.com/": NetworkError("b")})

    with make_context() as context:
        outcome = collect_headers(context, probe, parse_target("example.com"))

    assert outcome.status is ModuleStatus.FAILED
    assert len(outcome.errors) == 2


def test_collect_headers_uses_brackets_for_ipv6() -> None:
    url = "https://[2001:db8::1]/"
    plain = "http://[2001:db8::1]/"
    probe = FakeHttpProbe({url: http_response(url), plain: http_response(plain)})

    with make_context() as context:
        collect_headers(context, probe, parse_target("2001:db8::1"))

    assert probe.calls == [url, plain]


def test_probe_falls_back_to_get_and_sanitizes_headers() -> None:
    script = ConnectionScript(
        {
            ("https", "example.com", 443): [
                FakeResponse(status=405, reason="Method Not Allowed"),
                FakeResponse(headers=[("Server", "nginx\x1b[31m"), ("X-Teste", "v")], body=b"x" * 10),
            ]
        }
    )

    response = HttpHeaderProbe(user_agent="teste", max_body_bytes=4, connection_factory=script).fetch_headers(
        "https://example.com/", timeout=1
    )

    assert [connection.requests[0][0] for connection in script.connections] == ["HEAD", "GET"]
    assert response.method == "GET"
    assert response.header("server") == "nginx\\x1b[31m"
    assert all(connection.closed for connection in script.connections)


@pytest.mark.parametrize("url", ["ftp://example.com/", "https://user:x@example.com/", "javascript:alert(1)"])
def test_probe_rejects_unsupported_urls(url: str) -> None:
    with pytest.raises(ProtocolError):
        HttpHeaderProbe(user_agent="teste", max_body_bytes=0).fetch_headers(url, timeout=1)
