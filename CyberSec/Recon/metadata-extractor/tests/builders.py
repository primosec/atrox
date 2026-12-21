from __future__ import annotations

import io
import struct
import zipfile
import zlib
from collections.abc import Mapping, Sequence

Tag = tuple[int, int, int, bytes]
ASCII = 2
BYTE = 1
SHORT = 3
LONG = 4
RATIONAL = 5
EXIF_POINTER = 0x8769
GPS_POINTER = 0x8825


def ascii_tag(tag: int, text: str) -> Tag:
    raw = text.encode("utf-8") + b"\x00"
    return tag, ASCII, len(raw), raw


def byte_tag(tag: int, raw: bytes) -> Tag:
    return tag, BYTE, len(raw), raw


def rational_tag(tag: int, values: Sequence[tuple[int, int]], order: str = "<") -> Tag:
    raw = b"".join(struct.pack(f"{order}II", top, bottom) for top, bottom in values)
    return tag, RATIONAL, len(values), raw


def gps_tags(latitude: tuple[int, int, int], north: bool, longitude: tuple[int, int, int], east: bool) -> list[Tag]:
    return [
        ascii_tag(1, "N" if north else "S"),
        rational_tag(2, [(latitude[0], 1), (latitude[1], 1), (latitude[2], 100)]),
        ascii_tag(3, "E" if east else "W"),
        rational_tag(4, [(longitude[0], 1), (longitude[1], 1), (longitude[2], 100)]),
        byte_tag(5, b"\x00"),
        rational_tag(6, [(760, 1)]),
    ]


def tiff_bytes(ifd0: Sequence[Tag], exif: Sequence[Tag] = (), gps: Sequence[Tag] = (), order: str = "<") -> bytes:
    pointers = [tag for tag, items in ((EXIF_POINTER, exif), (GPS_POINTER, gps)) if items]
    main = [*ifd0, *((tag, LONG, 1, b"\x00\x00\x00\x00") for tag in pointers)]
    offsets: dict[int, int] = {}
    position = 8 + _ifd_size(main)
    for tag, items in ((EXIF_POINTER, exif), (GPS_POINTER, gps)):
        if items:
            offsets[tag] = position
            position += _ifd_size(items)
    resolved = [
        (tag, kind, count, struct.pack(f"{order}I", offsets[tag]) if tag in offsets else raw)
        for tag, kind, count, raw in main
    ]
    header = (b"II*\x00" if order == "<" else b"MM\x00*") + struct.pack(f"{order}I", 8)
    blocks = [_ifd(resolved, 8, order)]
    for tag, items in ((EXIF_POINTER, exif), (GPS_POINTER, gps)):
        if items:
            blocks.append(_ifd(items, offsets[tag], order))
    return header + b"".join(blocks)


def _ifd_size(entries: Sequence[Tag]) -> int:
    return 2 + 12 * len(entries) + 4 + sum(_padded(len(raw)) for _, _, _, raw in entries if len(raw) > 4)


def _padded(size: int) -> int:
    return size + (size & 1)


def _ifd(entries: Sequence[Tag], start: int, order: str) -> bytes:
    ordered = sorted(entries)
    data_offset = start + 2 + 12 * len(ordered) + 4
    table = struct.pack(f"{order}H", len(ordered))
    data = b""
    for tag, kind, count, raw in ordered:
        if len(raw) <= 4:
            table += struct.pack(f"{order}HHI", tag, kind, count) + raw.ljust(4, b"\x00")
        else:
            table += struct.pack(f"{order}HHII", tag, kind, count, data_offset + len(data))
            data += raw.ljust(_padded(len(raw)), b"\x00")
    return table + struct.pack(f"{order}I", 0) + data


def xmp_packet(body: str) -> bytes:
    return (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        f"{body}</rdf:RDF></x:xmpmeta>"
        '<?xpacket end="w"?>'
    ).encode()


