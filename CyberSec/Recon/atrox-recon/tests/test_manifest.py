from __future__ import annotations

import argparse
import re
import tomllib
from pathlib import Path
from typing import Any

import pytest

from atrox_recon import TOOL_ID, TOOL_NAME, TOOL_VERSION
from atrox_recon.cli.arguments import build_parser

TOOL_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = TOOL_ROOT / "atrox-tool.toml"
CHANGELOG = TOOL_ROOT / "CHANGELOG.md"
SEMANTIC_VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
KNOWN_SECTIONS = {"tool", "execution", "compatibility", "parameters", "output"}
PARAMETER_TYPES = {"file", "directory", "text", "integer", "choice", "flag"}


@pytest.fixture(scope="module")
def manifest() -> dict[str, Any]:
    with MANIFEST.open("rb") as stream:
        return tomllib.load(stream)


def test_manifest_identity_matches_code(manifest: dict[str, Any]) -> None:
    tool = manifest["tool"]

    assert tool["id"] == TOOL_ID
    assert tool["name"] == TOOL_NAME
    assert tool["version"] == TOOL_VERSION
    assert tool["category"] == "recon"
    assert tool["id"].split(".")[0] == tool["category"]
    assert tool["language"] == "python"
    assert (TOOL_ROOT / tool["entrypoint"]).is_file()


def test_version_is_semantic_and_released_in_changelog() -> None:
    changelog = CHANGELOG.read_text(encoding="utf-8")

    assert SEMANTIC_VERSION.fullmatch(TOOL_VERSION)
    assert re.search(rf"^## \[{re.escape(TOOL_VERSION)}\] - \d{{4}}-\d{{2}}-\d{{2}}$", changelog, re.MULTILINE)
    assert f"atrox-recon/v{TOOL_VERSION}" in changelog


def test_manifest_uses_only_known_sections(manifest: dict[str, Any]) -> None:
    assert set(manifest) <= KNOWN_SECTIONS
    assert manifest["execution"] == {"profile": "host-safe"}
    assert manifest["compatibility"] == {"minimum_atrox_version": "0.1.0"}


def test_manifest_declares_network_traffic(manifest: dict[str, Any]) -> None:
    description = manifest["tool"]["description"]

    for fragment in ("--tls", "--http", "--passive-sources", "RDAP", "Team Cymru"):
        assert fragment in description
    assert len(description) <= 4_000


def test_parameters_match_command_line(manifest: dict[str, Any]) -> None:
    parser = build_parser()
    options = {option: action for action in parser._actions for option in action.option_strings}
    positionals = [action for action in parser._actions if not action.option_strings]

    for parameter in manifest["parameters"]:
        assert parameter["type"] in PARAMETER_TYPES
        flag = parameter.get("flag")
        if flag is None:
            assert positionals and positionals[0].dest == parameter["name"]
            continue
        action = options[flag]
        if parameter["type"] == "flag":
            assert isinstance(action, argparse._StoreTrueAction)
        if parameter["type"] == "choice":
            assert set(parameter["choices"]) <= set(action.choices or ())


def test_parameter_values_are_accepted_by_parser(manifest: dict[str, Any]) -> None:
    arguments = ["example.com"]
    for parameter in manifest["parameters"]:
        kind = parameter["type"]
        if kind == "flag" and parameter["name"] != "tls_inspect_invalid":
            arguments.append(parameter["flag"])
        elif kind == "integer":
            arguments.append(f"{parameter['flag']}={parameter['maximum']}")
        elif kind == "choice":
            arguments.append(f"{parameter['flag']}={parameter['choices'][0]}")

    parsed = build_parser().parse_args(arguments)

    assert parsed.target == "example.com"
    assert parsed.budget == 280


def test_manifest_is_accepted_by_atrox_reader() -> None:
    reader_module = pytest.importorskip("atrox.infrastructure.filesystem.manifest_reader")

    manifest = reader_module.ManifestReader().read(MANIFEST)

    assert manifest is not None
    assert manifest.warnings == ()
    assert manifest.tool_id == TOOL_ID
    assert manifest.category == "recon"
    assert manifest.profile == "host-safe"
    assert len(manifest.parameters) == 14
