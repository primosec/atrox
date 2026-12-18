from __future__ import annotations

from pathlib import PurePosixPath
from string import Template

from atrox.application.scaffold import templates
from atrox.domain.entities import MANIFEST_FILE_NAME, ScaffoldFile, ToolBlueprint

ENTRYPOINT_NAME = "main.py"
_FILES: tuple[tuple[str, Template], ...] = (
    (MANIFEST_FILE_NAME, templates.MANIFEST),
    (ENTRYPOINT_NAME, templates.ENTRYPOINT),
    ("README.md", templates.README),
    ("CHANGELOG.md", templates.CHANGELOG),
    ("pyproject.toml", templates.PROJECT),
    ("requirements.txt", Template("")),
    ("tests/__init__.py", Template("")),
    ("tests/conftest.py", templates.CONFTEST),
    ("tests/test_main.py", templates.TESTS),
)


def render_tool_files(blueprint: ToolBlueprint) -> tuple[ScaffoldFile, ...]:
    values = _placeholders(blueprint)
    return tuple(ScaffoldFile(PurePosixPath(path), template.substitute(values)) for path, template in _FILES)


def toml_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _placeholders(blueprint: ToolBlueprint) -> dict[str, str]:
    return {
        "tool_id": str(blueprint.identifier),
        "name": blueprint.display_name,
        "python_name": blueprint.display_name,
        "toml_name": toml_string(blueprint.display_name),
        "description": blueprint.description,
        "toml_description": toml_string(blueprint.description),
        "category": blueprint.category,
        "folder": blueprint.folder_name,
        "profile": blueprint.suggested_profile,
        "version": str(blueprint.version),
        "atrox_version": str(blueprint.minimum_atrox_version),
        "date": blueprint.created_on.isoformat(),
    }
