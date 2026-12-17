from __future__ import annotations

import typer
from rich.progress import Progress, SpinnerColumn, TaskID, TextColumn, TimeElapsedColumn

from atrox.application.common import PausableCancellationSource
from atrox.domain.entities import PathSkipped, ScanEvent, ScanFailed, ScanProgress, ScanWarning, ToolDiscovered
from atrox.presentation.cli.background import run_interruptible
from atrox.presentation.cli.console import console, print_muted, print_warning
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.formatters.catalog import scan_report_view


def register(root: typer.Typer) -> None:
    root.command(
        "scan",
        help="Varre os diretórios monitorados e atualiza o catálogo. Nenhum arquivo é executado. Ctrl+C cancela.",
    )(scan)


class ScanTracker:
    def __init__(self, progress: Progress, task: TaskID) -> None:
        self._progress = progress
        self._task = task
        self.directories = 0
        self.files = 0
        self.tools = 0
        self.skipped = 0
        self.failures = 0
        self.warnings = 0

    def __call__(self, event: ScanEvent) -> None:
        match event:
            case ToolDiscovered():
                self.tools += 1
            case PathSkipped():
                self.skipped += 1
            case ScanFailed():
                self.failures += 1
            case ScanWarning():
                self.warnings += 1
            case ScanProgress(directories_visited=directories, files_seen=files):
                self.directories = directories
                self.files = files
        self._progress.update(self._task, description=self.describe())

    def describe(self) -> str:
        return (
            f"Diretórios {self.directories}  Arquivos {self.files}  Ferramentas {self.tools}  "
            f"Ignorados {self.skipped}  Falhas {self.failures}  Avisos {self.warnings}"
        )


def scan(ctx: typer.Context) -> None:
    container = authenticated(ctx)
    if not container.scanner.directories():
        print_muted("Nenhum diretório monitorado. Use 'atrox dirs add <caminho>' antes de varrer.")
        return
    control = PausableCancellationSource()
    with Progress(
        SpinnerColumn(style="accent"),
        TextColumn("{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
    ) as progress:
        tracker = ScanTracker(progress, progress.add_task("Iniciando varredura", total=None))
        report = run_interruptible(
            lambda: container.scanner.scan(control, tracker),
            control,
            lambda: print_warning("Cancelamento solicitado. Aguardando a varredura encerrar com segurança."),
        )
    console.print(scan_report_view(report))
