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

from metadata_extractor.application.options import ExtractionOptions
from metadata_extractor.application.service import ExtractionService
from metadata_extractor.cli.arguments import build_parser
from metadata_extractor.composition import create_extraction_service
from metadata_extractor.domain.errors import ExtractionError, InvalidTargetError
from metadata_extractor.domain.report import ExtractionResult, TargetKind
from metadata_extractor.reports.atrox_result import RESULT_FILE_VARIABLE, write_result_file
from metadata_extractor.reports.json_report import render_json, render_plan_json
from metadata_extractor.reports.text_report import render_plan, render_text

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID = 2
EXIT_INTERRUPTED = 3
ServiceFactory = Callable[[], ExtractionService]
MISSING_TARGET = "Informe o alvo: um caminho, --file=ARQUIVO ou --dir=PASTA"
TerminationHandler = Callable[[int, FrameType | None], object] | signal.Handlers


def run(
    argv: Sequence[str],
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    service_factory: ServiceFactory = create_extraction_service,
    environment: Mapping[str, str] | None = None,
    handle_signals: bool = True,
) -> int:
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    parser = build_parser()
    arguments = parser.parse_args(list(argv))
    if not argv:
        out.write(parser.format_help())
        return EXIT_OK
    json_output = arguments.format == "json"
    try:
        target, expected = _target(arguments)
        options = ExtractionOptions(arguments.max_files, arguments.max_depth, arguments.max_size_mib)
        service = service_factory()
        with _interrupt_on_termination(enabled=handle_signals):
            plan = service.plan(target, options, expected)
            if arguments.plan:
                out.write(render_plan_json(plan) if json_output else render_plan(plan))
                return EXIT_OK
            result = service.run(plan)
    except ExtractionError as error:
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


def _target(arguments: argparse.Namespace) -> tuple[Path, TargetKind | None]:
    given = [
        (value, kind)
        for value, kind in (
            (arguments.target, None),
            (arguments.file, TargetKind.FILE),
            (arguments.directory, TargetKind.DIRECTORY),
        )
        if value is not None
    ]
    if not given:
        raise InvalidTargetError(MISSING_TARGET)
    if len(given) > 1:
        raise InvalidTargetError("Informe um único alvo: caminho, --file ou --dir")
    value, kind = given[0]
    if not value.strip() or "\x00" in value:
        raise InvalidTargetError(MISSING_TARGET)
    return Path(value).absolute(), kind


def _exit_code(result: ExtractionResult) -> int:
    if result.interrupted:
        return EXIT_INTERRUPTED
    return EXIT_OK if result.succeeded else EXIT_FAILED


def _deliver_result_file(result: ExtractionResult, environment: Mapping[str, str], err: TextIO) -> None:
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
