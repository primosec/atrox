from __future__ import annotations

import pytest

from metadata_extractor.application.options import ExtractionOptions
from metadata_extractor.domain.errors import InvalidOptionError
from metadata_extractor.domain.fields import FieldCategory, FieldKind, GpsPosition, MetadataField
from metadata_extractor.domain.file_types import FileType, detect_type, extension_mismatch, extension_of
from metadata_extractor.domain.identities import derived_identity_fields, find_paths, identities_in
from metadata_extractor.domain.privacy import FindingKind, Severity, assess
from metadata_extractor.domain.text import printable, shorten
from tests import builders


def test_printable_escapes_terminal_and_invisible_characters() -> None:
    assert printable("a\x1b[31mb\x07") == "a\\x1b[31mb\\x07"
    assert printable("nome\u202etxt.exe") == "nome\\u202etxt.exe"
    assert printable("\udcff") == "\\udcff"
    assert printable("João Ação") == "João Ação"
    assert printable("x" * 400) == "x" * 297 + "..."


def test_shorten_keeps_short_values() -> None:
    assert shorten("abc", 10) == "abc"
    assert shorten("abcdefghijk", 6) == "abc..."


@pytest.mark.parametrize(
    ("head", "expected"),
    [
        (builders.photo_jpeg(), FileType.JPEG),
        (builders.png_bytes([]), FileType.PNG),
        (builders.tiff_bytes([builders.ascii_tag(0x010F, "x")]), FileType.TIFF),
        (builders.tiff_bytes([builders.ascii_tag(0x010F, "x")], order=">"), FileType.TIFF),
        (builders.webp_bytes(), FileType.WEBP),
        (b"%PDF-1.4\n", FileType.PDF),
        (b"lixo antes\n%PDF-1.7\n", FileType.PDF),
        (b"PK\x03\x04resto", FileType.ZIP),
        (b"\x00\x00\x00\x18ftypmp42", FileType.MP4),
        (b"\x00\x00\x00\x18ftypheic", FileType.HEIF),
        (b"RIFF\x00\x00\x00\x00WAVEfmt ", FileType.WAV),
        (b"ID3\x04", FileType.MP3),
        (b"\x7fELF\x02", FileType.ELF),
        (b"texto comum", FileType.UNKNOWN),
        (b"", FileType.UNKNOWN),
    ],
)
def test_type_is_detected_by_content(head: bytes, expected: FileType) -> None:
    assert detect_type(head) is expected


def test_extension_mismatch() -> None:
    assert extension_mismatch(".jpg", FileType.JPEG) is None
    assert extension_mismatch(".pdf", FileType.JPEG) is FileType.PDF
    assert extension_mismatch(".txt", FileType.JPEG) is None
    assert extension_mismatch("", FileType.PDF) is None
    assert extension_mismatch(".docx", FileType.UNKNOWN) is FileType.DOCX
    assert extension_mismatch(".zip", FileType.DOCX) is FileType.ZIP
    assert extension_of("Foto.JPG") == ".jpg"
    assert extension_of(".bashrc") == ""
    assert extension_of("sem_extensao") == ""


def test_identities_found_in_paths() -> None:
    windows = identities_in(r"Microsoft Word - C:\Users\joao.silva\Desktop\proposta final.docx")
    assert windows.users == ("joao.silva",)
    assert windows.paths == (r"C:\Users\joao.silva\Desktop\proposta final.docx",)

    unix = identities_in("/home/maria/Documentos/relatorio.odt e /Users/pedro/x")
    assert unix.users == ("maria", "pedro")

    network = identities_in(r"\\SRV-ARQUIVOS\Financeiro\2026\folha.xlsx")
    assert network.machines == ("SRV-ARQUIVOS",)

    encoded = identities_in("file:///C:/Users/Ana%20Paula/Modelos/x.dotm")
    assert encoded.users == ("Ana Paula",)

    url = identities_in("file://servidor01/compartilhado/modelo.dotx")
    assert url.machines == ("servidor01",)


def test_generic_accounts_and_urls_are_not_names() -> None:
    assert identities_in(r"C:\Users\Public\Documents\a.txt").users == ()
    assert identities_in("https://exemplo.com/home/pagina").paths == ()
    assert find_paths("texto sem caminho") == ()


def test_derived_fields_do_not_repeat() -> None:
    fields = [
        MetadataField(FieldKind.DESCRIPTION, "Título", r"C:\Users\ana\a.docx", "PDF Info"),
        MetadataField(FieldKind.PATH, "Modelo", r"C:\Users\ana\a.docx", "app.xml"),
    ]

    derived = derived_identity_fields(fields)

    assert [(field.kind, field.value) for field in derived] == [(FieldKind.USER, "ana")]


def test_findings_are_sorted_by_severity_with_evidence() -> None:
    fields = [
        MetadataField(FieldKind.SOFTWARE, "Software", "Editor 1.0", "EXIF"),
        MetadataField(FieldKind.PERSON, "Autor", "Ana", "EXIF"),
        MetadataField(FieldKind.GPS, "Coordenadas", "1.000000, 2.000000", "EXIF"),
        *(MetadataField(FieldKind.PERSON, "Autor", f"Pessoa {index}", "XMP") for index in range(8)),
    ]

    findings = assess(fields)

    assert [finding.kind for finding in findings] == [FindingKind.GPS, FindingKind.NAMES, FindingKind.SOFTWARE]
    assert findings[0].severity is Severity.HIGH
    assert findings[1].evidence.endswith("(e mais 4)")
    assert "endereço" in findings[0].explanation


def test_categories_cover_every_kind() -> None:
    assert {kind.category for kind in FieldKind} == set(FieldCategory)
    assert all(category.label for category in FieldCategory)


def test_gps_position_validates_range() -> None:
    assert GpsPosition(-25.43, -49.27, "EXIF").label == "-25.430000, -49.270000"
    with pytest.raises(ValueError, match="faixa"):
        GpsPosition(91, 0, "EXIF")


@pytest.mark.parametrize(
    "arguments", [{"max_files": 0}, {"max_files": 501}, {"max_depth": 21}, {"max_size_mib": 0}, {"budget_seconds": 300}]
)
def test_options_are_bounded(arguments: dict[str, int]) -> None:
    with pytest.raises(InvalidOptionError):
        ExtractionOptions(**arguments)


def test_options_limits() -> None:
    limits = ExtractionOptions(max_size_mib=2).limits

    assert limits.max_size_bytes == 2 * 1_024 * 1_024
    assert limits.budget_seconds == 270
