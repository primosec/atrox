from __future__ import annotations

from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.navigation import PageKey
from atrox.presentation.gui.pages.base import Page
from atrox.presentation.gui.pages.category_page import CategoryPage
from atrox.presentation.gui.pages.category_specs import FORENSICS_SPEC, PENTEST_SPEC, RECON_SPEC
from atrox.presentation.gui.pages.dashboard import DashboardPage
from atrox.presentation.gui.pages.history import HistoryPage
from atrox.presentation.gui.pages.labs import LabsPage
from atrox.presentation.gui.pages.malware_lab import MalwareLabPage
from atrox.presentation.gui.pages.network import NetworkPage
from atrox.presentation.gui.pages.reports import ReportsPage
from atrox.presentation.gui.pages.settings import SettingsPage
from atrox.presentation.gui.pages.terminal import TerminalPage
from atrox.presentation.gui.pages.tools import ToolsPage


def build_pages(context: GuiContext) -> dict[PageKey, Page]:
    return {
        PageKey.DASHBOARD: DashboardPage(context),
        PageKey.TOOLS: ToolsPage(context),
        PageKey.PENTEST: CategoryPage(context, PENTEST_SPEC),
        PageKey.RECON: CategoryPage(context, RECON_SPEC),
        PageKey.MALWARE_LAB: MalwareLabPage(context),
        PageKey.FORENSICS: CategoryPage(context, FORENSICS_SPEC),
        PageKey.NETWORK: NetworkPage(context),
        PageKey.LABS: LabsPage(context),
        PageKey.TERMINAL: TerminalPage(context),
        PageKey.HISTORY: HistoryPage(context),
        PageKey.REPORTS: ReportsPage(context),
        PageKey.SETTINGS: SettingsPage(context),
    }
