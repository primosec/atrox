from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from atrox.application.dto import ToolDetails
from atrox.domain.entities import ToolParameter
from atrox.presentation.gui.pages.dashboard.sections import execution_entries
from atrox.presentation.gui.presenters.formatting import (
    NOT_INFORMED,
    format_datetime,
    format_hash,
    format_tags,
    text_or,
)
from atrox.presentation.gui.presenters.key_value import KeyValue
from atrox.presentation.gui.presenters.labels import LANGUAGE_LABELS, yes_no
from atrox.presentation.gui.presenters.tool_page import approved_profile_text
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.key_value_view import KeyValueView
from atrox.presentation.gui.widgets.list_card import ListCard
from atrox.presentation.gui.widgets.pill import Pill, RiskBadge


def detail_rows(details: ToolDetails) -> list[KeyValue]:
    tool = details.tool
    configured = tool.is_configured
    return [
        KeyValue("Descrição", text_or(tool.description)),
        KeyValue("Categoria", details.category.name if details.category else "Sem categoria"),
        KeyValue("Linguagem", f"{LANGUAGE_LABELS[tool.language]} (estimada)"),
        KeyValue("Versão", text_or(tool.version)),
        KeyValue("Caminho", str(tool.root_path), monospace=True),
        KeyValue("Arquivo de entrada", str(tool.entrypoint) if tool.entrypoint else NOT_INFORMED, monospace=True),
        KeyValue("Hash", format_hash(tool.content_hash), monospace=True),
        KeyValue("Última verificação", format_datetime(tool.last_scanned_at)),
        KeyValue(
            "Configuração",
            "Configurada" if configured else "Revisão pendente",
            level=Level.SUCCESS if configured else Level.WARNING,
        ),
        KeyValue("Perfil", approved_profile_text(details.profile, details.tool.profile_approved_at)),
        suggested_profile_row(details),
        KeyValue("Parâmetros", describe_parameters(tool.parameters)),
        KeyValue("Identificador", str(tool.manifest_id) if tool.manifest_id else NOT_INFORMED, monospace=True),
        KeyValue(
            "ATROX mínimo",
            str(tool.minimum_atrox_version) if tool.minimum_atrox_version else NOT_INFORMED,
        ),
        KeyValue("Tags", format_tags(tool.tags) or "Nenhuma"),
        KeyValue("Favorito", yes_no(tool.favorite)),
        KeyValue("Ativa", yes_no(tool.enabled)),
        KeyValue("Observações", text_or(tool.notes, "Sem observações")),
    ]


def describe_parameters(parameters: Sequence[ToolParameter]) -> str:
    if not parameters:
        return "Somente argumentos livres"
    return "; ".join(
        f"{parameter.display_label} ({parameter.kind.label}{', obrigatório' if parameter.required else ''})"
        for parameter in parameters
    )


def suggested_profile_row(details: ToolDetails) -> KeyValue:
    suggested = details.suggested_profile
    if suggested is None:
        return KeyValue("Perfil sugerido", NOT_INFORMED)
    if details.profile is not None and details.profile.id == suggested.id:
        return KeyValue("Perfil sugerido", f"{suggested.slug} (aprovado)", level=Level.SUCCESS)
    return KeyValue(
        "Perfil sugerido",
        f"{suggested.slug} (sugestão do manifesto; use Revisar e aprovar)",
        level=Level.WARNING,
    )


class ToolDetailsPanel(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = QLabel("Selecione uma ferramenta")
        self._title.setObjectName("SectionTitle")
        self._title.setWordWrap(True)
        self._risk = RiskBadge()
        self._configuration = Pill()
        self._rows = KeyValueView()
        self._executions = ListCard("Execuções recentes", "Nenhuma execução desta ferramenta.")
        badges = QHBoxLayout()
        badges.addWidget(self._risk)
        badges.addWidget(self._configuration)
        badges.addStretch(1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 0, 4, 0)
        layout.setSpacing(10)
        layout.addWidget(self._title)
        layout.addLayout(badges)
        layout.addWidget(self._rows)
        layout.addWidget(self._executions)
        layout.addStretch(1)
        self.show_empty()

    def show_empty(self) -> None:
        self._title.setText("Selecione uma ferramenta")
        self._risk.setVisible(False)
        self._configuration.setVisible(False)
        self._rows.set_rows([])
        self._executions.setVisible(False)

    def show_details(self, details: ToolDetails) -> None:
        tool = details.tool
        self._title.setText(tool.name)
        self._risk.set_risk(tool.risk_level)
        self._risk.setVisible(True)
        if tool.is_configured:
            self._configuration.set_state("Configurada", Level.SUCCESS)
        else:
            self._configuration.set_state("Revisão pendente", Level.WARNING)
        self._configuration.setVisible(True)
        self._rows.set_rows(detail_rows(details))
        self._executions.set_entries(execution_entries(details.recent_executions))
        self._executions.setVisible(True)
