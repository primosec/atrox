from __future__ import annotations

import zlib

import pytest

from metadata_extractor.domain.fields import Extraction, FieldKind
from metadata_extractor.domain.file_types import FileType, detect_type
from metadata_extractor.infrastructure.formats.pdf import pdf_date, pdf_text
from metadata_extractor.infrastructure.formats.pdf_lexer import PdfLexer, PdfName, PdfReference
from metadata_extractor.infrastructure.formats.reader import FormatMetadataReader
from tests import builders


def _read(content: bytes) -> Extraction:
    return FormatMetadataReader().read(content, detect_type(content[:1_024]))


def _values(extraction: Extraction, kind: FieldKind) -> list[str]:
    return [field.value for field in extraction.fields if field.kind is kind]


def _labelled(extraction: Extraction) -> dict[str, str]:
    labelled: dict[str, str] = {}
    for field in extraction.fields:
        labelled.setdefault(field.label, field.value)
    return labelled


def test_jpeg_exif_gps_xmp_and_comment() -> None:
    extraction = _read(builders.photo_jpeg())

    position = extraction.positions[0]
    assert (position.latitude, position.longitude, position.altitude) == (-25.43, -49.27, 760.0)
    assert _values(extraction, FieldKind.SERIAL) == ["0123456789", "SN-445566"]
    assert _values(extraction, FieldKind.DEVICE) == ["Canon", "EOS 90D"]
    assert _values(extraction, FieldKind.PERSON) == ["Maria Fotógrafa"]
    assert _values(extraction, FieldKind.COMMENT) == ["foto da casa nova"]
    assert _labelled(extraction)["Capturado em"] == "2026-12-01 10:20:30"
    assert _labelled(extraction)["Cidade"] == "Curitiba"


def test_big_endian_tiff_with_windows_tags() -> None:
    tiff = builders.tiff_bytes(
        [
            builders.ascii_tag(0x013B, "Fotógrafo"),
            builders.byte_tag(0x9C9D, "Autor XP".encode("utf-16-le") + b"\x00\x00"),
            builders.ascii_tag(0x013C, "NOTEBOOK-ANA"),
        ],
        order=">",
    )

    extraction = _read(tiff)

    assert _values(extraction, FieldKind.PERSON) == ["Fotógrafo", "Autor XP"]
    assert _values(extraction, FieldKind.MACHINE) == ["NOTEBOOK-ANA"]


def test_exif_user_comment_and_lens_serial() -> None:
    tiff = builders.tiff_bytes(
        [builders.ascii_tag(0x010F, "Nikon")],
        exif=[
            builders.byte_tag(0x9286, b"ASCII\x00\x00\x00nota interna"),
            builders.ascii_tag(0xA435, "LENS-998"),
            builders.ascii_tag(0xA430, "Dono da Câmera"),
        ],
    )

    extraction = _read(builders.jpeg_bytes(tiff))

    assert _labelled(extraction)["Comentário do usuário"] == "nota interna"
    assert _labelled(extraction)["Número de série da lente"] == "LENS-998"
    assert _labelled(extraction)["Dono da câmera"] == "Dono da Câmera"


def test_zero_gps_is_ignored_with_note() -> None:
    tiff = builders.tiff_bytes(
        [builders.ascii_tag(0x010F, "x")], gps=builders.gps_tags((0, 0, 0), True, (0, 0, 0), True)
    )

    extraction = _read(builders.jpeg_bytes(tiff))

    assert extraction.positions == ()
    assert any("zeradas" in note for note in extraction.notes)


def test_png_text_chunks() -> None:
    compressed = zlib.compress("comentário longo".encode())
    exif_hex = (b"Exif\x00\x00" + builders.tiff_bytes([builders.ascii_tag(0x0110, "Pixel 9")])).hex()
    raw_profile = f"\nexif\n      {len(exif_hex) // 2}\n{exif_hex}\n"
    content = builders.png_bytes(
        [
            (b"tEXt", b"Author\x00Zeca"),
            (b"tEXt", b"parameters\x00prompt secreto"),
            (b"zTXt", b"Software\x00\x00" + zlib.compress(b"GIMP 2.10")),
            (b"iTXt", b"Comment\x00\x01\x00pt\x00\x00" + compressed),
            (b"iTXt", b"XML:com.adobe.xmp\x00\x00\x00\x00\x00" + builders.photo_xmp()),
            (b"tEXt", b"Raw profile type exif\x00" + raw_profile.encode()),
            (b"eXIf", builders.tiff_bytes([builders.ascii_tag(0x010F, "Google")])),
            (b"tIME", bytes([0x07, 0xEA, 12, 21, 9, 30, 0])),
        ]
    )

    extraction = _read(content)
    labelled = _labelled(extraction)

    assert labelled["Autor"] == "Zeca"
    assert labelled["Texto PNG: parameters"] == "prompt secreto"
    assert labelled["Software"] == "GIMP 2.10"
    assert labelled["Comentário"] == "comentário longo"
    assert labelled["Modificado em (PNG)"] == "2026-12-21 09:30:00"
    assert _values(extraction, FieldKind.DEVICE) == ["Pixel 9", "Google"]
    assert "Maria Fotógrafa" in _values(extraction, FieldKind.PERSON)


