from __future__ import annotations

from enum import StrEnum


class OsFamily(StrEnum):
    LINUX = "linux"
    WINDOWS = "windows"
    OTHER = "other"

    @property
    def label(self) -> str:
        return _OS_LABELS[self]

    @property
    def executable_suffix(self) -> str:
        return ".exe" if self is OsFamily.WINDOWS else ""


class InterfaceMode(StrEnum):
    GUI = "gui"
    CLI = "cli"

    @property
    def label(self) -> str:
        return _MODE_LABELS[self]

    @property
    def executable_name(self) -> str:
        return "atrox-gui" if self is InterfaceMode.GUI else "atrox"


class DistributionFormat(StrEnum):
    SOURCE = "source"
    BINARY = "binary"

    @property
    def label(self) -> str:
        return _FORMAT_LABELS[self]


_OS_LABELS: dict[OsFamily, str] = {
    OsFamily.LINUX: "Linux",
    OsFamily.WINDOWS: "Windows",
    OsFamily.OTHER: "Sistema não suportado",
}

_MODE_LABELS: dict[InterfaceMode, str] = {
    InterfaceMode.GUI: "Aplicativo desktop",
    InterfaceMode.CLI: "CLI (linha de comando)",
}

_FORMAT_LABELS: dict[DistributionFormat, str] = {
    DistributionFormat.SOURCE: "Código-fonte com ambiente virtual",
    DistributionFormat.BINARY: "Binário standalone",
}
