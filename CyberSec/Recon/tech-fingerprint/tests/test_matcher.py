from __future__ import annotations

import pytest

from tech_fingerprint.analysis.html_document import parse_html
from tech_fingerprint.analysis.matcher import identify, unidentified_declarations
from tech_fingerprint.domain.detection import Detection
from tech_fingerprint.domain.page import Page
from tech_fingerprint.domain.signatures import Category, EvidenceSource, Technology
from tech_fingerprint.infrastructure.signature_loader import load_technologies
from tests.fakes import make_page

WORDPRESS_PAGE = """<!doctype html><html><head>
<meta name="generator" content="WordPress 6.4.2">
<link rel="https://api.w.org/" href="https://loja.example/wp-json/">
<link rel="stylesheet" href="https://loja.example/wp-content/plugins/woocommerce/assets/css/woocommerce.css">
<script src="https://loja.example/wp-includes/js/jquery/jquery.min.js?ver=3.7.1"></script>
<script src="https://www.googletagmanager.com/gtag/js?id=G-TESTE"></script>
<link href="https://fonts.googleapis.com/css2?family=Inter" rel="stylesheet">
</head><body></body></html>"""

NEXT_PAGE = """<html><head><script src="/_next/static/chunks/main-abc.js"></script></head>
<body><div id="__next"></div><script id="__NEXT_DATA__" type="application/json">{}</script></body></html>"""


@pytest.fixture(scope="module")
def catalog() -> tuple[Technology, ...]:
    return load_technologies()


def _detect(catalog: tuple[Technology, ...], page: Page) -> dict[str, Detection]:
    return {detection.name: detection for detection in identify(catalog, page, parse_html(page.body))}


def test_wordpress_stack_with_implications(catalog: tuple[Technology, ...]) -> None:
    page = make_page(
        headers=[("Server", "nginx/1.25.3"), ("X-Powered-By", "PHP/8.2.12"), ("Set-Cookie", "PHPSESSID=abc; path=/")],
        body=WORDPRESS_PAGE,
    )

    found = _detect(catalog, page)

    assert found["WordPress"].version == "6.4.2"
    assert found["WordPress"].version_source is EvidenceSource.META
    assert found["WordPress"].confidence == 100
    assert found["nginx"].version == "1.25.3"
    assert found["PHP"].version == "8.2.12"
    assert not found["PHP"].implied
    assert {"WooCommerce", "jQuery", "Google Analytics", "Google Fonts"} <= set(found)
    assert found["jQuery"].version == "3.7.1"


def test_cdn_versions_in_script_names(catalog: tuple[Technology, ...]) -> None:
    body = (
        '<script src="https://code.jquery.com/jquery-3.6.0.min.js"></script>'
        '<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/js/bootstrap.bundle.min.js"></script>'
        '<script src="/js/jquery-ui-1.13.2.custom.min.js"></script>'
    )

    found = _detect(catalog, make_page(body=body))

    assert found["jQuery"].version == "3.6.0"
    assert found["Bootstrap"].version == "5.3.2"
    assert found["jQuery UI"].version == "1.13.2"


def test_next_js_implies_react(catalog: tuple[Technology, ...]) -> None:
    found = _detect(catalog, make_page(headers=[("X-Powered-By", "Next.js")], body=NEXT_PAGE))

    assert found["Next.js"].confidence == 100
    assert len(found["Next.js"].evidence) == 3
    assert found["React"].implied
    assert found["React"].implied_by == ("Next.js",)


def test_implication_chain_is_followed(catalog: tuple[Technology, ...]) -> None:
    found = _detect(catalog, make_page(headers=[("Server", "openresty/1.21.4.1")]))

    assert found["OpenResty"].version == "1.21.4.1"
    assert found["nginx"].implied_by == ("OpenResty",)


def test_cloudflare_by_headers_and_cookies(catalog: tuple[Technology, ...]) -> None:
    page = make_page(
        headers=[("Server", "cloudflare"), ("CF-RAY", "8a1b2c3d4e5f-GRU"), ("Set-Cookie", "__cf_bm=x; HttpOnly")]
    )

    cloudflare = _detect(catalog, page)["Cloudflare"]

    assert cloudflare.category is Category.CDN
    assert [evidence.source for evidence in cloudflare.evidence] == [
        EvidenceSource.HEADER,
        EvidenceSource.HEADER,
        EvidenceSource.COOKIE,
    ]
    assert [evidence.describe for evidence in cloudflare.evidence] == [
        "cabeçalho server: cloudflare",
        "cabeçalho cf-ray: 8a1b2c3d4e5f-GRU",
        "cookie: __cf_bm",
    ]


