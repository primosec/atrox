from __future__ import annotations

import pytest

from url_collector.domain.extraction import clean_candidate, extract_candidates


def test_urls_are_found_in_free_text_and_html() -> None:
    text = (
        "Veja https://example.com/a, e também (https://example.com/b).\n"
        '<a href="https://example.com/c?x=1&amp;y=2">c</a>\n'
        "<img src='http://example.com/d.png'>\n"
        '{"url": "https:\\/\\/example.com\\/e"}\n'
        "ftp://example.com/f e mailto:alguem@example.com\n"
    )

    found = extract_candidates(text, 100)

    assert found.candidates == (
        "https://example.com/a",
        "https://example.com/b",
        "https://example.com/c?x=1&y=2",
        "http://example.com/d.png",
        "https://example.com/e",
        "ftp://example.com/f",
    )
    assert not found.truncated


def test_candidate_limit_is_reported() -> None:
    found = extract_candidates("https://a.example/ " * 10, 3)

    assert len(found.candidates) == 3
    assert found.truncated


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://example.com/wiki/Foo_(bar)", "https://example.com/wiki/Foo_(bar)"),
        ("https://example.com/x).", "https://example.com/x"),
        ("https://example.com/x];", "https://example.com/x"),
        ("https://[2001:db8::1]/x", "https://[2001:db8::1]/x"),
        ("https://example.com/&quot;onload", "https://example.com/"),
        ("https://example.com/!?", "https://example.com/"),
    ],
)
def test_candidate_cleanup(raw: str, expected: str) -> None:
    assert clean_candidate(raw) == expected


def test_scheme_must_start_at_a_boundary() -> None:
    assert extract_candidates("xhttps://example.com/", 10).candidates == ("xhttps://example.com/",)
    assert extract_candidates("abc.https://example.com/", 10).candidates == ("abc.https://example.com/",)
