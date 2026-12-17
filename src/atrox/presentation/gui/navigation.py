from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from PySide6.QtCore import QObject, Signal


class PageKey(StrEnum):
    DASHBOARD = "dashboard"
    TOOLS = "tools"
    PENTEST = "pentest"
    RECON = "recon"
    MALWARE_LAB = "malware_lab"
    FORENSICS = "forensics"
    NETWORK = "network"
    LABS = "labs"
    TERMINAL = "terminal"
    HISTORY = "history"
    REPORTS = "reports"
    SETTINGS = "settings"


@dataclass(frozen=True, slots=True)
class NavigationEntry:
    key: PageKey
    label: str


NAVIGATION: tuple[NavigationEntry, ...] = (
    NavigationEntry(PageKey.DASHBOARD, "Dashboard"),
    NavigationEntry(PageKey.TOOLS, "Ferramentas"),
    NavigationEntry(PageKey.PENTEST, "Pentest"),
    NavigationEntry(PageKey.RECON, "Recon"),
    NavigationEntry(PageKey.MALWARE_LAB, "Malware Lab"),
    NavigationEntry(PageKey.FORENSICS, "Forensics"),
    NavigationEntry(PageKey.NETWORK, "Network"),
    NavigationEntry(PageKey.LABS, "Laboratórios"),
    NavigationEntry(PageKey.TERMINAL, "Terminal"),
    NavigationEntry(PageKey.HISTORY, "Histórico"),
    NavigationEntry(PageKey.REPORTS, "Relatórios"),
    NavigationEntry(PageKey.SETTINGS, "Configurações"),
)


class AppEvents(QObject):
    navigation_requested = Signal(object)
    tool_search_requested = Signal(str)
    directories_requested = Signal()
    execution_approved = Signal(object)
    settings_changed = Signal(object)
    data_changed = Signal()
