from __future__ import annotations

import pytest

from atrox.domain.services import REDACTED, SecretRedactor

PRIVATE_KEY_BLOCK = (
    "-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQ\n-----END OPENSSH PRIVATE KEY-----"
)
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"


@pytest.fixture
def redactor() -> SecretRedactor:
    return SecretRedactor()


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("password=hunter2", "hunter2"),
        ("PASSWORD: hunter2", "hunter2"),
        ("--password=hunter2", "hunter2"),
        ("-passwd=hunter2", "hunter2"),
        ("token=abc123", "abc123"),
        ("api_key=k-999", "k-999"),
        ("api-key: k-999", "k-999"),
        ("secret=s3cr3t", "s3cr3t"),
        ("auth=xyz", "xyz"),
        ("--db-password=hunter2", "hunter2"),
        ("Authorization: Bearer abc.def-ghi", "abc.def-ghi"),
        ("https://admin:pa55w0rd@example.org/path", "pa55w0rd"),
        ("ftp://user:a:b:c@host", "a:b:c"),
        (f"chave:\n{PRIVATE_KEY_BLOCK}\nfim", "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQ"),
        ("aws AKIAIOSFODNN7EXAMPLE usado", "AKIAIOSFODNN7EXAMPLE"),
        ("temp ASIAIOSFODNN7EXAMPLE", "ASIAIOSFODNN7EXAMPLE"),
        ("gh ghp_" + "a" * 36, "ghp_" + "a" * 36),
        ("refresh gho_" + "B1" * 18, "gho_" + "B1" * 18),
        (f"jwt {JWT}", JWT),
    ],
)
def test_redact_text_hides_known_secret_formats(redactor: SecretRedactor, text: str, secret: str) -> None:
    redacted = redactor.redact_text(text)

    assert secret not in redacted
    assert REDACTED in redacted


def test_redact_text_keeps_key_name_visible(redactor: SecretRedactor) -> None:
    assert redactor.redact_text("password=hunter2 user=alice") == f"password={REDACTED} user=alice"


def test_redact_text_keeps_url_user_and_host(redactor: SecretRedactor) -> None:
    assert redactor.redact_text("https://admin:pa55@host") == f"https://admin:{REDACTED}@host"


@pytest.mark.parametrize(
    "text",
    ["varredura concluída em /opt/tools", "https://example.org/path", "user=alice count=3", "ghp_short"],
)
def test_redact_text_leaves_harmless_text_untouched(redactor: SecretRedactor, text: str) -> None:
    assert redactor.redact_text(text) == text


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("DB_PASSWORD=hunter2", "hunter2"),
        ("access_token=abc123", "abc123"),
        ("client_secret=s3cr3t", "s3cr3t"),
        ("--access_token=abc123", "abc123"),
        ('{"password": "hunter2"}', "hunter2"),
        ("passphrase=correct-horse", "correct-horse"),
        ("Authorization: Basic YWRtaW46aHVudGVyMg==", "YWRtaW46aHVudGVyMg=="),
    ],
)
def test_redact_text_hides_common_secret_assignments(redactor: SecretRedactor, text: str, secret: str) -> None:
    assert secret not in redactor.redact_text(text)


@pytest.mark.parametrize("flag", ["--password", "-password", "--token", "--api-key", "--secret", "--auth-token"])
def test_redact_arguments_hides_value_after_sensitive_flag(redactor: SecretRedactor, flag: str) -> None:
    result = redactor.redact_arguments(["-v", flag, "hunter2", "target.local"])

    assert result == ("-v", flag, REDACTED, "target.local")


def test_redact_arguments_handles_sensitive_flag_as_last_argument(redactor: SecretRedactor) -> None:
    assert redactor.redact_arguments(["--password"]) == ("--password",)


def test_redact_arguments_redacts_inline_values(redactor: SecretRedactor) -> None:
    result = redactor.redact_arguments(["--password=hunter2", "--url", "https://u:p4ss@h"])

    assert result == (f"--password={REDACTED}", "--url", f"https://u:{REDACTED}@h")


def test_redact_arguments_keeps_non_sensitive_arguments(redactor: SecretRedactor) -> None:
    arguments = ("-p", "443", "--output", "report.txt", "10.0.0.1")

    assert redactor.redact_arguments(arguments) == arguments


def test_redact_arguments_hides_only_the_immediate_next_value(redactor: SecretRedactor) -> None:
    result = redactor.redact_arguments(["--token", "t1", "--token", "t2", "keep"])

    assert result == ("--token", REDACTED, "--token", REDACTED, "keep")


@pytest.mark.parametrize("flag", ["--authorized-public", "--author", "--authority", "--passive-sources"])
def test_redact_arguments_ignores_words_that_only_resemble_secrets(redactor: SecretRedactor, flag: str) -> None:
    arguments = (flag, "--format=text", "10.0.0.1")

    assert redactor.redact_arguments(arguments) == arguments


@pytest.mark.parametrize(
    "flag", ["--authorization", "--authorizedToken", "--author-token", "--oauth", "--passcode", "--passive-password"]
)
def test_redact_arguments_still_hides_secrets_near_the_exceptions(redactor: SecretRedactor, flag: str) -> None:
    assert redactor.redact_arguments([flag, "hunter2"]) == (flag, REDACTED)


def test_redact_arguments_does_not_leak_after_consecutive_sensitive_flags(redactor: SecretRedactor) -> None:
    result = redactor.redact_arguments(["--password-stdin", "--password", "hunter2", "alvo"])

    assert result == ("--password-stdin", REDACTED, REDACTED, "alvo")


@pytest.mark.parametrize(
    "key",
    ["password", "DB_PASSWORD", "api_key", "apiKey", "Authorization", "session_id", "cookie", "private-key", "token"],
)
def test_redact_mapping_hides_values_of_sensitive_keys(redactor: SecretRedactor, key: str) -> None:
    assert redactor.redact_mapping({key: "value"}) == {key: REDACTED}


def test_redact_mapping_redacts_secrets_inside_non_sensitive_values(redactor: SecretRedactor) -> None:
    result = redactor.redact_mapping({"command": "tool --password=hunter2", "path": "/opt/tools"})

    assert result == {"command": f"tool --password={REDACTED}", "path": "/opt/tools"}
