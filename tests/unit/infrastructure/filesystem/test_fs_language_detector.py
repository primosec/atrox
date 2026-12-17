from __future__ import annotations

from pathlib import Path

import pytest

from atrox.domain.value_objects import Language
from atrox.infrastructure.filesystem.language_detector import LanguageDetector

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("tool.py", Language.PYTHON),
        ("run.sh", Language.SHELL),
        ("run.bash", Language.SHELL),
        ("app.js", Language.JAVASCRIPT),
        ("app.mjs", Language.JAVASCRIPT),
        ("app.cjs", Language.JAVASCRIPT),
        ("app.ts", Language.TYPESCRIPT),
        ("tool.rb", Language.RUBY),
        ("main.go", Language.GO),
        ("main.rs", Language.RUST),
        ("Invoke.ps1", Language.POWERSHELL),
        ("Main.java", Language.JAVA),
        ("tool.jar", Language.JAVA),
        ("README.md", Language.DOCUMENTATION),
        ("notes.txt", Language.DOCUMENTATION),
        ("paper.pdf", Language.DOCUMENTATION),
        ("config.toml", Language.CONFIGURATION),
        ("config.yaml", Language.CONFIGURATION),
        ("config.yml", Language.CONFIGURATION),
        ("data.json", Language.CONFIGURATION),
        ("UPPER.PY", Language.PYTHON),
    ],
)
def test_detects_language_from_extension(name: str, expected: Language) -> None:
    assert LanguageDetector().from_name(name) is expected


def test_unknown_extension_has_no_language_by_name() -> None:
    assert LanguageDetector().from_name("archive.xyz") is None


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        (b"#!/usr/bin/env python3\n", Language.PYTHON),
        (b"#!/usr/bin/python3.12 -u\n", Language.PYTHON),
        (b"#!/usr/bin/env -S python3 -X utf8\n", Language.PYTHON),
        (b"#!/bin/bash\n", Language.SHELL),
        (b"#!/bin/sh\n", Language.SHELL),
        (b"#! /usr/bin/env zsh\n", Language.SHELL),
        (b"#!/usr/bin/env node\n", Language.JAVASCRIPT),
        (b"#!/usr/bin/env ruby\n", Language.RUBY),
        (b"#!/usr/bin/env pwsh\n", Language.POWERSHELL),
        (b"#!C:\\Python312\\python.exe\n", Language.PYTHON),
        (b"#!/usr/bin/perl\n", Language.UNKNOWN),
        (b"\x7fELF\x02\x01\x01", Language.BINARY),
        (b"MZ\x90\x00", Language.BINARY),
        (b"plain text", Language.UNKNOWN),
        (b"", Language.UNKNOWN),
    ],
)
def test_detects_language_from_header(header: bytes, expected: Language) -> None:
    assert LanguageDetector().from_header(header) is expected


def test_detect_reads_shebang_of_extensionless_file(tmp_path: Path) -> None:
    script = tmp_path / "scanner"
    script.write_bytes(b"#!/usr/bin/env python3\nprint('x')\n")

    assert LanguageDetector().detect(script) is Language.PYTHON


def test_detect_prefers_extension_over_header(tmp_path: Path) -> None:
    script = tmp_path / "tool.rb"
    script.write_bytes(b"#!/usr/bin/env python3\n")

    assert LanguageDetector().detect(script) is Language.RUBY


def test_detect_identifies_elf_binary(tmp_path: Path) -> None:
    binary = tmp_path / "implant"
    binary.write_bytes(b"\x7fELF" + b"\x00" * 60)

    assert LanguageDetector().detect(binary) is Language.BINARY


def test_detect_returns_unknown_for_missing_file(tmp_path: Path) -> None:
    assert LanguageDetector().detect(tmp_path / "missing") is Language.UNKNOWN
