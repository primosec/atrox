from __future__ import annotations

import importlib
import importlib.util
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from atrox import __version__
from atrox.domain.errors import AtroxError
from atrox.domain.ports import VirtualizationStatus
from atrox.domain.services import DEFAULT_EXECUTION_PROFILES

if TYPE_CHECKING:
    from atrox.bootstrap.container import Container

SYSTEM_INFO_MODULE = "atrox.infrastructure.platform.system_info"
GUI_TOOLKIT_MODULE = "PySide6"


class SystemDescription(Protocol):
    @property
    def os_name(self) -> str: ...

    @property
    def os_family(self) -> str: ...

    @property
    def architecture(self) -> str: ...

    @property
    def python_version(self) -> str: ...


@dataclass(frozen=True, slots=True)
class StorageDiagnostics:
    config_dir: Path
    data_dir: Path
    initialized: bool
    encryption_available: bool


@dataclass(frozen=True, slots=True)
class DiagnosticsReport:
    system: SystemDescription
    atrox_version: str
    gui_available: bool
    interpreters: tuple[tuple[str, Path | None], ...]
    storage: StorageDiagnostics | None = None
    virtualization: VirtualizationStatus | None = None
    problems: tuple[str, ...] = field(default_factory=tuple)


def detect_system() -> SystemDescription:
    module = importlib.import_module(SYSTEM_INFO_MODULE)
    system: SystemDescription = module.detect_system()
    return system


def gui_toolkit_available() -> bool:
    return importlib.util.find_spec(GUI_TOOLKIT_MODULE) is not None


def known_interpreters() -> tuple[tuple[str, Path | None], ...]:
    names = sorted({name for profile in DEFAULT_EXECUTION_PROFILES for name in profile.allowed_interpreters})
    return tuple((name, _which(name)) for name in names)


def collect_diagnostics(container: Container | None, problems: tuple[str, ...] = ()) -> DiagnosticsReport:
    storage, virtualization, collected = _container_diagnostics(container)
    return DiagnosticsReport(
        system=detect_system(),
        atrox_version=__version__,
        gui_available=gui_toolkit_available(),
        interpreters=known_interpreters(),
        storage=storage,
        virtualization=virtualization,
        problems=(*problems, *collected),
    )


def _container_diagnostics(
    container: Container | None,
) -> tuple[StorageDiagnostics | None, VirtualizationStatus | None, tuple[str, ...]]:
    if container is None:
        return None, None, ()
    storage = StorageDiagnostics(
        config_dir=container.paths.config_dir,
        data_dir=container.paths.data_dir,
        initialized=container.auth.is_initialized,
        encryption_available=container.auth.encryption_available,
    )
    try:
        return storage, container.labs.status(), ()
    except AtroxError as error:
        return storage, None, (f"Não foi possível verificar a virtualização: {error}",)


def _which(name: str) -> Path | None:
    location = shutil.which(name)
    return Path(location) if location else None
