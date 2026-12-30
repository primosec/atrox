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

from url_collector.application.options import CollectionOptions
from url_collector.application.service import CollectorService
from url_collector.cli.arguments import build_parser
from url_collector.composition import create_collector_service
from url_collector.domain.errors import CollectorError
from url_collector.domain.result import CollectionResult
from url_collector.reports.atrox_result import RESULT_FILE_VARIABLE, write_result_file
from url_collector.reports.json_report import render_json, render_plan_json
from url_collector.reports.text_report import render_plan, render_text

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID = 2
EXIT_INTERRUPTED = 3
ServiceFactory = Callable[[], CollectorService]
TerminationHandler = Callable[[int, FrameType | None], object] | signal.Handlers


def run(
    argv: Sequence[str],
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    service_factory: ServiceFactory = create_collector_service,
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
        options = _options(arguments)
        service = service_factory()
        plan = service.plan(options)
        if arguments.plan:
            out.write(render_plan_json(plan) if json_output else render_plan(plan))
            return EXIT_OK
        if not json_output:
            out.write(render_plan(plan) + "\n")
            out.flush()
        with _interrupt_on_termination(enabled=handle_signals):
            result = service.collect(options)
    except CollectorError as error:
        err.write(f"Erro: {error}\n")
        return EXIT_INVALID
    except KeyboardInterrupt:
        err.write("Interrompido antes de haver resultado\n")
        return EXIT_INTERRUPTED
    with _finish_despite_termination(enabled=handle_signals):
        out.write(render_json(result) if json_output else render_text(result))
        out.flush()
        _deliver_result_file(result, environment if environment is not None else os.environ, err)
    return _exit_code(result)


def _options(arguments: argparse.Namespace) -> CollectionOptions:
    return CollectionOptions(
        input_path=arguments.input,
        domain=arguments.domain,
        include_subdomains=arguments.subdomains,
        wayback=arguments.wayback,
        wayback_limit=arguments.wayback_limit,
        wayback_timeout=arguments.wayback_timeout,
        export_dir=arguments.export_dir,
    )


def _exit_code(result: CollectionResult) -> int:
    if result.interrupted:
        return EXIT_INTERRUPTED
    return EXIT_OK if result.succeeded else EXIT_FAILED


def _deliver_result_file(result: CollectionResult, environment: Mapping[str, str], err: TextIO) -> None:
    destination = environment.get(RESULT_FILE_VARIABLE)
    if not destination:
        return
    try:
        write_result_file(result, Path(destination))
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
