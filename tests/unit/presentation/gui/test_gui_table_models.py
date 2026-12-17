from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from atrox.domain.value_objects import RiskLevel
from atrox.presentation.gui.models import RECORD_ROLE, SORT_ROLE, RecordTableModel, ToolFilterProxy
from atrox.presentation.gui.models.tool_columns import TOOL_COLUMNS
from atrox.presentation.gui.presenters.tool_filter import ToolFilter
from atrox.presentation.gui.presenters.tool_rows import ToolRow
from atrox.presentation.gui.theme import DARK_PALETTE
from tests.fakes import make_tool

pytestmark = pytest.mark.gui

NAME_COLUMN = 1
RISK_COLUMN = 4


def _rows(tmp_path: Path) -> list[ToolRow]:
    return [
        ToolRow(make_tool(tmp_path, name="nmap-wrapper", risk_level=RiskLevel.LOW, id=1), "Recon", "Nenhum"),
        ToolRow(make_tool(tmp_path, name="exploit-lab", risk_level=RiskLevel.CRITICAL, id=2), "Pentest", "Nenhum"),
        ToolRow(make_tool(tmp_path, name="volatility", risk_level=RiskLevel.MEDIUM, id=3), "Forensics", "Nenhum"),
    ]


def test_tool_model_exposes_rows_and_columns(tmp_path: Path) -> None:
    model: RecordTableModel[ToolRow] = RecordTableModel(TOOL_COLUMNS)
    model.set_records(_rows(tmp_path))

    assert model.rowCount() == 3
    assert model.columnCount() == len(TOOL_COLUMNS)
    assert model.headerData(NAME_COLUMN, Qt.Orientation.Horizontal) == "Nome"
    assert model.data(model.index(0, NAME_COLUMN)) == "nmap-wrapper"
    assert model.data(model.index(1, RISK_COLUMN)) == "Crítico"
    assert model.data(model.index(1, RISK_COLUMN), SORT_ROLE) == RiskLevel.CRITICAL.weight
    record = model.data(model.index(2, 0), RECORD_ROLE)
    assert isinstance(record, ToolRow)
    assert record.tool.name == "volatility"


def test_risk_column_is_colored_by_severity(tmp_path: Path) -> None:
    model: RecordTableModel[ToolRow] = RecordTableModel(TOOL_COLUMNS)
    model.set_records(_rows(tmp_path))

    color = model.data(model.index(1, RISK_COLUMN), Qt.ItemDataRole.ForegroundRole)

    assert isinstance(color, QColor)
    assert color.name().upper() == DARK_PALETTE.critical.upper()


def test_filter_proxy_hides_rows_that_do_not_match(tmp_path: Path) -> None:
    model: RecordTableModel[ToolRow] = RecordTableModel(TOOL_COLUMNS)
    model.set_records(_rows(tmp_path))
    proxy = ToolFilterProxy()
    proxy.setSourceModel(model)

    proxy.set_filter(ToolFilter(text="volat"))
    assert proxy.rowCount() == 1
    proxy.set_filter(ToolFilter(risk=RiskLevel.CRITICAL))
    assert proxy.data(proxy.index(0, NAME_COLUMN)) == "exploit-lab"
    proxy.set_filter(ToolFilter())
    assert proxy.rowCount() == 3


def test_proxy_sorts_by_risk_weight(tmp_path: Path) -> None:
    model: RecordTableModel[ToolRow] = RecordTableModel(TOOL_COLUMNS)
    model.set_records(_rows(tmp_path))
    proxy = ToolFilterProxy()
    proxy.setSourceModel(model)

    proxy.sort(RISK_COLUMN, Qt.SortOrder.DescendingOrder)

    assert [proxy.data(proxy.index(row, NAME_COLUMN)) for row in range(3)] == [
        "exploit-lab",
        "volatility",
        "nmap-wrapper",
    ]