def test_webp_exif_and_xmp() -> None:
    exif = b"Exif\x00\x00" + builders.tiff_bytes([builders.ascii_tag(0x013B, "Artista")])

    extraction = _read(builders.webp_bytes(exif, builders.photo_xmp()))

    assert _values(extraction, FieldKind.PERSON) == ["Artista", "Maria Fotógrafa"]


def test_xmp_gps_coordinates() -> None:
    xmp = builders.xmp_packet(
        '<rdf:Description xmlns:exif="http://ns.adobe.com/exif/1.0/" exif:GPSLatitude="23,33.0S"'
        ' exif:GPSLongitude="46,37,30W"/>'
    )

    extraction = _read(builders.jpeg_bytes(xmp=xmp))

    assert extraction.positions[0].label == "-23.550000, -46.625000"


def test_pdf_info_with_unicode_dates_and_indirect_values() -> None:
    content = builders.pdf_bytes(
        {"Author": "José Ção", "CreationDate": "D:20261201103000-03'00'", "Creator": "Writer", "Trapped": "False"}
    )
    content = content.replace(b"/Creator (Writer)", b"/Creator 9 0 R") + b"9 0 obj\n(Writer 7.5)\nendobj\n"

    extraction = _read(content)
    labelled = _labelled(extraction)

    assert labelled["Autor"] == "José Ção"
    assert labelled["Criado em"] == "2026-12-01 10:30:00 -03:00"
    assert labelled["Programa de criação"] == "Writer 7.5"
    assert labelled["Versão do formato PDF"] == "1.7"
    assert "Campo personalizado: Trapped" not in labelled


def test_pdf_info_inside_compressed_object_stream_and_xmp() -> None:
    content = builders.pdf_bytes({"Author": "Autor Comprimido"}, xmp=builders.photo_xmp(), compressed_info=True)

    extraction = _read(content)

    assert _values(extraction, FieldKind.PERSON) == ["Autor Comprimido", "Maria Fotógrafa"]
    assert _values(extraction, FieldKind.SERIAL) == ["SN-445566"]


def test_pdf_incremental_update_keeps_previous_values() -> None:
    content = builders.pdf_bytes(
        {"Author": "Primeiro Autor", "Title": r"C:\Users\primeiro\Desktop\x.docx"}, updated_author="Segundo Autor"
    )

    extraction = _read(content)
    labelled = _labelled(extraction)

    assert labelled["Autor"] == "Segundo Autor"
    assert labelled["Autor (versão anterior)"] == "Primeiro Autor"
    assert labelled["Atualizações incrementais"].startswith("1 atualização")


def test_encrypted_pdf_is_noted_and_not_decoded() -> None:
    extraction = _read(builders.pdf_bytes({"Author": "Oculto"}, encrypted=True))

    assert "Oculto" not in _values(extraction, FieldKind.PERSON)
    assert any("cifrado" in note for note in extraction.notes)


def test_pdf_embedded_files() -> None:
    extraction = _read(builders.pdf_bytes({"Author": "A"}, embedded=True))

    assert _values(extraction, FieldKind.EMBEDDED) == ["1 anexo(s) dentro do PDF"]


def test_pdf_lexer_values() -> None:
    lexer = PdfLexer(
        b"<< /A (texto (com) \\(escapes\\) \\101\\n) /B <48 49> /C [1 2.5 -3] /D 12 0 R /E /Nome#20Composto"
        b" /F true /G null % comentario\n>>"
    )

    value = lexer.value()

    assert value == {
        "A": b"texto (com) (escapes) A\n",
        "B": b"HI",
        "C": [1, 2.5, -3],
        "D": PdfReference(12, 0),
        "E": PdfName("Nome Composto"),
        "F": True,
        "G": None,
    }


