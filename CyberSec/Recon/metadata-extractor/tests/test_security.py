from __future__ import annotations

import io
import json
import os
import sys
import zipfile
import zlib
from pathlib import Path

import pytest

from metadata_extractor.application.contracts import EntryKind
from metadata_extractor.application.options import ExtractionOptions
from metadata_extractor.application.planner import build_plan
from metadata_extractor.composition import create_extraction_service
from metadata_extractor.domain.errors import InvalidTargetError, UnsafeContentError
from metadata_extractor.domain.fields import Extraction, FieldKind
from metadata_extractor.domain.file_types import detect_type
from metadata_extractor.domain.report import FileStatus, PlanLimits, SkipReason
from metadata_extractor.infrastructure.formats.reader import FormatMetadataReader
from metadata_extractor.infrastructure.formats.safe_xml import parse_xml
from metadata_extractor.infrastructure.formats.zip_container import MAX_MEMBERS, SafeZip
from metadata_extractor.infrastructure.local_filesystem import LocalFileSystem
from metadata_extractor.reports.atrox_result import result_fields
from metadata_extractor.reports.json_report import render_json
from metadata_extractor.reports.text_report import render_text
from tests import builders

DOCTYPE_CORE = (
    '<?xml version="1.0"?><!DOCTYPE r [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;">]>'
    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"'
    ' xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>&b;</dc:creator></cp:coreProperties>'
)


def _read(content: bytes) -> Extraction:
    return FormatMetadataReader().read(content, detect_type(content[:1_024]))


@pytest.mark.parametrize(
    "document",
    [
        b'<!DOCTYPE a [<!ENTITY x SYSTEM "file:///etc/passwd">]><a>&x;</a>',
        b"<!doctype a><a/>",
        b'<a><!ENTITY x "y"></a>',
        "<a>texto</a>".encode("utf-16"),
    ],
)
def test_xml_with_declarations_is_refused_before_parsing(document: bytes) -> None:
    with pytest.raises(UnsafeContentError):
        parse_xml(document)


def test_xml_size_and_depth_limits() -> None:
    with pytest.raises(UnsafeContentError):
        parse_xml(b"<a>" + b" " * 2_048 + b"</a>", limit=1_024)
    with pytest.raises(UnsafeContentError):
        parse_xml(b"<a>" * 300 + b"</a>" * 300)


def test_docx_with_doctype_keeps_reading_other_parts() -> None:
    extraction = _read(builders.docx_bytes({"docProps/core.xml": DOCTYPE_CORE}))

    assert any("DOCTYPE" in note for note in extraction.notes)
    assert "aaaaaaaaaa" not in json.dumps([field.value for field in extraction.fields])
    assert [field.value for field in extraction.fields if field.label == "Empresa"] == ["Empresa Exemplo Ltda"]


def test_jpeg_with_entity_in_xmp_keeps_exif() -> None:
    xmp = b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><!DOCTYPE x [<!ENTITY e "boom">]></x:xmpmeta>'
    tiff = builders.tiff_bytes([builders.ascii_tag(0x010F, "Canon")])

    extraction = _read(builders.jpeg_bytes(tiff, xmp))

    assert [field.value for field in extraction.fields] == ["Canon"]
    assert any("Bloco XMP ignorado" in note for note in extraction.notes)


def test_zip_member_with_suspicious_compression_ratio_is_refused() -> None:
    bomb = "<x>" + " " * (2 * 1_024 * 1_024) + "</x>"

    extraction = _read(builders.docx_bytes({"docProps/core.xml": bomb}))

    assert any("razão de compressão" in note for note in extraction.notes)


def test_zip_member_lying_about_size_is_cut_at_the_limit() -> None:
    archive = SafeZip(builders.zip_bytes({"grande.xml": "a" * 5_000}))

    with pytest.raises(UnsafeContentError):
        archive.read("grande.xml", limit=1_000)


def test_zip_with_too_many_members_is_refused() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for index in range(MAX_MEMBERS + 1):
            archive.writestr(f"{index}.txt", b"")

    extraction = _read(buffer.getvalue())

    assert any("membros" in note for note in extraction.notes)


def test_encrypted_zip_member_is_not_read() -> None:
    content = bytearray(builders.zip_bytes({"[Content_Types].xml": "<a/>", "docProps/core.xml": "<a/>"}))
    local_flags = content.index(b"PK\x03\x04") + 6
    content[local_flags] |= 1
    for position in range(len(content) - 4):
        if content[position : position + 4] == b"PK\x01\x02":
            content[position + 8] |= 1

    with pytest.raises(UnsafeContentError, match="cifrado"):
        SafeZip(bytes(content)).read("[Content_Types].xml")


def test_png_compressed_text_bomb_is_cut() -> None:
    bomb = zlib.compress(b"a" * (5 * 1_024 * 1_024))

    extraction = _read(builders.png_bytes([(b"zTXt", b"Comment\x00\x00" + bomb)]))

    assert extraction.fields == ()
    assert any("descomprimir" in note for note in extraction.notes)


def test_pdf_object_stream_bomb_is_cut() -> None:
    bomb = zlib.compress(b"0" * (9 * 1_024 * 1_024))
    content = (
        b"%PDF-1.7\n5 0 obj\n"
        + b"<< /Type /ObjStm /N 1 /First 4 /Filter /FlateDecode /Length %d >>\nstream\n" % len(bomb)
        + bomb
        + b"\nendstream\nendobj\ntrailer\n<< /Info 3 0 R >>\n%%EOF\n"
    )

    extraction = _read(content)

    assert extraction.fields[0].label == "Versão do formato PDF"
    assert any("Info" in note for note in extraction.notes)


