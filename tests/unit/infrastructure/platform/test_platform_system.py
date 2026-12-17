from __future__ import annotations

import os
import sys
from datetime import UTC, datetime, timedelta

import pytest

from atrox.infrastructure.platform.clock import SystemClock
from atrox.infrastructure.platform.privileges import (
    SystemPrivilegeInspector,
    posix_is_elevated,
    probe_for_current_platform,
    windows_is_elevated,
)
from atrox.infrastructure.platform.system_info import SystemInfo, detect_os_family, detect_system

pytestmark = pytest.mark.unit


def test_system_clock_returns_current_utc_time() -> None:
    now = SystemClock().now()

    assert now.tzinfo is UTC
    assert abs(datetime.now(UTC) - now) < timedelta(seconds=5)


@pytest.mark.parametrize("elevated", [True, False])
def test_inspector_delegates_to_probe(elevated: bool) -> None:
    assert SystemPrivilegeInspector(lambda: elevated).is_elevated() is elevated


def test_probe_matches_current_platform() -> None:
    expected = windows_is_elevated if sys.platform == "win32" else posix_is_elevated

    assert probe_for_current_platform() is expected


@pytest.mark.skipif(sys.platform == "win32", reason="Verificação POSIX")
def test_posix_probe_reflects_effective_user() -> None:
    assert posix_is_elevated() is (os.geteuid() == 0)
    assert SystemPrivilegeInspector().is_elevated() is (os.geteuid() == 0)


@pytest.mark.skipif(sys.platform == "win32", reason="Sem windll fora do Windows")
def test_windows_probe_is_false_without_windll() -> None:
    assert windows_is_elevated() is False


@pytest.mark.parametrize(
    ("platform_name", "family"),
    [("linux", "linux"), ("linux2", "linux"), ("win32", "windows"), ("darwin", "other"), ("cygwin", "other")],
)
def test_detect_os_family(platform_name: str, family: str) -> None:
    assert detect_os_family(platform_name) == family


def test_detect_system_describes_running_interpreter() -> None:
    info = detect_system()

    assert isinstance(info, SystemInfo)
    assert info.os_family == detect_os_family()
    assert info.python_version == ".".join(str(part) for part in sys.version_info[:3])
    assert info.architecture
    assert info.os_name
    assert info.is_linux is (info.os_family == "linux")
    assert info.is_windows is (info.os_family == "windows")