def photo_xmp() -> bytes:
    return xmp_packet(
        '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/"'
        ' xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/"'
        ' xmlns:aux="http://ns.adobe.com/exif/1.0/aux/" xmp:CreatorTool="Editor de Fotos 3.2"'
        ' photoshop:City="Curitiba" aux:SerialNumber="SN-445566">'
        "<dc:creator><rdf:Seq><rdf:li>Maria Fotógrafa</rdf:li></rdf:Seq></dc:creator>"
        "</rdf:Description>"
    )


def jpeg_bytes(tiff: bytes | None = None, xmp: bytes | None = None, comment: bytes | None = None) -> bytes:
    segments = b""
    if tiff is not None:
        segments += _segment(0xE1, b"Exif\x00\x00" + tiff)
    if xmp is not None:
        segments += _segment(0xE1, b"http://ns.adobe.com/xap/1.0/\x00" + xmp)
    if comment is not None:
        segments += _segment(0xFE, comment)
    return (
        b"\xff\xd8"
        + _segment(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
        + segments
        + b"\xff\xda\x00\x02\xff\xd9"
    )


def _segment(marker: int, payload: bytes) -> bytes:
    return bytes((0xFF, marker)) + struct.pack(">H", len(payload) + 2) + payload


def photo_jpeg() -> bytes:
    tiff = tiff_bytes(
        [ascii_tag(0x010F, "Canon"), ascii_tag(0x0110, "EOS 90D"), ascii_tag(0x0131, "Firmware 1.0.2")],
        exif=[ascii_tag(0x9003, "2026:12:01 10:20:30"), ascii_tag(0xA431, "0123456789")],
        gps=gps_tags((25, 25, 4800), False, (49, 16, 1200), False),
    )
    return jpeg_bytes(tiff, photo_xmp(), b"foto da casa nova")


def png_chunk(name: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + name + payload + struct.pack(">I", zlib.crc32(name + payload))


def png_bytes(chunks: Sequence[tuple[bytes, bytes]]) -> bytes:
    header = png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    body = b"".join(png_chunk(name, payload) for name, payload in chunks)
    return b"\x89PNG\r\n\x1a\n" + header + body + png_chunk(b"IEND", b"")


def webp_bytes(exif: bytes | None = None, xmp: bytes | None = None) -> bytes:
    chunks = _riff_chunk(b"VP8X", b"\x0c" + b"\x00" * 9)
    if exif is not None:
        chunks += _riff_chunk(b"EXIF", exif)
    if xmp is not None:
        chunks += _riff_chunk(b"XMP ", xmp)
    return b"RIFF" + struct.pack("<I", len(chunks) + 4) + b"WEBP" + chunks


def _riff_chunk(name: bytes, payload: bytes) -> bytes:
    return name + struct.pack("<I", len(payload)) + payload + (b"\x00" if len(payload) & 1 else b"")


def pdf_string(text: str) -> bytes:
    if text.isascii():
        return b"(" + text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode() + b")"
    return b"<" + (b"\xfe\xff" + text.encode("utf-16-be")).hex().encode() + b">"


def pdf_bytes(
    info: Mapping[str, str],
    *,
    xmp: bytes | None = None,
    compressed_info: bool = False,
    encrypted: bool = False,
    updated_author: str | None = None,
    embedded: bool = False,
) -> bytes:
    info_dictionary = (
        b"<< " + b" ".join(b"/" + key.encode() + b" " + pdf_string(value) for key, value in info.items()) + b" >>"
    )
    objects: list[tuple[int, bytes]] = [
        (1, b"<< /Type /Catalog /Pages 2 0 R" + (b" /Metadata 4 0 R" if xmp else b"") + b" >>"),
        (2, b"<< /Type /Pages /Kids [] /Count 0 >>"),
    ]
    if compressed_info:
        header = b"3 0 "
        packed = zlib.compress(header + info_dictionary)
        objects.append(
            (
                5,
                b"<< /Type /ObjStm /N 1 /First %d /Filter /FlateDecode /Length %d >>\nstream\n"
                % (len(header), len(packed))
                + packed
                + b"\nendstream",
            )
        )
    else:
        objects.append((3, info_dictionary))
    if xmp is not None:
        packed_xmp = zlib.compress(xmp)
        objects.append(
            (
                4,
                b"<< /Type /Metadata /Subtype /XML /Filter /FlateDecode /Length %d >>\nstream\n" % len(packed_xmp)
                + packed_xmp
                + b"\nendstream",
            )
        )
    if embedded:
        objects.append((6, b"<< /Type /EmbeddedFile /Length 5 >>\nstream\nanexo\nendstream"))
    trailer_extra = b" /Encrypt << /Filter /Standard /V 2 /R 3 >>" if encrypted else b""
    document = _pdf_body(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n", objects, b"/Info 3 0 R" + trailer_extra)
    if updated_author is not None:
        update = [(3, b"<< /Author " + pdf_string(updated_author) + b" /Producer (Editor PDF 2.0) >>")]
        document = _pdf_body(document, update, b"/Info 3 0 R /Prev 0")
    return document


def _pdf_body(prefix: bytes, objects: Sequence[tuple[int, bytes]], trailer: bytes) -> bytes:
    body = bytearray(prefix)
    offsets: list[tuple[int, int]] = []
    for number, content in objects:
        offsets.append((number, len(body)))
        body += b"%d 0 obj\n" % number + content + b"\nendobj\n"
    xref = len(body)
    body += b"xref\n0 1\n0000000000 65535 f \n"
    for number, offset in offsets:
        body += b"%d 1\n%010d 00000 n \n" % (number, offset)
    body += b"trailer\n<< /Size 7 /Root 1 0 R " + trailer + b" >>\nstartxref\n%d\n%%%%EOF\n" % xref
    return bytes(body)


def zip_bytes(members: Mapping[str, bytes | str], *, stored_first: str | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        if stored_first is not None:
            archive.writestr(zipfile.ZipInfo(stored_first), members[stored_first], zipfile.ZIP_STORED)
        for name, content in members.items():
            if name != stored_first:
                archive.writestr(name, content)
    return buffer.getvalue()


CONTENT_TYPES = '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>'
CORE_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"'
    ' xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/"'
    ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
    "<dc:title>Proposta comercial</dc:title><dc:creator>João Silva</dc:creator>"
    "<cp:lastModifiedBy>Ana Souza</cp:lastModifiedBy><cp:revision>7</cp:revision>"
    '<dcterms:created xsi:type="dcterms:W3CDTF">2026-11-02T09:15:00Z</dcterms:created>'
    '<dcterms:modified xsi:type="dcterms:W3CDTF">2026-12-10T18:40:00Z</dcterms:modified>'
    "</cp:coreProperties>"
)
APP_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
    "<Template>Normal.dotm</Template><Application>Microsoft Office Word</Application>"
    "<Company>Empresa Exemplo Ltda</Company><Manager>Carlos Gerente</Manager><AppVersion>16.0000</AppVersion>"
    "</Properties>"
)
CUSTOM_XML = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"'
    ' xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
    '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="Projeto">'
    "<vt:lpwstr>Cliente Sigiloso</vt:lpwstr></property></Properties>"
)
WORD_NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
DOCUMENT_XML = (
    f'<?xml version="1.0"?><w:document {WORD_NS}><w:body><w:p>'
    '<w:ins w:id="1" w:author="Ana Souza" w:date="2026-12-10T10:00:00Z"><w:r><w:t>novo</w:t></w:r></w:ins>'
    '<w:del w:id="2" w:author="Pedro Revisor"><w:r><w:delText>valor real: R$ 90 mil</w:delText></w:r></w:del>'
    "</w:p></w:body></w:document>"
)
COMMENTS_XML = (
    f'<?xml version="1.0"?><w:comments {WORD_NS}>'
    '<w:comment w:id="0" w:author="Pedro Revisor" w:initials="PR"><w:p><w:r><w:t>Não mandar ao cliente</w:t>'
    "</w:r></w:p></w:comment></w:comments>"
)
SETTINGS_RELS = (
    '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/attachedTemplate"'
    ' Target="file:///C:\\Users\\joao.silva\\AppData\\Roaming\\Microsoft\\Templates\\Proposta.dotm"'
    ' TargetMode="External"/></Relationships>'
)


def docx_bytes(extra: Mapping[str, str] | None = None) -> bytes:
    members: dict[str, bytes | str] = {
        "[Content_Types].xml": CONTENT_TYPES,
        "word/document.xml": DOCUMENT_XML,
        "word/comments.xml": COMMENTS_XML,
        "word/settings.xml": f'<?xml version="1.0"?><w:settings {WORD_NS}><w:trackRevisions/></w:settings>',
        "word/_rels/settings.xml.rels": SETTINGS_RELS,
        "docProps/core.xml": CORE_XML,
        "docProps/app.xml": APP_XML,
        "docProps/custom.xml": CUSTOM_XML,
    }
    members.update(extra or {})
    return zip_bytes(members)


def xlsx_bytes() -> bytes:
    sheet_ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    return zip_bytes(
        {
            "[Content_Types].xml": CONTENT_TYPES,
            "xl/workbook.xml": (
                f'<?xml version="1.0"?><workbook {sheet_ns}><sheets><sheet name="Vendas" sheetId="1"/>'
                '<sheet name="Salários" sheetId="2" state="hidden"/></sheets></workbook>'
            ),
            "xl/comments1.xml": (
                f'<?xml version="1.0"?><comments {sheet_ns}><authors><author>Beatriz Financeiro</author></authors>'
                '<commentList><comment ref="A1" authorId="0"><text><r><t>conferir margem</t></r></text></comment>'
                "</commentList></comments>"
            ),
            "docProps/core.xml": CORE_XML,
        }
    )


def pptx_bytes() -> bytes:
    drawing = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    presentation = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
    return zip_bytes(
        {
            "[Content_Types].xml": CONTENT_TYPES,
            "ppt/presentation.xml": f'<?xml version="1.0"?><p:presentation {presentation}/>',
            "ppt/slides/slide1.xml": f'<?xml version="1.0"?><p:sld {presentation}/>',
            "ppt/slides/slide2.xml": f'<?xml version="1.0"?><p:sld {presentation} show="0"/>',
            "ppt/notesSlides/notesSlide1.xml": (
                f'<?xml version="1.0"?><p:notes {presentation} {drawing}>'
                "<a:t>Lembrar: demissões em março</a:t></p:notes>"
            ),
            "ppt/commentAuthors.xml": (
                f'<?xml version="1.0"?><p:cmAuthorLst {presentation}>'
                '<p:cmAuthor id="0" name="Rafael Diretor"/></p:cmAuthorLst>'
            ),
            "ppt/comments/comment1.xml": f'<?xml version="1.0"?><p:cmLst {presentation}><p:cm authorId="0"/></p:cmLst>',
            "docProps/core.xml": CORE_XML,
        }
    )


def odt_bytes() -> bytes:
    office = (
        'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"'
        ' xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"'
        ' xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:xlink="http://www.w3.org/1999/xlink"'
        ' xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"'
    )
    meta = (
        f'<?xml version="1.0" encoding="UTF-8"?><office:document-meta {office}><office:meta>'
        "<meta:generator>LibreOffice/24.8.2.1$Linux_X86_64</meta:generator>"
        "<meta:initial-creator>Lúcia Autora</meta:initial-creator><dc:creator>Marcos Editor</dc:creator>"
        "<meta:creation-date>2026-10-01T08:00:00</meta:creation-date>"
        '<meta:template xlink:href="/home/lucia/Modelos/oficio.ott" xlink:title="Ofício"/>'
        '<meta:user-defined meta:name="Cliente">Prefeitura</meta:user-defined>'
        "</office:meta></office:document-meta>"
    )
    content = (
        f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {office}><office:body><office:text>'
        '<text:tracked-changes><text:changed-region text:id="c1"><text:deletion><office:change-info>'
        "<dc:creator>Marcos Editor</dc:creator></office:change-info></text:deletion></text:changed-region>"
        "</text:tracked-changes><text:p><office:annotation><dc:creator>Paula Revisora</dc:creator>"
        "<text:p>rever</text:p></office:annotation>texto</text:p></office:text></office:body></office:document-content>"
    )
    return zip_bytes(
        {"mimetype": "application/vnd.oasis.opendocument.text", "meta.xml": meta, "content.xml": content},
        stored_first="mimetype",
    )
