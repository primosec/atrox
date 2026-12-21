from __future__ import annotations

import argparse
import re
import tomllib
from pathlib import Path
from typing import Any

import pytest

from exposure_report import TOOL_ID, TOOL_NAME, TOOL_VERSION
from exposure_report.cli.arguments import build_parser

TOOL_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = TOOL_ROOT / "atrox-tool.toml"
CHANGELOG = TOOL_ROOT / "CHANGELOG.md"
SEMANTIC_VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
KNOWN_SECTIONS = {"tool", "execution", "compatibility", "parameters", "output"}
MASKED_FLAG_WORDS = (
    "pass",
    "secret",
    "token",
    "api-key",
    "auth",
    "bearer",
    "credential",
    "private-key",
    "session",
    "cookie",
)
VALID_INPUT = ["--input-dir=/tmp"]


@pytest.fixture(scope="module")
def manifest() -> dict[str, Any]:
    with MANIFEST.open("rb") as stream:
        return tomllib.load(stream)


def test_manifest_identity_matches_code(manifest: dict[str, Any]) -> None:
    tool = manifest["tool"]

    assert tool["id"] == TOOL_ID
    assert tool["name"] == TOOL_NAME
    assert tool["version"] == TOOL_VERSION
    assert tool["category"] == tool["id"].split(".")[0] == "reports"
    assert (TOOL_ROOT / tool["entrypoint"]).is_file()
    assert set(manifest) <= KNOWN_SECTIONS
    assert manifest["execution"] == {"profile": "host-safe"}
    assert manifest["compatibility"] == {"minimum_atrox_version": "0.1.0"}
    assert manifest["output"] == {"format": "json"}


def test_version_is_semantic_and_released_in_changelog() -> None:
    changelog = CHANGELOG.read_text(encoding="utf-8")

    assert SEMANTIC_VERSION.fullmatch(TOOL_VERSION)
    assert re.search(rf"^## \[{re.escape(TOOL_VERSION)}\] - \d{{4}}-\d{{2}}-\d{{2}}$", changelog, re.MULTILINE)
    assert "## [Não lançado]" in changelog
    assert f"exposure-report/v{TOOL_VERSION}" in changelog


def test_description_declares_no_network(manifest: dict[str, Any]) -> None:
    description = manifest["tool"]["description"]

    for fragment in ("NENHUM", "só leitura local", "não vulnerabilidades confirmadas"):
        assert fragment in description


def test_parameter_texts_fit_the_atrox_limits(manifest: dict[str, Any]) -> None:
    for parameter in manifest["parameters"]:
        assert len(parameter.get("label", "")) <= 80, parameter["name"]
        assert len(parameter.get("description", "")) <= 200, parameter["name"]


def test_flags_are_not_masked_by_the_atrox_history(manifest: dict[str, Any]) -> None:
    for parameter in manifest["parameters"]:
        flag = parameter.get("flag", "")
        assert not any(word in flag for word in MASKED_FLAG_WORDS), flag


def test_parameters_match_command_line(manifest: dict[str, Any]) -> None:
    parser = build_parser()
    options = {option: action for action in parser._actions for option in action.option_strings}

    for parameter in manifest["parameters"]:
        flag = parameter["flag"]
        action = options[flag]
        assert action.dest == parameter["name"] or parameter["name"] == "output_format"
        if parameter["type"] == "flag":
            assert isinstance(action, argparse._StoreTrueAction)
        if parameter["type"] == "choice":
            assert set(parameter["choices"]) == set(action.choices or ())
            assert parameter["default"] == action.default
        if parameter["type"] == "integer":
            for value in (parameter["minimum"], parameter["maximum"]):
                assert parser.parse_args([*VALID_INPUT, f"{flag}={value}"]) is not None
            for value in (parameter["minimum"] - 1, parameter["maximum"] + 1):
                with pytest.raises(SystemExit):
                    parser.parse_args([*VALID_INPUT, f"{flag}={value}"])
        if parameter.get("required"):
            assert action.required


def test_manifest_is_accepted_by_atrox_reader() -> None:
    reader_module = pytest.importorskip("atrox.infrastructure.filesystem.manifest_reader")

    manifest = reader_module.ManifestReader().read(MANIFEST)

    assert manifest is not None
    assert manifest.warnings == ()
    assert manifest.tool_id == TOOL_ID
    assert manifest.category == "reports"
    assert manifest.profile == "host-safe"
    assert len(manifest.parameters) == 9
