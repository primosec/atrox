from __future__ import annotations

import os
import signal
import sys
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from types import FrameType
from typing import TextIO

from asn_explorer.application.options import ExplorerOptions
from asn_explorer.application.service import ExplorerService
from asn_explorer.cli.arguments import build_parser
from asn_explorer.composition import create_explorer_service
from asn_explorer.domain.errors import ExplorerError
from asn_explorer.domain.result import ExplorationResult
from asn_explorer.domain.target import parse_target
from asn_explorer.reports.atrox_result import RESULT_FILE_VARIABLE, write_result_file
from asn_explorer.reports.json_report import render_json, render_plan_json
from asn_explorer.reports.text_report import render_plan, render_text

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID = 2
EXIT_INTERRUPTED = 3
ServiceFactory = Callable[[], ExplorerService]
TerminationHandler = Callable[[int, FrameType | None], object] | signal.Handlers


def run(
    argv: Sequence[str],
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    service_factory: ServiceFactory = create_explorer_service,
    environment: Mapping[str, str] | None = None,
    handle_signals: bool = True,
) -> int:
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    parser = build_parser()
    arguments = parser.parse_args(list(argv))
    if arguments.target is None:
        out.write(parser.format_help())
        return EXIT_OK
    try:
        target = parse_target(arguments.target)
        options = ExplorerOptions(
            timeout=float(arguments.timeout),
            max_prefixes=arguments.max_prefixes,
            max_neighbours=arguments.max_neighbours,
            include_routing=not arguments.registry_only,
        )
        service = service_factory()
        plan = service.plan(target, options)
    except ExplorerError as error:
        err.write(f"Erro: {error}\n")
        return EXIT_INVALID
    json_output = arguments.format == "json"
    if arguments.plan:
        out.write(render_plan_json(target, plan) if json_output else render_plan(target, plan))
        return EXIT_OK
    if not json_output:
        out.write(render_plan(target, plan) + "\n")
        out.flush()
    try:
        with _interrupt_on_termination(enabled=handle_signals):
            result = service.explore(target, options)
    except KeyboardInterrupt:
        err.write("Interrompido antes de concluir as consultas\n")
        return EXIT_INTERRUPTED
    limits = {"max_prefixes": options.max_prefixes, "max_neighbours": options.max_neighbours}
    with _finish_despite_termination(enabled=handle_signals):
        out.write(render_json(result, **limits) if json_output else render_text(result, **limits))
        out.flush()
        _deliver_result_file(result, options, environment if environment is not None else os.environ, err)
    return EXIT_OK if result.succeeded else EXIT_FAILED


def _deliver_result_file(
    result: ExplorationResult, options: ExplorerOptions, environment: Mapping[str, str], err: TextIO
) -> None:
    destination = environment.get(RESULT_FILE_VARIABLE)
    if not destination:
        return
    try:
        write_result_file(
            result, Path(destination), max_prefixes=options.max_prefixes, max_neighbours=options.max_neighbours
        )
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
