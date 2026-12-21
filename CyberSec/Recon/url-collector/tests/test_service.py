from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests.fakes import FakeArchive, build_service, write_input
from url_collector.application.options import MAX_URLS, CollectionOptions
from url_collector.domain.errors import ExportError, InputFileError, InvalidInputError, NetworkError
from url_collector.domain.intake import Discard
from url_collector.domain.result import SourceKind, SourceStatus

SAMPLE = """
https://example.com/
https://example.com/admin/?id=1&token=SEGREDO
https://www.example.com/app.js
https://outro.test/
"""


def test_file_only_never_touches_the_archive(tmp_path: Path) -> None:
    archive = FakeArchive(["https://example.com/never"])
    options = CollectionOptions(input_path=write_input(tmp_path, SAMPLE), domain="example.com")

    result = build_service(archive).collect(options)

    assert archive.calls == []
    assert not result.plan.uses_network
    assert result.organization.urls == ("https://example.com/", "https://example.com/admin/?id=1&token=***")
    assert result.intake.count(Discard.OUT_OF_SCOPE) == 2
    assert [report.status for report in result.sources] == [SourceStatus.OK]
    assert result.succeeded
    assert not result.degraded


def test_file_and_archive_are_merged_and_deduplicated(tmp_path: Path) -> None:
    archive = FakeArchive(["http://example.com:80/", "https://example.com/", "https://www.example.com/app.js"])
    options = CollectionOptions(
        input_path=write_input(tmp_path, SAMPLE),
        domain="Example.com",
        include_subdomains=True,
        wayback=True,
        wayback_limit=10,
        wayback_timeout=30,
    )

    result = build_service(archive).collect(options)

    assert archive.calls == [("example.com", True, 10, 30)]
    file_report, archive_report = result.sources
    assert (file_report.candidates, file_report.accepted) == (4, 3)
    assert (archive_report.kind, archive_report.candidates, archive_report.accepted) == (SourceKind.WAYBACK, 3, 1)
    assert result.intake.count(Discard.DUPLICATE) == 2
    assert len(result.organization.entries) == 4


def test_archive_failure_keeps_the_file_result(tmp_path: Path) -> None:
    archive = FakeArchive(error=NetworkError("web.archive.org respondeu HTTP 503"))
    options = CollectionOptions(input_path=write_input(tmp_path, SAMPLE), domain="example.com", wayback=True)

    result = build_service(archive).collect(options)

    assert result.sources[1].status is SourceStatus.FAILED
    assert "HTTP 503" in result.sources[1].detail
    assert result.succeeded
    assert result.degraded


def test_archive_limit_and_truncation_are_reported() -> None:
    archive = FakeArchive(["https://example.com/a", "https://example.com/b"], truncated=True)
    options = CollectionOptions(domain="example.com", wayback=True, wayback_limit=2)

    report = build_service(archive).collect(options).sources[0]

    assert report.status is SourceStatus.TRUNCATED
    assert "limite de bytes" in report.detail
    assert "limite de 2 linhas" in report.detail


def test_interruption_keeps_what_was_collected(tmp_path: Path) -> None:
    def interrupt() -> None:
        raise KeyboardInterrupt

    archive = FakeArchive(on_collect=interrupt)
    options = CollectionOptions(input_path=write_input(tmp_path, SAMPLE), domain="example.com", wayback=True)

    result = build_service(archive).collect(options)

    assert result.interrupted
    assert [report.status for report in result.sources] == [SourceStatus.OK, SourceStatus.INTERRUPTED]
    assert len(result.organization.entries) == 2


def test_large_file_is_read_partially(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("url_collector.application.planner.MAX_INPUT_BYTES", 40)
    path = write_input(tmp_path, "https://example.com/1\nhttps://example.com/2\nhttps://example.com/3\n")

    result = build_service().collect(CollectionOptions(input_path=path))

    assert result.sources[0].status is SourceStatus.TRUNCATED
    assert "limite de leitura" in result.sources[0].detail
    assert result.organization.urls == ("https://example.com/1",)


def test_url_limit_counts_the_rest(tmp_path: Path) -> None:
    text = "".join(f"https://example.com/{index}\n" for index in range(MAX_URLS + 5))

    result = build_service().collect(CollectionOptions(input_path=write_input(tmp_path, text)))

    assert len(result.organization.entries) == MAX_URLS
    assert result.intake.count(Discard.OVER_LIMIT) == 5


def test_export_writes_the_masked_list(tmp_path: Path) -> None:
    export_dir = tmp_path / "saida"
    export_dir.mkdir()
    options = CollectionOptions(input_path=write_input(tmp_path, SAMPLE), domain="example.com", export_dir=export_dir)

    result = build_service().collect(options)

    assert result.export is not None
    assert result.export.succeeded
    exported = Path(result.export.path)
    assert exported.name == "urls-example.com-20261221-120000.txt"
    assert exported.read_text(encoding="utf-8") == ("https://example.com/\nhttps://example.com/admin/?id=1&token=***\n")
    assert "SEGREDO" not in exported.read_text(encoding="utf-8")


def test_export_is_skipped_when_nothing_was_found(tmp_path: Path) -> None:
    options = CollectionOptions(input_path=write_input(tmp_path, "nada aqui"), export_dir=tmp_path)

    result = build_service().collect(options)

    assert result.export is not None
    assert not result.export.succeeded
    assert "nenhuma URL" in result.export.error
    assert list(tmp_path.glob("urls-*")) == []


@pytest.mark.parametrize(
    ("options", "error", "message"),
    [
        ({}, InvalidInputError, "pelo menos uma fonte"),
        ({"wayback": True}, InvalidInputError, "exige o domínio"),
        ({"input_path": Path("x"), "include_subdomains": True}, InvalidInputError, "--subdomains"),
        ({"wayback": True, "domain": "x.com", "wayback_limit": 0}, InvalidInputError, "fora da faixa"),
        ({"wayback": True, "domain": "x.com", "wayback_timeout": 121}, InvalidInputError, "fora da faixa"),
    ],
)
def test_invalid_options(options: dict[str, Any], error: type[Exception], message: str) -> None:
    with pytest.raises(error, match=message):
        CollectionOptions(**options)


def test_plan_checks_paths_without_reading_or_querying(tmp_path: Path) -> None:
    archive = FakeArchive()
    service = build_service(archive)

    with pytest.raises(InputFileError, match="não encontrado"):
        service.plan(CollectionOptions(input_path=tmp_path / "falta.txt"))
    with pytest.raises(ExportError):
        service.plan(CollectionOptions(domain="example.com", wayback=True, export_dir=tmp_path / "falta"))
    plan = service.plan(CollectionOptions(domain="example.com", wayback=True, wayback_limit=7))

    assert archive.calls == []
    assert plan.uses_network
    assert plan.sources[0].location.endswith("limit=7")


def test_plan_without_domain_explains_the_missing_scope(tmp_path: Path) -> None:
    plan = build_service().plan(CollectionOptions(input_path=write_input(tmp_path, "")))

    assert plan.scope is None
    assert "Sem --domain" in plan.notes[0]
