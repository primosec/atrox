from __future__ import annotations

from exposure_report.application.contracts import JsonDirectory, ReportWriter
from exposure_report.application.options import ReportOptions
from exposure_report.domain.report import ReportPlan
from exposure_report.domain.text import printable

MAX_SHOWN_PATH = 300


def build_plan(options: ReportOptions, directory: JsonDirectory, writer: ReportWriter) -> ReportPlan:
    limits = options.limits()
    directory.check(options.input_dir)
    if options.output_dir is not None:
        writer.check(options.output_dir)
    listing = directory.list(
        options.input_dir, max_files=limits.max_files, max_depth=limits.max_depth, max_entries=limits.max_entries
    )
    return ReportPlan(
        input_dir=options.input_dir,
        input_display=printable(str(options.input_dir), MAX_SHOWN_PATH),
        files=listing.files,
        skipped=listing.skipped,
        other_files=listing.other_files,
        output_dir=options.output_dir,
        output_display=printable(str(options.output_dir), MAX_SHOWN_PATH) if options.output_dir else "",
        title=options.title.strip(),
        min_severity=options.min_severity,
        max_age_days=options.max_age_days,
        limits=limits,
    )
