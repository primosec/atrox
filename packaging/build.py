from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from subprocess import run

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PACKAGING_DIR = PROJECT_ROOT / "packaging"
SOURCE_DIR = PROJECT_ROOT / "src"
DIST_DIR = PROJECT_ROOT / "dist"
WORK_DIR = PROJECT_ROOT / "build" / "pyinstaller"
SPEC_DIR = PROJECT_ROOT / "build" / "spec"
ICON_DIR = PACKAGING_DIR / "icons"
REPRODUCIBLE_HASH_SEED = "0"

CORE_PACKAGES = (
    "atrox.domain",
    "atrox.application",
    "atrox.infrastructure",
    "atrox.bootstrap",
)
NATIVE_HIDDEN_IMPORTS = ("argon2", "_argon2_cffi_bindings", "_cffi_backend")
NATIVE_COLLECTED_PACKAGES = ("sqlcipher3",)
ALWAYS_EXCLUDED_MODULES = ("tkinter",)


@dataclass(frozen=True, slots=True)
class BuildTarget:
    name: str
    entry_script: Path
    windowed: bool
    onefile: bool
    interface_packages: tuple[str, ...]
    required_modules: tuple[str, ...]
    excluded_modules: tuple[str, ...] = ()
    extra_collected_packages: tuple[str, ...] = ()


TARGETS: dict[str, BuildTarget] = {
    "gui": BuildTarget(
        name="atrox-gui",
        entry_script=PACKAGING_DIR / "entrypoints" / "atrox_gui.py",
        windowed=True,
        onefile=False,
        interface_packages=("atrox.presentation.gui",),
        required_modules=("PyInstaller", "PySide6"),
    ),
    "cli": BuildTarget(
        name="atrox",
        entry_script=PACKAGING_DIR / "entrypoints" / "atrox_cli.py",
        windowed=False,
        onefile=True,
        interface_packages=("atrox.presentation.cli",),
        required_modules=("PyInstaller",),
        excluded_modules=("PySide6", "shiboken6"),
        extra_collected_packages=("rich",),
    ),
}


class BuildError(Exception):
    pass


def executable_suffix(platform_name: str) -> str:
    return ".exe" if platform_name == "win32" else ""


def artifact_path(target: BuildTarget, platform_name: str) -> Path:
    file_name = f"{target.name}{executable_suffix(platform_name)}"
    if target.onefile:
        return DIST_DIR / file_name
    return DIST_DIR / target.name / file_name


def icon_for(platform_name: str, icon_dir: Path = ICON_DIR) -> Path | None:
    if platform_name != "win32":
        return None
    icon = icon_dir / "atrox.ico"
    return icon if icon.is_file() else None


def pyinstaller_arguments(target: BuildTarget, platform_name: str, icon: Path | None) -> list[str]:
    arguments = [
        "--noconfirm",
        "--clean",
        "--noupx",
        "--log-level",
        "WARN",
        "--name",
        target.name,
        "--distpath",
        str(DIST_DIR),
        "--workpath",
        str(WORK_DIR),
        "--specpath",
        str(SPEC_DIR),
        "--paths",
        str(SOURCE_DIR),
        "--onefile" if target.onefile else "--onedir",
        "--windowed" if target.windowed else "--console",
        "--collect-data",
        "atrox",
    ]
    for package in (*CORE_PACKAGES, *target.interface_packages, *target.extra_collected_packages):
        arguments.extend(["--collect-submodules", package])
    for package in NATIVE_COLLECTED_PACKAGES:
        arguments.extend(["--collect-submodules", package, "--collect-binaries", package])
    for module in NATIVE_HIDDEN_IMPORTS:
        arguments.extend(["--hidden-import", module])
    for module in (*ALWAYS_EXCLUDED_MODULES, *target.excluded_modules):
        arguments.extend(["--exclude-module", module])
    if icon is not None and platform_name == "win32":
        arguments.extend(["--icon", str(icon)])
    arguments.append(str(target.entry_script))
    return arguments


def parse_arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="build.py",
        description="Gera o binário standalone do ATROX com PyInstaller para o sistema atual.",
    )
    parser.add_argument("--target", choices=sorted(TARGETS), required=True, help="gui ou cli")
    return parser.parse_args(argv)


def ensure_build_environment(target: BuildTarget) -> None:
    if sys.prefix == sys.base_prefix:
        raise BuildError("Execute o build com o Python do ambiente virtual do projeto (.venv).")
    missing = [module for module in target.required_modules if importlib.util.find_spec(module) is None]
    if missing:
        raise BuildError(
            "Módulos ausentes no ambiente virtual: "
            + ", ".join(missing)
            + '. Instale com: pip install --editable ".[gui,build]"'
        )
    if not target.entry_script.is_file():
        raise BuildError(f"Script de entrada não encontrado: {target.entry_script}")


def build(target: BuildTarget, platform_name: str) -> Path:
    ensure_build_environment(target)
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        *pyinstaller_arguments(target, platform_name, icon_for(platform_name)),
    ]
    environment = {**os.environ, "PYTHONHASHSEED": REPRODUCIBLE_HASH_SEED}
    completed = run(command, cwd=PROJECT_ROOT, env=environment, check=False)
    if completed.returncode != 0:
        raise BuildError(f"PyInstaller terminou com código {completed.returncode}.")
    artifact = artifact_path(target, platform_name)
    if not artifact.is_file():
        raise BuildError(f"Artefato esperado não encontrado: {artifact}")
    return artifact


def main(argv: Sequence[str] | None = None) -> int:
    namespace = parse_arguments(sys.argv[1:] if argv is None else argv)
    target = TARGETS[namespace.target]
    try:
        artifact = build(target, sys.platform)
    except BuildError as error:
        print(f"[erro] {error}", file=sys.stderr)
        return 1
    print(f"[ok] Binário gerado: {artifact}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
