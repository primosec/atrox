from __future__ import annotations

from pathlib import Path

import pytest

from installer.models import OsFamily
from installer.platform_probe import (
    detect_os_family,
    has_graphical_display,
    normalize_architecture,
    parse_os_release,
    probe_platform,
    read_distribution_name,
)

pytestmark = pytest.mark.unit

ARCH_OS_RELEASE = "\n".join(
    [
        'NAME="Arch Linux"',
        'PRETTY_NAME="Arch Linux"',
        "ID=arch",
        "# comentário do arquivo",
        "BUILD_ID=rolling",
        "HOME_URL='https://archlinux.org/'",
    ]
)


@pytest.mark.parametrize(
    ("system", "expected"),
    [("Linux", OsFamily.LINUX), ("Windows", OsFamily.WINDOWS), ("Darwin", OsFamily.OTHER), ("", OsFamily.OTHER)],
)
def test_detect_os_family(system: str, expected: OsFamily) -> None:
    assert detect_os_family(system) is expected


@pytest.mark.parametrize(
    ("machine", "expected"),
    [("AMD64", "x86_64"), ("x86_64", "x86_64"), ("ARM64", "aarch64"), ("riscv64", "riscv64"), ("", "desconhecida")],
)
def test_normalize_architecture(machine: str, expected: str) -> None:
    assert normalize_architecture(machine) == expected


def test_parse_os_release_unquotes_values_and_skips_comments() -> None:
    entries = parse_os_release(ARCH_OS_RELEASE)

    assert entries["PRETTY_NAME"] == "Arch Linux"
    assert entries["ID"] == "arch"
    assert entries["HOME_URL"] == "https://archlinux.org/"
    assert all(not key.startswith("#") for key in entries)


def test_read_distribution_name_prefers_pretty_name(tmp_path: Path) -> None:
    os_release = tmp_path / "os-release"
    os_release.write_text('NAME="Debian GNU/Linux"\nPRETTY_NAME="Debian GNU/Linux 13 (trixie)"\n', encoding="utf-8")

    assert read_distribution_name(os_release) == "Debian GNU/Linux 13 (trixie)"


def test_read_distribution_name_falls_back_when_missing(tmp_path: Path) -> None:
    assert read_distribution_name(tmp_path / "ausente") == "Linux"


@pytest.mark.parametrize(
    ("environ", "expected"),
    [
        ({}, False),
        ({"DISPLAY": ":0"}, True),
        ({"WAYLAND_DISPLAY": "wayland-0"}, True),
        ({"DISPLAY": "  "}, False),
    ],
)
def test_linux_display_detection(environ: dict[str, str], expected: bool) -> None:
    assert has_graphical_display(OsFamily.LINUX, environ) is expected


def test_windows_always_reports_display() -> None:
    assert has_graphical_display(OsFamily.WINDOWS, {})


def test_probe_platform_reports_current_interpreter() -> None:
    info = probe_platform({"DISPLAY": ":1"})

    assert info.python_version >= (3, 11, 0)
    assert info.python_executable.name.startswith("python")
    assert info.os_family in set(OsFamily)
