from __future__ import annotations

import re
from pathlib import Path

import pytest

from exposure_report.application.options import ReportOptions
from exposure_report.rendering.markdown_escape import markdown_text
from exposure_report.rendering.markdown_report import render_markdown
from tests import samples
from tests.fakes import build_service

UNESCAPED_SYNTAX = re.compile(r"(?<!\\)[\[\]`*_|#~$]")
HOSTILE_VALUES = (
    "<script>alert(1)</script>",
    "[clique](https://evil.example/x)",
    "![imagem](http://evil.example/p.png)",
    "<https://evil.example>",
    "`código` **negrito** _itálico_ ~~riscado~~ $x$",
    "coluna | quebrada | tabela",
    "# título falso",
    "- item falso",
    "1. lista falsa",
    "www.evil.example e contato@evil.example",
    "\x1b[31mvermelho\x1b[0m\r\nlinha nova\u202eoculto",
    "&lt;img&gt; e &#60;b&#62;",
    "\\[escapado\\]",
)


@pytest.mark.parametrize("value", HOSTILE_VALUES)
def test_untrusted_text_never_becomes_markup(value: str) -> None:
    escaped = markdown_text(value)

    assert "<" not in escaped
    assert ">" not in escaped
    assert "://" not in escaped
    assert "www." not in escaped
    assert "@" not in escaped.replace(r"\[@\]", "")
    assert "\n" not in escaped
    assert "\r" not in escaped
    assert "\x1b" not in escaped
    assert "\u202e" not in escaped
    assert not UNESCAPED_SYNTAX.search(escaped.replace("\\\\", ""))
    assert not escaped.startswith(("-", "#", "1."))
    assert not re.search(r"&(?!amp;|lt;|gt;)", escaped)


def test_masked_values_stay_masked() -> None:
    assert markdown_text("token=***") == r"token=\*\*\*"
    assert markdown_text("senha=[REDACTED]") == r"senha=\[REDACTED\]"


def test_defang_keeps_numbers_and_versions_readable() -> None:
    assert markdown_text("Firmware 1.0.2 em 104.20.23.154") == "Firmware 1.0.2 em 104.20.23.154"
    assert markdown_text("https://example.com/a") == r"https\[:\]//example\[.\]com/a"


def test_hostile_values_inside_the_rendered_report(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")
    report = build_service().build(ReportOptions(input_dir=folder, title="Cliente <b>X</b> [link](http://a.b)"))

    markdown = render_markdown(report)

    assert "<img" not in markdown
    assert "<b>" not in markdown
    assert not re.search(r"(?<!\\)\]\(", markdown)
    assert "![" not in markdown
    assert "http://evil" not in markdown
    assert "https://evil" not in markdown
    assert "&lt;img src=x onerror=alert(1)&gt;" in markdown
    assert r"senha=\[REDACTED\] token=\*\*\*" in markdown
    assert markdown.startswith("# Cliente &lt;b&gt;X&lt;/b&gt; \\[link\\](http\\[:\\]//a\\[.\\]b)\n")
    for block in _tables(markdown):
        assert len({_cells(line) for line in block}) == 1, block[0]


def _cells(line: str) -> int:
    return len(re.findall(r"(?<!\\)\|", line.replace("\\\\", "")))


def _tables(markdown: str) -> list[list[str]]:
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in [*markdown.splitlines(), ""]:
        if line.startswith("|"):
            current.append(line)
        elif current:
            blocks.append(current)
            current = []
    return blocks