def test_truncated_and_mutated_files_never_raise() -> None:
    samples = [
        builders.photo_jpeg(),
        builders.pdf_bytes({"Author": "A"}, xmp=builders.photo_xmp(), compressed_info=True),
        builders.png_bytes([(b"tEXt", b"Author\x00Zeca"), (b"eXIf", builders.tiff_bytes([]))]),
        builders.webp_bytes(b"Exif\x00\x00" + builders.tiff_bytes([builders.ascii_tag(0x013B, "x")])),
        builders.docx_bytes(),
        builders.odt_bytes(),
    ]
    for sample in samples:
        for end in range(0, len(sample), max(1, len(sample) // 40)):
            _read(sample[:end])
        for position in range(0, len(sample), max(1, len(sample) // 60)):
            mutated = bytearray(sample)
            mutated[position] ^= 0xFF
            _read(bytes(mutated))


def test_control_characters_never_reach_the_outputs(tmp_path: Path) -> None:
    tiff = builders.tiff_bytes([builders.ascii_tag(0x013B, "nome\x1b[31m\u202eexe.txt")])
    (tmp_path / "foto\x1b.jpg").write_bytes(builders.jpeg_bytes(tiff, comment=b"linha1\nlinha2\x07"))

    result = create_extraction_service().extract(tmp_path)
    outputs = [render_text(result), render_json(result), json.dumps(result_fields(result), ensure_ascii=False)]

    for output in outputs:
        assert "\x1b" not in output
        assert "\u202e" not in output
        assert "\x07" not in output
    assert "nome\\x1b[31m\\u202eexe.txt" in outputs[0]
    assert "foto\\x1b.jpg" in outputs[0]


@pytest.mark.skipif(sys.platform == "win32", reason="links simbólicos do POSIX")
def test_symlinks_are_never_followed(tmp_path: Path) -> None:
    secret = tmp_path / "fora" / "segredo.jpg"
    secret.parent.mkdir()
    secret.write_bytes(builders.photo_jpeg())
    folder = tmp_path / "alvo"
    folder.mkdir()
    (folder / "link.jpg").symlink_to(secret)
    (folder / "pasta-link").symlink_to(secret.parent, target_is_directory=True)

    result = create_extraction_service().extract(folder)

    assert result.files == ()
    assert result.plan.skipped_counts == {SkipReason.SYMLINK: 2}
    with pytest.raises(InvalidTargetError, match="link simbólico"):
        create_extraction_service().plan(folder / "link.jpg")


@pytest.mark.skipif(sys.platform == "win32", reason="O_NOFOLLOW do POSIX")
def test_reader_refuses_a_symlink_swapped_after_the_plan(tmp_path: Path) -> None:
    target = tmp_path / "real.jpg"
    target.write_bytes(builders.photo_jpeg())
    link = tmp_path / "trocado.jpg"
    link.symlink_to(target)

    with pytest.raises(OSError):
        LocalFileSystem().read(link, 1_024)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO só no POSIX")
def test_special_files_are_skipped_without_blocking(tmp_path: Path) -> None:
    os.mkfifo(tmp_path / "fila")

    plan = create_extraction_service().plan(tmp_path)

    assert plan.skipped_counts == {SkipReason.SPECIAL: 1}
    assert LocalFileSystem().inspect(tmp_path / "fila").kind is EntryKind.SPECIAL


def test_files_are_never_modified(sample_folder: Path) -> None:
    before = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in sample_folder.iterdir()}

    create_extraction_service().extract(sample_folder)

    assert {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in sample_folder.iterdir()} == before


def test_depth_and_file_limits(tmp_path: Path) -> None:
    deep = tmp_path / "a" / "b" / "c"
    deep.mkdir(parents=True)
    for index in range(4):
        (tmp_path / f"{index}.txt").write_text("x", encoding="utf-8")
    (deep / "fundo.txt").write_text("x", encoding="utf-8")

    plan = create_extraction_service().plan(tmp_path, ExtractionOptions(max_files=3, max_depth=1))

    assert [item.display for item in plan.files] == ["0.txt", "1.txt", "2.txt"]
    assert plan.skipped_counts == {SkipReason.FILE_LIMIT: 1, SkipReason.DEPTH: 1}


def test_entry_limit_stops_the_walk(tmp_path: Path) -> None:
    for index in range(10):
        (tmp_path / f"{index}.txt").write_text("x", encoding="utf-8")
    limits = PlanLimits(
        max_files=100, max_depth=5, max_size_bytes=1_024, max_total_bytes=1_024, max_entries=4, budget_seconds=10
    )

    plan = build_plan(LocalFileSystem(), tmp_path, limits)

    assert len(plan.files) == 4
    assert plan.skipped_counts == {SkipReason.ENTRY_LIMIT: 1}


def test_large_files_are_only_identified(tmp_path: Path) -> None:
    big = tmp_path / "grande.jpg"
    big.write_bytes(builders.photo_jpeg() + b"\x00" * (1_024 * 1_024 + 1))

    result = create_extraction_service().extract(tmp_path, ExtractionOptions(max_size_mib=1))

    report = result.files[0]
    assert report.status is FileStatus.TOO_LARGE
    assert report.detected.value == "jpeg"
    assert report.sha256 is None
    assert report.fields == ()


def test_gps_field_never_comes_from_text_scanning() -> None:
    extraction = _read(builders.jpeg_bytes(comment=b"/home/ana/fotos 25.4,-49.2"))

    assert not [field for field in extraction.fields if field.kind is FieldKind.GPS]
