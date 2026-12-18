from __future__ import annotations

from tech_fingerprint.analysis.html_document import MAX_ELEMENTS, parse_html


def test_collects_meta_scripts_links_and_title() -> None:
    document = parse_html(
        """<!doctype html><html><head>
        <title>  Loja   Exemplo </title>
        <meta name="Generator" content="WordPress 6.4.2">
        <meta property="og:site_name" content="Exemplo">
        <meta charset="utf-8">
        <link rel="stylesheet" href="/wp-content/themes/x/style.css">
        <script src="https://code.jquery.com/jquery-3.7.1.min.js"></script>
        <script>var inline = 1;</script>
        </head><body></body></html>"""
    )

    assert document.title == "Loja Exemplo"
    assert document.meta_values("generator") == ("WordPress 6.4.2",)
    assert document.meta_values("og:site_name") == ("Exemplo",)
    assert document.scripts == ("https://code.jquery.com/jquery-3.7.1.min.js",)
    assert document.links == ("/wp-content/themes/x/style.css",)


def test_malformed_html_does_not_raise() -> None:
    document = parse_html('<html><head><meta name="generator" content="X"<script src=a.js><title>t</head>')

    assert isinstance(document.title, str)


def test_element_count_is_limited() -> None:
    body = "".join(f'<script src="/s{index}.js"></script>' for index in range(MAX_ELEMENTS + 50))

    assert len(parse_html(body).scripts) == MAX_ELEMENTS


def test_attribute_values_are_truncated() -> None:
    document = parse_html(f'<script src="/{"a" * 10_000}.js"></script>')

    assert len(document.scripts[0]) == 2_048
