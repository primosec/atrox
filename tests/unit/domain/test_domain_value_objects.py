from __future__ import annotations

import pytest

from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import (
    ContentHash,
    ExecutionStatus,
    IsolationLevel,
    Language,
    RiskLevel,
)

VALID_DIGEST = "ab" * 32


def test_content_hash_sha256_normalizes_to_lowercase() -> None:
    digest = ContentHash.sha256(VALID_DIGEST.upper())

    assert digest.algorithm == "sha256"
    assert digest.hexdigest == VALID_DIGEST


def test_content_hash_parse_round_trips_with_str() -> None:
    original = ContentHash.sha256(VALID_DIGEST)

    parsed = ContentHash.parse(str(original))

    assert parsed == original
    assert str(parsed) == f"sha256:{VALID_DIGEST}"


def test_content_hash_parse_accepts_uppercase_prefix_and_digest() -> None:
    parsed = ContentHash.parse(f"SHA256:{VALID_DIGEST.upper()}")

    assert parsed == ContentHash.sha256(VALID_DIGEST)


def test_content_hash_parse_rejects_value_without_prefix() -> None:
    with pytest.raises(DomainValidationError):
        ContentHash.parse(VALID_DIGEST)


@pytest.mark.parametrize("algorithm", ["md5", "sha1", "sha512", ""])
def test_content_hash_rejects_unsupported_algorithm(algorithm: str) -> None:
    with pytest.raises(DomainValidationError):
        ContentHash(algorithm, VALID_DIGEST)


@pytest.mark.parametrize(
    "digest",
    ["", "ab" * 31, "ab" * 33, "zz" * 32, "AB" * 32, " " + "a" * 63, "g" * 64],
)
def test_content_hash_rejects_malformed_digest(digest: str) -> None:
    with pytest.raises(DomainValidationError):
        ContentHash("sha256", digest)


def test_content_hash_rejects_digest_with_trailing_newline() -> None:
    with pytest.raises(DomainValidationError):
        ContentHash.parse("sha256:" + "a" * 63 + "\n")


def test_content_hash_short_returns_twelve_characters() -> None:
    assert ContentHash.sha256(VALID_DIGEST).short == VALID_DIGEST[:12]


@pytest.mark.parametrize(
    ("current", "other", "expected"),
    [
        (RiskLevel.LOW, RiskLevel.HIGH, RiskLevel.HIGH),
        (RiskLevel.HIGH, RiskLevel.LOW, RiskLevel.HIGH),
        (RiskLevel.UNKNOWN, RiskLevel.MEDIUM, RiskLevel.MEDIUM),
        (RiskLevel.CRITICAL, RiskLevel.UNKNOWN, RiskLevel.CRITICAL),
        (RiskLevel.MEDIUM, RiskLevel.MEDIUM, RiskLevel.MEDIUM),
    ],
)
def test_risk_level_at_least_returns_the_higher_level(
    current: RiskLevel, other: RiskLevel, expected: RiskLevel
) -> None:
    assert current.at_least(other) is expected


def test_risk_level_weights_are_strictly_increasing() -> None:
    ordered = [RiskLevel.UNKNOWN, RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL]

    weights = [level.weight for level in ordered]

    assert weights == sorted(set(weights))


@pytest.mark.parametrize("language", [Language.DOCUMENTATION, Language.CONFIGURATION, Language.UNKNOWN])
def test_language_non_code_is_not_runnable(language: Language) -> None:
    assert not language.is_source_code
    assert not language.is_runnable_candidate


def test_language_binary_is_runnable_but_not_source_code() -> None:
    assert Language.BINARY.is_runnable_candidate
    assert not Language.BINARY.is_source_code


def test_language_typescript_is_source_but_not_directly_runnable() -> None:
    assert Language.TYPESCRIPT.is_source_code
    assert not Language.TYPESCRIPT.is_runnable_candidate


def test_execution_status_only_running_is_not_terminal() -> None:
    terminal = {status for status in ExecutionStatus if status.is_terminal}

    assert terminal == set(ExecutionStatus) - {ExecutionStatus.RUNNING}


def test_isolation_level_every_member_has_a_label() -> None:
    labels = {level: level.label for level in IsolationLevel}

    assert all(labels.values())
    assert labels[IsolationLevel.NONE] == "Somente inspeção"
