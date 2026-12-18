from __future__ import annotations

import time
from pathlib import Path

import pytest

from tech_fingerprint.analysis.html_document import parse_html
from tech_fingerprint.analysis.matcher import identify
from tech_fingerprint.domain.errors import SignatureError
from tech_fingerprint.domain.signatures import EvidenceSource
from tech_fingerprint.infrastructure.signature_loader import load_technologies
from tests.fakes import make_page

PATHOLOGICAL_INPUTS = (
    "a" * 500_000,
    "<" * 200_000 + 'class="' * 20_000,
    "jquery-" + "1." * 100_000,
    'ng-version="' + "1." * 100_000,
    "data-v-" + "0" * 200_000,
)


def test_bundled_catalog_is_valid() -> None:
    technologies = load_technologies()
    names = {technology.name for technology in technologies}

    assert len(technologies) >= 70
    assert {"nginx", "WordPress", "Cloudflare", "React", "PHP", "jQuery"} <= names
    for technology in technologies:
        for rule in technology.rules:
            assert rule.source.keyed == bool(rule.key)
            assert rule.version_group <= rule.pattern.groups


@pytest.mark.parametrize("body", PATHOLOGICAL_INPUTS)
def test_patterns_stay_fast_on_hostile_input(body: str) -> None:
    technologies = load_technologies()
    headers = [(name, body[:1_024]) for name in ("server", "x-powered-by", "via", "x-generator")]
    page = make_page(headers=headers, body=body)
    document = parse_html(body)

    started = time.perf_counter()
    identify(technologies, page, document)

    assert time.perf_counter() - started < 5.0


def _write(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "signatures.toml"
    path.write_text(content, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("", "não declara nenhum"),
        ("[[technology]]\nname = 'A'\ncategory = 'nada'\nrules = []\n", "categoria desconhecida"),
        (
            "[[technology]]\nname = 'A'\ncategory = 'cms'\nrules = [{ source = 'x', pattern = 'a' }]\n",
            "fonte desconhecida",
        ),
        ("[[technology]]\nname = 'A'\ncategory = 'cms'\nrules = [{ source = 'header', pattern = 'a' }]\n", "exige key"),
        (
            "[[technology]]\nname = 'A'\ncategory = 'cms'\nrules = [{ source = 'html', key = 'k', pattern = 'a' }]\n",
            "não aceita key",
        ),
        (
            "[[technology]]\nname = 'A'\ncategory = 'cms'\nrules = [{ source = 'html', pattern = '(' }]\n",
            "padrão inválido",
        ),
        (
            "[[technology]]\nname = 'A'\ncategory = 'cms'\nrules = [{ source = 'html', pattern = 'a', version = 1 }]\n",
            "version deve ser inteiro entre 0 e 0",
        ),
        (
            "[[technology]]\nname = 'A'\ncategory = 'cms'\nrules = [{ source = 'html', pattern = 'a', weight = 0 }]\n",
            "weight deve ser inteiro",
        ),
        ("[[technology]]\nname = 'A'\ncategory = 'cms'\nextra = 1\n", "campos desconhecidos extra"),
        ("[[technology]]\nname = 'A'\ncategory = 'cms'\n", "não tem regras e nenhuma tecnologia a implica"),
        (
            "[[technology]]\nname = 'A'\ncategory = 'cms'\nimplies = ['B']\n"
            "rules = [{ source = 'html', pattern = 'a' }]\n",
            "implica tecnologias inexistentes: B",
        ),
        (
            "[[technology]]\nname = 'A'\ncategory = 'cms'\nrules = [{ source = 'html', pattern = 'a' }]\n" * 2,
            "Tecnologias repetidas: A",
        ),
        ("[[technology]\n", "Não foi possível ler"),
    ],
)
def test_invalid_signature_files_are_rejected(tmp_path: Path, content: str, message: str) -> None:
    with pytest.raises(SignatureError, match=message):
        load_technologies(_write(tmp_path, content))


def test_patterns_are_case_insensitive(tmp_path: Path) -> None:
    path = _write(
        tmp_path, "[[technology]]\nname = 'A'\ncategory = 'cms'\nrules = [{ source = 'html', pattern = 'abc' }]\n"
    )

    (technology,) = load_technologies(path)

    assert technology.rules[0].source is EvidenceSource.HTML
    assert technology.rules[0].pattern.search("xABCx")


def test_missing_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(SignatureError, match="Não foi possível ler"):
        load_technologies(tmp_path / "ausente.toml")
