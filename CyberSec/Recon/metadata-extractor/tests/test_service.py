from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from metadata_extractor.application.options import ExtractionOptions
from metadata_extractor.application.planner import build_plan
from metadata_extractor.application.service import ExtractionService
from metadata_extractor.domain.errors import InvalidTargetError
from metadata_extractor.domain.file_types import FileType
from metadata_extractor.domain.privacy import FindingKind
from metadata_extractor.domain.report import FileStatus, PlanLimits, PlannedAction, TargetKind
from metadata_extractor.infrastructure.local_filesystem import LocalFileSystem
from tests import builders
from tests.fakes import FakeClock, InterruptingReader, SpyFileSystem, build_service


def test_plan_lists_files_without_opening_them(sample_folder: Path) -> None:
    files = SpyFileSystem()

    plan = build_service(files).plan(sample_folder)

    assert [item.display for item in plan.files] == ["foto.jpg", "leia.txt", "proposta.docx", "relatorio.pdf"]
    assert all(item.action is PlannedAction.READ for item in plan.files)
    assert plan.kind is TargetKind.DIRECTORY
    assert files.reads == []


def test_extract_folder(sample_folder: Path) -> None:
    result = build_service().extract(sample_folder)
    reports = {item.display: item for item in result.files}

    assert result.succeeded
    assert result.read_count == 4
    assert reports["foto.jpg"].positions[0].label == "-25.430000, -49.270000"
    assert reports["proposta.docx"].detected is FileType.DOCX
    assert reports["leia.txt"].status is FileStatus.UNSUPPORTED
    assert reports["leia.txt"].sha256 is not None
    kinds = {finding.kind for finding in reports["proposta.docx"].findings}
    assert {FindingKind.USER_NAME, FindingKind.REVISIONS, FindingKind.COMMENTS, FindingKind.NAMES} <= kinds
    assert result.duration_seconds == 0


def test_single_file_target(tmp_path: Path) -> None:
    path = tmp_path / "foto.jpeg"
    path.write_bytes(builders.photo_jpeg())

    result = build_service().extract(path, expected=TargetKind.FILE)

    assert result.plan.kind is TargetKind.FILE
    assert result.files[0].display == "foto.jpeg"
    assert len(result.files[0].sha256 or "") == 64


def test_expected_kind_is_enforced(tmp_path: Path) -> None:
    with pytest.raises(InvalidTargetError, match="pasta"):
        build_service().plan(tmp_path, expected=TargetKind.FILE)
    with pytest.raises(InvalidTargetError, match="não existe"):
        build_service().plan(tmp_path / "nada")


def test_time_budget_returns_partial_result(sample_folder: Path) -> None:
    service = build_service(clock=FakeClock(step=4))

    result = service.extract(sample_folder, ExtractionOptions(budget_seconds=10))

    assert result.out_of_time
    assert 0 < len(result.files) < 4
    assert result.unprocessed == 4 - len(result.files)


def test_total_bytes_limit(sample_folder: Path) -> None:
    limits = PlanLimits(
        max_files=10,
        max_depth=1,
        max_size_bytes=1_024 * 1_024,
        max_total_bytes=2_000,
        max_entries=100,
        budget_seconds=10,
    )
    service = build_service()

    result = service.run(build_plan(LocalFileSystem(), sample_folder, limits))

    assert result.out_of_bytes
    assert result.unprocessed > 0


def test_interruption_keeps_what_was_analyzed(sample_folder: Path) -> None:
    service = ExtractionService(SpyFileSystem(), InterruptingReader(after=1), FakeClock())

    result = service.extract(sample_folder)

    assert result.interrupted
    assert [item.display for item in result.files] == ["foto.jpg", "leia.txt"]


def test_empty_folder_is_a_failure(tmp_path: Path) -> None:
    result = build_service().extract(tmp_path)

    assert not result.succeeded
    assert result.files == ()


@pytest.mark.skipif(sys.platform == "win32" or os.geteuid() == 0, reason="permissões do POSIX sem root")
def test_unreadable_file_is_reported(tmp_path: Path) -> None:
    locked = tmp_path / "trancado.pdf"
    locked.write_bytes(b"%PDF-1.7\n")
    locked.chmod(0)
    try:
        result = build_service().extract(tmp_path)
    finally:
        locked.chmod(0o600)

    assert result.files[0].status is FileStatus.UNREADABLE
    assert "Não foi possível ler" in result.files[0].notes[0]
    assert not result.succeeded


def test_file_that_grows_after_the_plan_is_treated_as_too_large(tmp_path: Path) -> None:
    path = tmp_path / "cresce.png"
    path.write_bytes(builders.png_bytes([]))
    service = build_service()
    plan = service.plan(path, ExtractionOptions(max_size_mib=1))
    path.write_bytes(builders.png_bytes([]) + b"\x00" * (1_024 * 1_024))

    result = service.run(plan)

    assert result.files[0].status is FileStatus.TOO_LARGE
    assert result.files[0].detected is FileType.PNG


def test_extension_mismatch_is_noted(tmp_path: Path) -> None:
    (tmp_path / "nota.pdf").write_bytes(builders.photo_jpeg())

    report = build_service().extract(tmp_path).files[0]

    assert report.expected_type is FileType.PDF
    assert report.notes[0] == "A extensão .pdf indica documento PDF, mas o conteúdo é imagem JPEG."


def test_empty_file_is_reported_as_empty_not_as_disguised(tmp_path: Path) -> None:
    (tmp_path / "modelo.odt").write_bytes(b"")

    report = build_service().extract(tmp_path).files[0]

    assert report.status is FileStatus.EMPTY
    assert report.notes == ()
    assert report.findings == ()


def test_media_is_a_documented_limitation(tmp_path: Path) -> None:
    (tmp_path / "video.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 32)

    report = build_service().extract(tmp_path).files[0]

    assert report.status is FileStatus.UNSUPPORTED
    assert "Áudio e vídeo" in report.notes[0]


def test_unrecognized_content_with_known_extension_is_noted(tmp_path: Path) -> None:
    (tmp_path / "falso.docx").write_bytes(b"texto comum")

    report = build_service().extract(tmp_path).files[0]

    assert (
        report.notes[0]
        == "A extensão .docx indica documento Word (OOXML), mas o conteúdo não tem assinatura reconhecida."
    )
