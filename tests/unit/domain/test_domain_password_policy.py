from __future__ import annotations

import pytest

from atrox.domain.errors import WeakPasswordError
from atrox.domain.services import PasswordPolicy


@pytest.fixture
def policy() -> PasswordPolicy:
    return PasswordPolicy()


@pytest.mark.parametrize(
    "password",
    [
        "Atrox-Lab-2026!",
        "abcDEF123456",
        "lower-and-digits-123",
        "uma frase senha bem longa",
        "UPPER lower digits 1",
        "x" * 10 + "ABCDE12345",
    ],
)
def test_validate_accepts_strong_passwords(policy: PasswordPolicy, password: str) -> None:
    policy.validate(password)


@pytest.mark.parametrize(
    ("password", "fragment"),
    [
        ("Abc-123", "pelo menos 12"),
        ("Abcdefghijk", "pelo menos 12"),
        (" Abcdef-12345", "espaços"),
        ("Abcdef-12345 ", "espaços"),
        ("Password1234", "comum"),
        ("ADMINISTRATOR", "comum"),
        ("aaaaAAAA1111", "variedade"),
        ("abcdefghijklm", "três tipos"),
        ("abcdefgh12345", "três tipos"),
    ],
)
def test_validate_rejects_weak_passwords_with_reason(policy: PasswordPolicy, password: str, fragment: str) -> None:
    with pytest.raises(WeakPasswordError, match=fragment):
        policy.validate(password)


def test_validate_rejects_password_longer_than_maximum(policy: PasswordPolicy) -> None:
    with pytest.raises(WeakPasswordError, match="tamanho máximo"):
        policy.validate("Ab1-" * 300)


def test_validate_accepts_single_class_passphrase_at_threshold(policy: PasswordPolicy) -> None:
    policy.validate("abcdefghijklmnopqrst")


def test_validate_rejects_single_class_one_below_passphrase_threshold(policy: PasswordPolicy) -> None:
    with pytest.raises(WeakPasswordError):
        policy.validate("abcdefghijklmnopqrs")


def test_validate_respects_custom_minimum_length() -> None:
    policy = PasswordPolicy(min_length=16)

    with pytest.raises(WeakPasswordError, match="16"):
        policy.validate("Abcdef-1234567")
