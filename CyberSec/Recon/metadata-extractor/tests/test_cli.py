from __future__ import annotations

import io
import json
import os
import signal
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from metadata_extractor import TOOL_VERSION
from metadata_extractor.application.options import ExtractionOptions
from metadata_extractor.application.service import ExtractionService
from metadata_extractor.cli.app import EXIT_FAILED, EXIT_INTERRUPTED, EXIT_INVALID, EXIT_OK, run
from metadata_extractor.domain.fields import Extraction, FieldKind, GpsPosition, MetadataField
from metadata_extractor.domain.file_types import FileType
from metadata_extractor.domain.privacy import assess
from metadata_extractor.domain.report import ExtractionResult, FileReport, FileStatus
from metadata_extractor.reports.atrox_result import (
    MAX_VALUE_LENGTH,
    RESULT_FILE_VARIABLE,
    result_fields,
    write_result_file,
)
from metadata_extractor.reports.json_report import SCHEMA_VERSION, render_json
from metadata_extractor.reports.text_report import render_text
from tests import builders
from tests.fakes import START, FakeClock, InterruptingReader, SpyFileSystem, build_service

TOOL_ROOT = Path(__file__).resolve().parent.parent
ONE_MEBIBYTE = 1_048_576


def _run(
    argv: list[str],
    environment: dict[str, str] | None = None,
    service: ExtractionService | None = None,
    *,
    handle_signals: bool = False,
) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    chosen = service or build_service()
    code = run(
        argv,
        stdout=out,
        stderr=err,
        service_factory=lambda: chosen,
        environment=environment or {},
        handle_signals=handle_signals,
    )
    return code, out.getvalue(), err.getvalue()


def test_help_is_portuguese() -> None:
    code, out, _ = _run([])

    assert code == EXIT_OK
    assert out.startswith("Uso: metadata-extractor")
    assert "Códigos de saída" in out
    assert "show this help" not in out


def test_version() -> None:
    with pytest.raises(SystemExit) as caught:
        _run(["--version"])
    assert caught.value.code == 0


@pytest.mark.parametrize("argv", [["--format=json"], ["--plan"], ["a", "--file=b"], ["--file=  "]])
def test_target_is_required_and_unique(argv: list[str]) -> None:
    code, out, err = _run(argv)

    assert code == EXIT_INVALID
    assert out == ""
    assert err.startswith("Erro: Informe")


def test_wrong_kind_or_missing_target(tmp_path: Path) -> None:
    file = tmp_path / "a.txt"
    file.write_text("x", encoding="utf-8")

    for argv in ([f"--file={tmp_path}"], [f"--dir={file}"], [str(tmp_path / "nada")]):
        code, _, err = _run(argv)
        assert code == EXIT_INVALID
        assert err.startswith("Erro: ")


