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

from tech_fingerprint.application.options import KIB, FingerprintOptions
from tech_fingerprint.application.service import FingerprintService
from tech_fingerprint.cli.arguments import build_parser
from tech_fingerprint.composition import create_fingerprint_service
from tech_fingerprint.domain.errors import FingerprintError
from tech_fingerprint.domain.result import FingerprintResult
from tech_fingerprint.domain.target import parse_target
from tech_fingerprint.reports.atrox_result import RESULT_FILE_VARIABLE, write_result_file
from tech_fingerprint.reports.json_report import render_json, render_plan_json
from tech_fingerprint.reports.text_report import render_plan, render_text

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID = 2
EXIT_INTERRUPTED = 3
ServiceFactory = Callable[[], FingerprintService]
TerminationHandler = Callable[[int, FrameType | None], object] | signal.Handlers


def run(
    argv: Sequence[str],
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    service_factory: ServiceFactory = create_fingerprint_service,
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
        options = FingerprintOptions(
            timeout=float(arguments.timeout),
            max_bytes=arguments.max_kb * KIB,
            max_redirects=arguments.max_redirects,
            verify_tls=not arguments.tls_no_verify,
        )
        service = service_factory()
        plan = service.plan(target, options)
    except FingerprintError as error:
        err.write(f"Erro: {error}\n")
        return EXIT_INVALID
    json_output = arguments.format == "json"
    if arguments.plan:
        out.write(render_plan_json(plan, target.url) if json_output else render_plan(target, plan))
        return EXIT_OK
    if not json_output:
        out.write(render_plan(target, plan) + "\n")
        out.flush()
    try:
        with _interrupt_on_termination(enabled=handle_signals):
            result = service.fingerprint(target, options)
    except KeyboardInterrupt:
        err.write("Interrompido antes de concluir a análise\n")
        return EXIT_INTERRUPTED
    with _finish_despite_termination(enabled=handle_signals):
        out.write(render_json(result) if json_output else render_text(result))
        out.flush()
        _deliver_result_file(result, environment if environment is not None else os.environ, err)
    return EXIT_OK if result.succeeded else EXIT_FAILED


def _deliver_result_file(result: FingerprintResult, environment: Mapping[str, str], err: TextIO) -> None:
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
