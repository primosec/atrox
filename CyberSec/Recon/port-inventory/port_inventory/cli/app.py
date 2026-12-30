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

from port_inventory.application.options import InventoryOptions
from port_inventory.application.service import InventoryService
from port_inventory.cli.arguments import build_parser
from port_inventory.composition import create_inventory_service
from port_inventory.domain.errors import InventoryError
from port_inventory.domain.ports import parse_ports
from port_inventory.domain.result import InventoryResult
from port_inventory.domain.services import PortSet
from port_inventory.domain.target import parse_target
from port_inventory.reports.atrox_result import RESULT_FILE_VARIABLE, write_result_file
from port_inventory.reports.json_report import render_json, render_plan_json
from port_inventory.reports.text_report import render_plan, render_text

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID = 2
EXIT_INTERRUPTED = 3
ServiceFactory = Callable[[], InventoryService]
TerminationHandler = Callable[[int, FrameType | None], object] | signal.Handlers


def run(
    argv: Sequence[str],
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    service_factory: ServiceFactory = create_inventory_service,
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
    json_output = arguments.format == "json"
    try:
        target = parse_target(arguments.target)
        options = _options(arguments)
        service = service_factory()
        plan = service.plan(target, options)
        if arguments.plan:
            out.write(render_plan_json(plan) if json_output else render_plan(plan))
            return EXIT_OK
        if not json_output:
            out.write(render_plan(plan) + "\n")
            out.flush()
        with _interrupt_on_termination(enabled=handle_signals):
            result = service.inventory(target, options)
    except InventoryError as error:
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


def _options(arguments: argparse.Namespace) -> InventoryOptions:
    return InventoryOptions(
        port_set=PortSet(arguments.port_set),
        ports=parse_ports(arguments.ports) if arguments.ports is not None else (),
        rate=arguments.rate,
        timeout_ms=arguments.timeout_ms,
        banner=arguments.banner,
        authorized_public=arguments.authorized_public,
    )


def _exit_code(result: InventoryResult) -> int:
    if result.interrupted:
        return EXIT_INTERRUPTED
    return EXIT_OK if result.succeeded else EXIT_FAILED


def _deliver_result_file(result: InventoryResult, environment: Mapping[str, str], err: TextIO) -> None:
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