@pytest.mark.parametrize("argv", [["x", "--max-files=0"], ["x", "--max-depth=21"], ["x", "--max-size-mib=257"]])
def test_limits_are_validated(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        _run(argv)
    assert caught.value.code == EXIT_INVALID


def test_plan_never_opens_content(sample_folder: Path) -> None:
    files = SpyFileSystem()

    code, out, _ = _run([f"--dir={sample_folder}", "--plan"], service=build_service(files))

    assert code == EXIT_OK
    assert "Plano" in out
    assert "pela extensão: imagem JPEG  será lido" in out
    assert "nenhum, somente leitura de arquivos locais" in out
    assert files.reads == []


def test_plan_in_json(sample_folder: Path) -> None:
    _, out, _ = _run([str(sample_folder), "--plan", "--format=json"])

    document = json.loads(out)
    assert document["schema_version"] == SCHEMA_VERSION
    assert document["plan"]["files_total"] == 4
    assert document["plan"]["traffic"] == "none"
    assert document["plan"]["files"][0] == {
        "path": "foto.jpg",
        "size": len(builders.photo_jpeg()),
        "extension": ".jpg",
        "expected_type": "jpeg",
        "action": "read",
    }


def test_text_report(sample_folder: Path) -> None:
    code, out, _ = _run([str(sample_folder)])

    assert code == EXIT_OK
    assert out.startswith(f"ATROX Metadata Extractor {TOOL_VERSION}\nResumo")
    assert "Arquivo foto.jpg" in out
    assert "[alta] Coordenadas GPS: -25.430000, -49.270000" in out
    assert "Usuário do sistema (de um caminho): joao.silva" in out


def test_json_report(sample_folder: Path) -> None:
    code, out, _ = _run([f"--dir={sample_folder}", "--format=json"])

    document = json.loads(out)
    files = {item["path"]: item for item in document["files"]}
    assert code == EXIT_OK
    assert document["schema_version"] == 1
    assert document["status"] == "ok"
    assert document["target"]["kind"] == "directory"
    assert document["summary"]["files_read"] == 4
    assert document["summary"]["types"]["docx"] == 1
    assert files["foto.jpg"]["gps"][0]["latitude"] == -25.43
    assert files["foto.jpg"]["findings"][0]["severity"] == "high"
    assert files["leia.txt"]["status"] == "unsupported"
    assert set(files["proposta.docx"]["fields"][0]) == {"category", "kind", "label", "value", "source"}


def test_nothing_readable_exits_with_one(tmp_path: Path) -> None:
    code, out, _ = _run([str(tmp_path)])

    assert code == EXIT_FAILED
    assert "nenhum arquivo pôde ser lido" in out
    assert "Nenhum arquivo encontrado" in out


def test_result_file_is_private(sample_folder: Path, tmp_path: Path) -> None:
    path = tmp_path / "resultado.json"

    _run([str(sample_folder)], environment={RESULT_FILE_VARIABLE: str(path)})

    fields = json.loads(path.read_text(encoding="utf-8"))
    assert fields["Arquivos lidos"] == "4 de 4"
    assert fields["Coordenadas GPS"] == "foto.jpg: -25.430000, -49.270000"
    assert "joao.silva" in fields["Usuários e máquinas"]
    assert "Revisões controladas não aceitas" in fields["Comentários, revisões e conteúdo oculto"]
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.skipif(sys.platform == "win32", reason="O_NOFOLLOW do POSIX")
def test_result_file_does_not_follow_symlinks(sample_folder: Path, tmp_path: Path) -> None:
    secret = tmp_path / "segredo"
    secret.write_text("intacto", encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(secret)

    code, _, err = _run([str(sample_folder)], environment={RESULT_FILE_VARIABLE: str(link)})

    assert code == EXIT_OK
    assert "Aviso" in err
    assert secret.read_text(encoding="utf-8") == "intacto"


@pytest.mark.skipif(sys.platform == "win32", reason="SIGTERM do POSIX")
def test_sigterm_delivers_partial_result(sample_folder: Path) -> None:
    class TerminatingReader(InterruptingReader):
        def __init__(self) -> None:
            super().__init__(after=10, interrupt=None)

        def read(self, content: bytes, detected: FileType) -> Extraction:
            if self.calls == 1:
                os.kill(os.getpid(), signal.SIGTERM)
            return super().read(content, detected)

    service = ExtractionService(SpyFileSystem(), TerminatingReader(), FakeClock())
    previous = signal.getsignal(signal.SIGTERM)

    code, out, _ = _run([str(sample_folder), "--format=json"], service=service, handle_signals=True)

    document = json.loads(out)
    assert code == EXIT_INTERRUPTED
    assert document["status"] == "interrupted"
    assert 0 < document["summary"]["files_processed"] < 4
    assert signal.getsignal(signal.SIGTERM) == previous


def test_entrypoint_runs_as_a_process(sample_folder: Path) -> None:
    completed = subprocess.run(
        [sys.executable, "main.py", f"--file={sample_folder / 'foto.jpg'}", "--format=json"],
        cwd=TOOL_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert completed.returncode == EXIT_OK
    assert json.loads(completed.stdout)["files"][0]["type"] == "jpeg"


def _noisy_report(index: int) -> FileReport:
    fields = tuple(
        MetadataField(kind, f"Campo {number}", f"ção{index}-{number}-" + "é" * 290, "XMP")
        for number, kind in enumerate([FieldKind.PERSON, FieldKind.PATH, FieldKind.COMMENT, FieldKind.SERIAL] * 30)
    )
    return FileReport(
        display=f"pasta/{'ç' * 200}{index}.jpg",
        size=1_000,
        extension=".jpg",
        status=FileStatus.ANALYZED,
        detected=FileType.JPEG,
        sha256="a" * 64,
        fields=fields,
        positions=(GpsPosition(1.0, 2.0, "EXIF"),),
        findings=assess(fields),
        notes=("observação " * 20,),
    )


def test_worst_case_output_fits_the_atrox_limits(sample_folder: Path, tmp_path: Path) -> None:
    plan = build_service().plan(sample_folder, ExtractionOptions(max_files=500))
    result = ExtractionResult(plan, START, START, files=tuple(_noisy_report(index) for index in range(500)))

    assert len(render_text(result).encode()) < ONE_MEBIBYTE
    assert len(render_json(result).encode()) < ONE_MEBIBYTE
    assert "Arquivos sem detalhes (limite de saída)" in render_text(result)
    assert json.loads(render_json(result))["files"][-1]["details_omitted"] is True
    fields = result_fields(result)
    assert len(fields) <= 50
    assert all(len(name) <= 64 and len(str(value)) <= MAX_VALUE_LENGTH for name, value in fields.items())
    write_result_file(result, tmp_path / "r.json")
    assert (tmp_path / "r.json").stat().st_size < 65_536
