from __future__ import annotations

from atrox.presentation.gui.models.record_table_model import Column
from atrox.presentation.gui.presenters.formatting import format_datetime, format_tags, timestamp_key
from atrox.presentation.gui.presenters.labels import LANGUAGE_LABELS, RISK_LABELS
from atrox.presentation.gui.presenters.tool_rows import ToolRow
from atrox.presentation.gui.theme import Level, risk_level


def _configuration_level(row: ToolRow) -> Level:
    return Level.SUCCESS if row.tool.is_configured else Level.WARNING


TOOL_COLUMNS: tuple[Column[ToolRow], ...] = (
    Column("Favorito", lambda row: "Sim" if row.tool.favorite else "", lambda row: int(row.tool.favorite)),
    Column("Nome", lambda row: row.tool.name),
    Column("Categoria", lambda row: row.category),
    Column("Linguagem", lambda row: LANGUAGE_LABELS[row.tool.language]),
    Column(
        "Risco",
        lambda row: RISK_LABELS[row.tool.risk_level],
        lambda row: row.tool.risk_level.weight,
        lambda row: risk_level(row.tool.risk_level),
    ),
    Column("Perfil", lambda row: row.profile),
    Column("Configuração", lambda row: row.configuration_label, level=_configuration_level),
    Column("Tags", lambda row: format_tags(row.tool.tags)),
    Column(
        "Última verificação",
        lambda row: format_datetime(row.tool.last_scanned_at),
        lambda row: timestamp_key(row.tool.last_scanned_at),
    ),
)
