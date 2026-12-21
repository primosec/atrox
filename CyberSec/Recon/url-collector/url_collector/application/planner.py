from __future__ import annotations

from url_collector.application.contracts import ArchiveSource, ExportWriter, TextFileReader
from url_collector.application.options import MAX_INPUT_BYTES, MAX_URLS, CollectionOptions
from url_collector.domain.result import CollectionPlan, PlannedSource, SourceKind

NO_SCOPE_NOTE = "Sem --domain: todas as URLs http e https do arquivo são mantidas, de qualquer host"


def build_plan(
    options: CollectionOptions, reader: TextFileReader, archive: ArchiveSource, exporter: ExportWriter
) -> CollectionPlan:
    scope = options.scope()
    sources: list[PlannedSource] = []
    if options.input_path is not None:
        reader.check(options.input_path)
        sources.append(PlannedSource(SourceKind.FILE, str(options.input_path)))
    if options.wayback and scope is not None:
        sources.append(PlannedSource(SourceKind.WAYBACK, archive.query_url(scope, limit=options.wayback_limit)))
    if options.export_dir is not None:
        exporter.check(options.export_dir)
    return CollectionPlan(
        sources=tuple(sources),
        scope=scope,
        max_input_bytes=MAX_INPUT_BYTES,
        max_urls=MAX_URLS,
        wayback_limit=options.wayback_limit,
        wayback_timeout=options.wayback_timeout,
        export_dir=options.export_dir,
        notes=() if scope is not None else (NO_SCOPE_NOTE,),
    )
