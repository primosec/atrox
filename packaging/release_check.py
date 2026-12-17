from __future__ import annotations

import argparse
import re
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIRECTORY = "CyberSec"
MANIFEST_NAME = "atrox-tool.toml"
CHANGELOG_NAME = "CHANGELOG.md"
UNRELEASED_HEADING = "## [Não lançado]"
SEMANTIC_VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
MODULE_VERSION = re.compile(r'^__version__ = "([^"]*)"$', re.MULTILINE)
SECTION_HEADING = re.compile(r"^## ", re.MULTILINE)
LINK_REFERENCE = re.compile(r"^\[[^\]]+\]: \S+$", re.MULTILINE)


class ReleaseCheckError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Component:
    name: str
    title: str
    version: str
    changelog: Path
    tag_prefix: str

    @property
    def tag(self) -> str:
        return f"{self.tag_prefix}{self.version}"

    @property
    def prerelease(self) -> bool:
        return self.version.startswith("0.")


def read_toml(path: Path) -> dict[str, Any]:
    with path.open("rb") as stream:
        return tomllib.load(stream)


def core_component(root: Path) -> Component:
    version = str(read_toml(root / "pyproject.toml")["project"]["version"])
    module = MODULE_VERSION.search((root / "src" / "atrox" / "__init__.py").read_text(encoding="utf-8"))
    module_version = module.group(1) if module else "ausente"
    if module_version != version:
        raise ReleaseCheckError(
            f"Versão divergente: pyproject.toml tem {version} e src/atrox/__init__.py tem {module_version}"
        )
    return Component("atrox", "ATROX", version, root / CHANGELOG_NAME, "v")


def tool_components(root: Path) -> tuple[Component, ...]:
    components: list[Component] = []
    for manifest in sorted((root / TOOLS_DIRECTORY).glob(f"*/*/{MANIFEST_NAME}")):
        tool = read_toml(manifest).get("tool", {})
        name = manifest.parent.name
        title = str(tool.get("name", name))
        components.append(
            Component(name, title, str(tool.get("version", "")), manifest.parent / CHANGELOG_NAME, f"{name}/v")
        )
    names = [component.name for component in components]
    duplicated = sorted({name for name in names if names.count(name) > 1})
    if duplicated:
        raise ReleaseCheckError(
            f"Pastas de ferramenta com o mesmo nome em categorias diferentes: {', '.join(duplicated)}"
        )
    return tuple(components)


def all_components(root: Path) -> tuple[Component, ...]:
    return (core_component(root), *tool_components(root))


def release_heading(version: str) -> re.Pattern[str]:
    return re.compile(rf"^## \[{re.escape(version)}\] - \d{{4}}-\d{{2}}-\d{{2}}$", re.MULTILINE)


def problems_of(component: Component) -> list[str]:
    label = component.title
    if not SEMANTIC_VERSION.fullmatch(component.version):
        return [f"{label}: versão '{component.version}' fora do formato X.Y.Z"]
    if not component.changelog.is_file():
        return [f"{label}: {CHANGELOG_NAME} ausente em {component.changelog.parent}"]
    text = component.changelog.read_text(encoding="utf-8")
    problems: list[str] = []
    if UNRELEASED_HEADING not in text:
        problems.append(f"{label}: {CHANGELOG_NAME} sem a seção '{UNRELEASED_HEADING}'")
    if not release_heading(component.version).search(text):
        problems.append(f"{label}: {CHANGELOG_NAME} sem a seção '## [{component.version}] - AAAA-MM-DD'")
    return problems


def release_notes(component: Component) -> str:
    text = component.changelog.read_text(encoding="utf-8")
    heading = release_heading(component.version).search(text)
    if heading is None:
        raise ReleaseCheckError(f"{component.title}: seção da versão {component.version} ausente no CHANGELOG")
    remainder = text[heading.end() :]
    end = min(
        (match.start() for match in (SECTION_HEADING.search(remainder), LINK_REFERENCE.search(remainder)) if match),
        default=len(remainder),
    )
    notes = remainder[:end].strip()
    if not notes:
        raise ReleaseCheckError(f"{component.title}: a seção da versão {component.version} está vazia")
    return notes + "\n"


def component_for_tag(tag: str, components: Sequence[Component]) -> Component:
    for component in components:
        if component.tag == tag:
            return component
    expected = ", ".join(component.tag for component in components)
    raise ReleaseCheckError(f"A tag {tag} não corresponde às versões do repositório. Tags válidas agora: {expected}")


def check_versions(root: Path) -> int:
    components = all_components(root)
    problems = [problem for component in components for problem in problems_of(component)]
    for component in components:
        print(f"{component.title} {component.version} (tag {component.tag})")
    for problem in problems:
        print(f"Erro: {problem}", file=sys.stderr)
    return 1 if problems else 0


def check_tag(root: Path, tag: str, notes_file: Path) -> int:
    component = component_for_tag(tag, all_components(root))
    problems = problems_of(component)
    if problems:
        for problem in problems:
            print(f"Erro: {problem}", file=sys.stderr)
        return 1
    notes_file.write_text(release_notes(component), encoding="utf-8")
    print(f"title={component.title} {component.version}")
    print(f"prerelease={'true' if component.prerelease else 'false'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Confere versões, CHANGELOG e tags do ATROX e das ferramentas")
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT, help="raiz do repositório")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("versions", help="confere as versões de todos os componentes")
    tag = commands.add_parser("tag", help="confere uma tag e gera as notas da release")
    tag.add_argument("tag", help="tag no formato vX.Y.Z ou pasta-da-ferramenta/vX.Y.Z")
    tag.add_argument("--notes-file", type=Path, required=True, help="arquivo de saída das notas")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    root: Path = arguments.root.resolve()
    try:
        if arguments.command == "versions":
            return check_versions(root)
        return check_tag(root, arguments.tag, arguments.notes_file)
    except (ReleaseCheckError, KeyError, OSError, tomllib.TOMLDecodeError) as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