def test_same_item_matched_by_several_rules_counts_once(catalog: tuple[Technology, ...]) -> None:
    body = '<html><script src="/wp-includes/js/jquery/jquery.min.js?ver=3.7.1"></script></html>'

    jquery = _detect(catalog, make_page(body=body))["jQuery"]

    assert jquery.version == "3.7.1"
    assert [evidence.value for evidence in jquery.evidence] == ["/wp-includes/js/jquery/jquery.min.js?ver=3.7.1"]


def test_body_evidence_shows_only_the_matching_excerpt(catalog: tuple[Technology, ...]) -> None:
    body = "<html><body>" + "x" * 5000 + '<script id="__NEXT_DATA__" type="application/json">{}</script></body></html>'

    nextjs = _detect(catalog, make_page(body=body))["Next.js"]

    assert [evidence.value for evidence in nextjs.evidence] == ['id="__NEXT_DATA__"']


def test_apache_is_not_confused_with_tomcat(catalog: tuple[Technology, ...]) -> None:
    tomcat = _detect(catalog, make_page(headers=[("Server", "Apache-Coyote/1.1")]))
    apache = _detect(catalog, make_page(headers=[("Server", "Apache/2.4.58 (Ubuntu)")]))

    assert "Apache HTTP Server" not in tomcat
    assert tomcat["Java"].implied_by == ("Apache Tomcat",)
    assert apache["Apache HTTP Server"].version == "2.4.58"


def test_weak_evidence_has_medium_confidence(catalog: tuple[Technology, ...]) -> None:
    found = _detect(catalog, make_page(headers=[("Set-Cookie", "csrftoken=abc")]))

    assert found["Django"].confidence == 50
    assert found["Django"].confidence_label == "média"


def test_detections_are_sorted_by_category(catalog: tuple[Technology, ...]) -> None:
    page = make_page(headers=[("Server", "nginx"), ("X-Powered-By", "PHP/8.1")], body=WORDPRESS_PAGE)

    categories = [detection.category.order for detection in identify(catalog, page, parse_html(page.body))]

    assert categories == sorted(categories)


def test_empty_page_detects_nothing(catalog: tuple[Technology, ...]) -> None:
    assert identify(catalog, make_page(), parse_html("")) == ()


def test_unidentified_declarations_keep_unknown_values(catalog: tuple[Technology, ...]) -> None:
    page = make_page(
        headers=[("Server", "MeuServidor/3.1"), ("X-Powered-By", "PHP/8.2"), ("X-Generator", "CMS Interno 2")],
        body='<meta name="generator" content="Gerador Caseiro 1.0">',
    )
    document = parse_html(page.body)
    detections = identify(catalog, page, document)

    declarations = [evidence.describe for evidence in unidentified_declarations(page, document, detections)]

    assert declarations == [
        "cabeçalho server: MeuServidor/3.1",
        "cabeçalho x-generator: CMS Interno 2",
        "meta tag generator: Gerador Caseiro 1.0",
    ]


def test_evidence_and_versions_are_sanitized(catalog: tuple[Technology, ...]) -> None:
    page = make_page(headers=[("Server", "nginx/1.2\x1b[31m")])

    nginx = _detect(catalog, page)["nginx"]

    assert "\x1b" not in nginx.evidence[0].value
    assert nginx.version == "1.2"


def test_python_development_server_is_recognized(catalog: tuple[Technology, ...]) -> None:
    found = _detect(catalog, make_page(headers=[("Server", "SimpleHTTP/0.6 Python/3.12.1")]))

    assert found["Python http.server"].version == "3.12.1"
    assert found["Python"].implied_by == ("Python http.server",)


def test_cms_is_listed_before_infrastructure(catalog: tuple[Technology, ...]) -> None:
    page = make_page(headers=[("Server", "nginx")], body=WORDPRESS_PAGE)

    names = [detection.name for detection in identify(catalog, page, parse_html(page.body))]

    assert names.index("WordPress") < names.index("nginx") < names.index("PHP")
