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

from network_mapper.application.options import MapOptions
from network_mapper.application.service import NetworkMapService
from network_mapper.cli.arguments import build_parser
from network_mapper.composition import create_map_service
from network_mapper.domain.errors import InvalidTargetError, MapperError
from network_mapper.domain.result import MapResult
from network_mapper.domain.target import MapTarget, parse_target
from network_mapper.reports.atrox_result import RESULT_FILE_VARIABLE, write_result_file
from network_mapper.reports.json_report import render_json, render_plan_json
from network_mapper.reports.text_report import render_plan, render_text

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID = 2
EXIT_INTERRUPTED = 3
MISSING_TARGET = "Informe o alvo (rede privada ou IP) ou use --local"
BOTH_TARGETS = "Use um alvo ou --local, não os dois"
ServiceFactory = Callable[[], NetworkMapService]
TerminationHandler = Callable[[int, FrameType | None], object] | signal.Handlers


def run(
    argv: Sequence[str],
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    service_factory: ServiceFactory = create_map_service,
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
        target = _target(arguments, service)
        plan = service.plan(target, options)
        if arguments.plan:
            out.write(render_plan_json(plan) if json_output else render_plan(plan))
            return EXIT_OK
        if not json_output:
            out.write(render_plan(plan) + "\n")
            out.flush()
        with _interrupt_on_termination(enabled=handle_signals):
            result = service.map(target, options)
    except MapperError as error:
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


def _target(arguments: argparse.Namespace, service: NetworkMapService) -> MapTarget:
    if arguments.local and arguments.target is not None:
        raise InvalidTargetError(BOTH_TARGETS)
    if arguments.local:
        return service.local_target()
    if arguments.target is None:
        raise InvalidTargetError(MISSING_TARGET)
    return parse_target(arguments.target)


def _options(arguments: argparse.Namespace) -> MapOptions:
    return MapOptions(rate=arguments.rate, timeout_ms=arguments.timeout_ms, names=arguments.names)


def _exit_code(result: MapResult) -> int:
    if result.interrupted:
        return EXIT_INTERRUPTED
    return EXIT_OK if result.succeeded else EXIT_FAILED


def _deliver_result_file(result: MapResult, environment: Mapping[str, str], err: TextIO) -> None:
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
