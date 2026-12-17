from __future__ import annotations

import pytest

from atrox.infrastructure.process.environment import (
    MinimalEnvironmentProvider,
    is_shareable_variable,
    sanitize_search_path,
)

pytestmark = pytest.mark.unit

POSIX_SOURCE = {
    "PATH": "relative/bin::/usr/local/bin:/usr/bin:/usr/bin:./bin:/bin",
    "HOME": "/home/analyst",
    "LANG": "pt_BR.UTF-8",
    "TERM": "xterm-256color",
    "USER": "analyst",
    "TMPDIR": "/home/analyst/tmp",
    "ATROX_HOME": "/home/analyst/.atrox",
    "AWS_SECRET_ACCESS_KEY": "AKIAXXXXXXXX",
    "GITHUB_TOKEN": "ghp_xxxxxxxxxxxxxxxx",
    "LD_PRELOAD": "/opt/evil/libevil.so",
    "PYTHONPATH": "/opt/hijack",
    "SSH_AUTH_SOCK": "/run/agent.sock",
}


def test_posix_environment_keeps_only_allowlisted_variables() -> None:
    environment = MinimalEnvironmentProvider(POSIX_SOURCE, "posix").minimal_environment()

    assert environment == {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": "/home/analyst",
        "LANG": "pt_BR.UTF-8",
        "TERM": "xterm-256color",
        "USER": "analyst",
        "TMPDIR": "/home/analyst/tmp",
        "PYTHONIOENCODING": "utf-8",
    }


def test_missing_path_on_posix_uses_safe_default() -> None:
    environment = MinimalEnvironmentProvider({"HOME": "/home/a"}, "posix").minimal_environment()

    assert environment["PATH"] == "/usr/local/bin:/usr/bin:/bin"


def test_windows_environment_includes_system_variables() -> None:
    source = {
        "PATH": r"C:\Windows\System32;relative;;C:\Tools;\\server\share\bin",
        "SYSTEMROOT": r"C:\Windows",
        "COMSPEC": r"C:\Windows\System32\cmd.exe",
        "PATHEXT": ".COM;.EXE;.BAT",
        "USERPROFILE": r"C:\Users\analyst",
        "APPDATA": r"C:\Users\analyst\AppData\Roaming",
        "ATROX_HOME": r"C:\atrox",
        "API_KEY": "secret",
    }

    environment = MinimalEnvironmentProvider(source, "nt").minimal_environment()

    assert environment["PATH"] == r"C:\Windows\System32;C:\Tools;\\server\share\bin"
    assert environment["SYSTEMROOT"] == r"C:\Windows"
    assert environment["PATHEXT"] == ".COM;.EXE;.BAT"
    assert "ATROX_HOME" not in environment
    assert "API_KEY" not in environment
    assert environment["PYTHONIOENCODING"] == "utf-8"


def test_windows_only_variables_are_dropped_on_posix() -> None:
    environment = MinimalEnvironmentProvider({"SYSTEMROOT": "x", "PATH": "/bin"}, "posix").minimal_environment()

    assert "SYSTEMROOT" not in environment


def test_reads_process_environment_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ATROX_SENTINEL_TOKEN", "do-not-leak")

    environment = MinimalEnvironmentProvider().minimal_environment()

    assert "ATROX_SENTINEL_TOKEN" not in environment
    assert "do-not-leak" not in environment.values()


@pytest.mark.parametrize(
    ("name", "expected"),
    [("PATH", True), ("HOME", True), ("ATROX_HOME", False), ("MY_PASSWORD", False), ("session_id", False)],
)
def test_shareable_variable_rules(name: str, expected: bool) -> None:
    assert is_shareable_variable(name) is expected


def test_sanitize_search_path_removes_duplicates_and_quotes() -> None:
    assert sanitize_search_path('"/opt/bin":/opt/bin: /usr/bin ', "posix") == "/opt/bin:/usr/bin"
