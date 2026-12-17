from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import QCheckBox, QPlainTextEdit, QVBoxLayout, QWidget

from atrox.application.settings import AppSettings
from atrox.presentation.gui.navigation import AppEvents
from atrox.presentation.gui.pages.settings.form_widgets import form_group, hint, spin_box
from atrox.presentation.gui.widgets.development_notice import DevelopmentNotice
from atrox.presentation.gui.widgets.style import make_button

SYMLINK_WARNING = "Seguir links simbólicos pode levar o scanner para fora das raízes autorizadas."


class DirectoriesTab(QWidget):
    def __init__(self, events: AppEvents, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._events = events
        self._ignored = QPlainTextEdit()
        self._ignored.setPlaceholderText("Um nome por linha")
        self._ignored.setFixedHeight(150)
        self._follow_symlinks = QCheckBox("Seguir links simbólicos")
        self._max_depth = spin_box(1, 64, "níveis")
        self._max_hash = spin_box(1, 4_096, "MiB")
        roots, roots_form = form_group("Diretórios monitorados")
        roots_form.addRow(hint("A pasta raiz e os diretórios adicionais são gerenciados na página Ferramentas."))
        roots_form.addRow(make_button("Gerenciar diretórios monitorados", self._open_directories))
        scanner, scanner_form = form_group("Scanner")
        scanner_form.addRow("Pastas ignoradas", self._ignored)
        scanner_form.addRow("", self._follow_symlinks)
        scanner_form.addRow("", hint(SYMLINK_WARNING))
        scanner_form.addRow("Profundidade máxima", self._max_depth)
        scanner_form.addRow("Limite para cálculo de hash", self._max_hash)
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.addWidget(roots)
        layout.addWidget(scanner)
        layout.addWidget(
            DevelopmentNotice(
                "Reindexação periódica e monitoramento em tempo real",
                "A reindexação automática por intervalo e o monitoramento contínuo de diretórios ainda não estão "
                "disponíveis. Use o botão Reindexar na página Ferramentas.",
            )
        )
        layout.addStretch(1)

    def load(self, settings: AppSettings) -> None:
        scanner = settings.scanner
        self._ignored.setPlainText("\n".join(scanner.ignored_names))
        self._follow_symlinks.setChecked(scanner.follow_symlinks)
        self._max_depth.setValue(scanner.max_depth)
        self._max_hash.setValue(scanner.max_hash_megabytes)

    def apply(self, settings: AppSettings) -> AppSettings:
        names = tuple(dict.fromkeys(line.strip() for line in self._ignored.toPlainText().splitlines() if line.strip()))
        scanner = replace(
            settings.scanner,
            ignored_names=names,
            follow_symlinks=self._follow_symlinks.isChecked(),
            max_depth=self._max_depth.value(),
            max_hash_megabytes=self._max_hash.value(),
        )
        return replace(settings, scanner=scanner)

    def _open_directories(self) -> None:
        self._events.directories_requested.emit()
