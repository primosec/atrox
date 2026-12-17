from __future__ import annotations

from pathlib import Path

import pytest

from atrox.domain.services import RiskAssessor
from atrox.domain.value_objects import Language, RiskLevel
from tests.fakes import make_discovered

SOURCE = Path("/opt/tools/sample")


@pytest.fixture
def assessor() -> RiskAssessor:
    return RiskAssessor()


@pytest.mark.parametrize(
    ("slug", "expected"),
    [
        ("malware", RiskLevel.CRITICAL),
        ("exploitation", RiskLevel.HIGH),
        ("pentest", RiskLevel.MEDIUM),
        ("recon", RiskLevel.MEDIUM),
        ("network", RiskLevel.MEDIUM),
        ("forensics", RiskLevel.LOW),
        ("scripts", RiskLevel.LOW),
        ("reports", RiskLevel.LOW),
        ("uncategorized", RiskLevel.UNKNOWN),
        ("desconhecida", RiskLevel.UNKNOWN),
        (None, RiskLevel.UNKNOWN),
    ],
)
def test_baseline_for_maps_categories(assessor: RiskAssessor, slug: str | None, expected: RiskLevel) -> None:
    assert assessor.baseline_for(slug) is expected


@pytest.mark.parametrize(
    ("slug", "expected"),
    [
        ("scripts", RiskLevel.HIGH),
        ("exploitation", RiskLevel.HIGH),
        ("malware", RiskLevel.CRITICAL),
        (None, RiskLevel.HIGH),
    ],
)
def test_assess_binary_raises_risk_to_at_least_high(
    assessor: RiskAssessor, slug: str | None, expected: RiskLevel
) -> None:
    discovered = make_discovered(SOURCE, language=Language.BINARY, is_binary=True)

    assert assessor.assess(discovered, slug) is expected


def test_assess_runnable_language_without_category_is_medium(assessor: RiskAssessor) -> None:
    discovered = make_discovered(SOURCE, language=Language.SHELL)

    assert assessor.assess(discovered, None) is RiskLevel.MEDIUM


@pytest.mark.parametrize("language", [Language.DOCUMENTATION, Language.CONFIGURATION, Language.TYPESCRIPT])
def test_assess_non_runnable_language_without_category_stays_unknown(
    assessor: RiskAssessor, language: Language
) -> None:
    discovered = make_discovered(SOURCE, language=language)

    assert assessor.assess(discovered, None) is RiskLevel.UNKNOWN


def test_assess_keeps_category_baseline_for_scripts(assessor: RiskAssessor) -> None:
    discovered = make_discovered(SOURCE, language=Language.PYTHON)

    assert assessor.assess(discovered, "forensics") is RiskLevel.LOW
