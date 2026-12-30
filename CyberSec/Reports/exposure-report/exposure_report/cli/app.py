from __future__ import annotations

import argparse
import os
import signal
import sys
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from types import FrameType
from typing import TextIO

from exposure_report.application.options import ReportOptions
from exposure_report.application.service import ExposureReportService
from exposure_report.cli.arguments import build_parser
from exposure_report.composition import create_report_service
from exposure_report.domain.errors import ExposureReportError
from exposure_report.domain.report import ExposureReport
from exposure_report.domain.severity import Severity
from exposure_report.rendering.atrox_result import RESULT_FILE_VARIABLE, write_result_file
from exposure_report.rendering.json_report import render_json, render_plan_json
from exposure_report.rendering.text_report import render_plan, render_text

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID = 2
EXIT_INTERRUPTED = 3
ServiceFactory = Callable[[], ExposureReportService]
TerminationHandler = Callable[[int, FrameType | None], object] | signal.Handlers


def run(
    argv: Sequence[str],
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    service_factory: ServiceFactory = create_report_service,
    environment: Mapping[str, str] | None = None,
    handle_signals: bool = True,
) -> int:
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    parser = build_parser()
    if not argv:
        out.write(parser.format_help())
        return EXIT_OK
    arguments = parser.parse_args(list(argv))
    json_output = arguments.format == "json"
    try:
        with _interrupt_on_termination(enabled=handle_signals):
            options = _options(arguments)
            service = service_factory()
            plan = service.plan(options)
            if arguments.plan:
                out.write(render_plan_json(plan) if json_output else render_plan(plan))
                return EXIT_OK
            if not json_output:
                out.write(render_plan(plan) + "\n")
                out.flush()
            report = service.build(options)
    except ExposureReportError as error:
        err.write(f"Erro: {error}\n")
        return EXIT_INVALID
    except KeyboardInterrupt:
        err.write("Interrompido antes de haver resultado\n")
        return EXIT_INTERRUPTED
    with _finish_despite_termination(enabled=handle_signals):
        out.write(render_json(report) if json_output else render_text(report))
        out.flush()
        _deliver_result_file(report, environment if environment is not None else os.environ, err)
    return _exit_code(report)


def _options(arguments: argparse.Namespace) -> ReportOptions:
    return ReportOptions(
        input_dir=arguments.input_dir,
        output_dir=arguments.output_dir,
        title=arguments.title,
        min_severity=Severity(arguments.min_severity),
        max_age_days=arguments.max_age_days,
        max_files=arguments.max_files,
        max_depth=arguments.max_depth,
    )


def _exit_code(report: ExposureReport) -> int:
    if report.interrupted:
        return EXIT_INTERRUPTED
    return EXIT_OK if report.succeeded else EXIT_FAILED


def _deliver_result_file(report: ExposureReport, environment: Mapping[str, str], err: TextIO) -> None:
    destination = environment.get(RESULT_FILE_VARIABLE)
    if not destination:
        return
    try:
        write_result_file(report, Path(destination))
    except OSError as error:
        err.write(f"Aviso: não foi possível gravar o resultado estruturado: {error.strerror or error}\n")


@contextmanager
def _interrupt_on_termination(*, enabled: bool) -> Iterator[None]:
    with _termination_handler(signal.default_int_handler, enabled=enabled):
        yield


@contextmanager
def _finish_despite_termination(*, enabled: bool) -> Iterator[None]:
    with _termination_handler(signal.SIG_IGN, enabled=enabled):
        yield


@contextmanager
def _termination_handler(handler: TerminationHandler, *, enabled: bool) -> Iterator[None]:
    if not enabled or threading.current_thread() is not threading.main_thread():
        yield
        return
    previous = signal.signal(signal.SIGTERM, handler)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)
