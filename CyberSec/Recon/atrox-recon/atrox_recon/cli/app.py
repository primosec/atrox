from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import FrameType
from typing import TextIO

from atrox_recon.application.cancellation import CancellationToken
from atrox_recon.application.options import ReconOptions
from atrox_recon.application.service import LOGGER_NAME, ReconService
from atrox_recon.cli.arguments import build_parser, split_list
from atrox_recon.cli.console import render_plan, render_plan_json, render_report_paths
from atrox_recon.composition import create_recon_service
from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.errors import ReconError
from atrox_recon.domain.modules import ModuleStatus
from atrox_recon.domain.result import ReconResult
from atrox_recon.domain.target import parse_target
from atrox_recon.reports.formats import ALL_FORMATS, ReportFormat
from atrox_recon.reports.json_report import render_json
from atrox_recon.reports.text_report import render_text
from atrox_recon.reports.writer import ReportWriter, default_report_directory

EXIT_OK = 0
EXIT_PARTIAL = 1
EXIT_INVALID = 2
EXIT_CANCELLED = 3
LOG_FORMAT = "%(levelname)s %(name)s: %(message)s"
VERBOSITY_LEVELS = (logging.WARNING, logging.INFO, logging.DEBUG)
HANDLED_SIGNALS = (signal.SIGINT, signal.SIGTERM)
ServiceFactory = Callable[[ReconConfig, str | None, logging.Logger], ReconService]


def run(
    argv: Sequence[str],
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    service_factory: ServiceFactory = create_recon_service,
    environment: Mapping[str, str] | None = None,
    home: Path | None = None,
    handle_signals: bool = True,
) -> int:
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    parser = build_parser()
    arguments = parser.parse_args(list(argv))
    if arguments.target is None:
        out.write(parser.format_help())
        return EXIT_OK
    with _logging_to(err, arguments.verbose) as logger:
        try:
            target = parse_target(arguments.target)
            options = build_options(arguments)
            service = service_factory(build_config(arguments), arguments.resolver, logger)
            plan = service.plan(target, options)
        except ReconError as error:
            err.write(f"Erro: {error}\n")
            return EXIT_INVALID
        json_output = arguments.format == "json"
        if arguments.plan:
            out.write(render_plan_json(target, plan) if json_output else render_plan(target, plan))
            return EXIT_OK
        if not json_output:
            out.write(render_plan(target, plan) + "\n")
            out.flush()
        token = CancellationToken(service.config.budget_seconds)
        with _cancel_on_signals(token, enabled=handle_signals):
            result = service.analyze(target, options, token)
            paths, report_error = _write_reports(arguments, result, environment or os.environ, home or Path.home())
            out.write(render_json(result) if json_output else render_text(result))
            if not json_output:
                out.write(render_report_paths(paths))
            out.flush()
        if report_error:
            err.write(f"Erro ao gravar relatórios: {report_error}\n")
        return exit_code(result, report_failed=bool(report_error))


def build_options(arguments: argparse.Namespace) -> ReconOptions:
    skipped = set(arguments.skip)
    subdomains = (*arguments.subdomain, *split_list(arguments.subdomains))
    return ReconOptions(
        dns="dns" not in skipped,
        rdap="rdap" not in skipped,
        ip="ip" not in skipped,
        subdomains=tuple(dict.fromkeys(subdomains)),
        passive_sources=arguments.passive_sources,
        tls=arguments.tls,
        tls_inspect_invalid=arguments.tls_inspect_invalid,
        http=arguments.http,
    )


def build_config(arguments: argparse.Namespace) -> ReconConfig:
    config = ReconConfig()
    if arguments.timeout is not None:
        config = replace(config, query_timeout=float(arguments.timeout))
    if arguments.budget is not None:
        config = replace(config, budget_seconds=float(arguments.budget))
    return config


def exit_code(result: ReconResult, *, report_failed: bool = False) -> int:
    status = result.status
    if status is ModuleStatus.CANCELLED:
        return EXIT_CANCELLED
    if status is ModuleStatus.OK and not report_failed:
        return EXIT_OK
    return EXIT_PARTIAL


def _write_reports(
    arguments: argparse.Namespace,
    result: ReconResult,
    environment: Mapping[str, str],
    home: Path,
) -> tuple[tuple[Path, ...], str]:
    if arguments.no_report:
        return (), ""
    directory = arguments.output_dir or default_report_directory(environment, home)
    formats = tuple(ReportFormat(value) for value in arguments.report_format) or ALL_FORMATS
    try:
        return ReportWriter(directory.expanduser().absolute()).write(result, formats), ""
    except (OSError, ReconError) as error:
        return (), str(error)


@contextmanager
def _logging_to(stream: TextIO, verbosity: int) -> Iterator[logging.Logger]:
    logger = logging.getLogger(LOGGER_NAME)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    previous_level = logger.level
    logger.setLevel(VERBOSITY_LEVELS[min(verbosity, len(VERBOSITY_LEVELS) - 1)])
    logger.addHandler(handler)
    try:
        yield logger
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous_level)


@contextmanager
def _cancel_on_signals(token: CancellationToken, *, enabled: bool) -> Iterator[None]:
    if not enabled or threading.current_thread() is not threading.main_thread():
        yield
        return

    def cancel(_signal_number: int, _frame: FrameType | None) -> None:
        token.cancel()

    previous = {number: signal.signal(number, cancel) for number in HANDLED_SIGNALS}
    try:
        yield
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
