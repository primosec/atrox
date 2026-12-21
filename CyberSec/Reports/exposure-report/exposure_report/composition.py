from __future__ import annotations

from pathlib import Path

from exposure_report.application.service import ExposureReportService
from exposure_report.infrastructure.clock import SystemClock
from exposure_report.infrastructure.json_directory import LocalJsonDirectory
from exposure_report.infrastructure.report_file import PrivateReportWriter
from exposure_report.readers.registry import default_readers
from exposure_report.rendering.markdown_report import render_markdown

TOOL_ROOT = Path(__file__).resolve().parent.parent


def create_report_service() -> ExposureReportService:
    return ExposureReportService(
        LocalJsonDirectory(), PrivateReportWriter(TOOL_ROOT), default_readers(), render_markdown, SystemClock()
    )