def test_pdf_text_and_dates() -> None:
    assert pdf_text(b"\xfe\xff\x00J\x00\xe3") == "Jã"
    assert pdf_text(b"\xef\xbb\xbfol\xc3\xa1") == "olá"
    assert pdf_date("D:2026") == "2026-01-01 00:00:00"
    assert pdf_date("D:20261221093000Z") == "2026-12-21 09:30:00 UTC"
    assert pdf_date("sem data") == "sem data"


def test_docx_properties_comments_revisions_and_template_path() -> None:
    extraction = _read(builders.docx_bytes())
    labelled = _labelled(extraction)

    assert extraction.refined_type is FileType.DOCX
    assert labelled["Autor"] == "João Silva"
    assert labelled["Último a modificar"] == "Ana Souza"
    assert labelled["Empresa"] == "Empresa Exemplo Ltda"
    assert labelled["Gerente"] == "Carlos Gerente"
    assert labelled["Modificado em"] == "2026-12-10 18:40:00 UTC"
    assert labelled["Propriedade personalizada: Projeto"] == "Cliente Sigiloso"
    assert labelled["Comentários"] == "1 comentário(s)"
    assert labelled["Trecho de comentário"] == "Não mandar ao cliente"
    assert labelled["Revisões controladas não aceitas"] == "1 inserção(ões) e 1 exclusão(ões)"
    assert labelled["Trecho apagado que continua no arquivo"] == "valor real: R$ 90 mil"
    assert labelled["Modelo anexado"].startswith("file:///C:\\Users\\joao.silva")
    assert "Pedro Revisor" in _values(extraction, FieldKind.PERSON)
    assert any("Controle de alterações ligado" in note for note in extraction.notes)


def test_xlsx_hidden_sheet_and_comments() -> None:
    extraction = _read(builders.xlsx_bytes())
    labelled = _labelled(extraction)

    assert extraction.refined_type is FileType.XLSX
    assert labelled["Planilha oculta"] == "Salários"
    assert labelled["Autor de comentário"] == "Beatriz Financeiro"
    assert labelled["Trecho de comentário"] == "conferir margem"


def test_pptx_notes_hidden_slides_and_comments() -> None:
    extraction = _read(builders.pptx_bytes())
    labelled = _labelled(extraction)

    assert extraction.refined_type is FileType.PPTX
    assert labelled["Trecho de anotação"] == "Lembrar: demissões em março"
    assert labelled["Slides ocultos"] == "1: slide2.xml"
    assert labelled["Comentários"] == "1 comentário(s)"
    assert labelled["Autor de comentário"] == "Rafael Diretor"


def test_odt_meta_annotations_and_changes() -> None:
    extraction = _read(builders.odt_bytes())
    labelled = _labelled(extraction)

    assert extraction.refined_type is FileType.ODT
    assert labelled["Autor original"] == "Lúcia Autora"
    assert labelled["Gerado por"].startswith("LibreOffice/24.8")
    assert labelled["Modelo"] == "/home/lucia/Modelos/oficio.ott"
    assert labelled["Propriedade personalizada: Cliente"] == "Prefeitura"
    assert labelled["Autor de comentário"] == "Paula Revisora"
    assert labelled["Alterações registradas"] == "1 alteração(ões) não aceitas"


def test_plain_zip_is_identified_without_metadata() -> None:
    extraction = _read(builders.zip_bytes({"a.txt": "conteúdo"}))

    assert extraction.refined_type is FileType.ZIP
    assert extraction.fields == ()


@pytest.mark.parametrize(
    "content",
    [
        b"\xff\xd8\xff\xe1\x00\x10Exif\x00\x00II*\x00\xff\xff\xff\x7f",
        b"%PDF-1.7\n/Info 3 0 R\n3 0 obj\n<< /Author (x",
        b"PK\x03\x04quebrado",
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\x05tEXt",
    ],
)
def test_malformed_content_becomes_a_note(content: bytes) -> None:
    extraction = _read(content)

    assert extraction.notes
    assert all("ignorado" in note or "truncado" in note for note in extraction.notes)


def test_malformed_metadata_object_does_not_hide_the_next_one() -> None:
    packed = zlib.compress(builders.photo_xmp())
    content = (
        b"%PDF-1.7\n7 0 obj\n<< /Type /Metadata /Broken [ >>\nendobj\n"
        + b"8 0 obj\n<< /Type /Metadata /Subtype /XML /Filter /FlateDecode /Length %d >>\nstream\n" % len(packed)
        + packed
        + b"\nendstream\nendobj\n%%EOF\n"
    )

    extraction = _read(content)

    assert _values(extraction, FieldKind.PERSON) == ["Maria Fotógrafa"]
