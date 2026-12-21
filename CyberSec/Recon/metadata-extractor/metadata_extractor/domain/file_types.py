from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

SIGNATURE_BYTES = 1_024


class FileType(StrEnum):
    JPEG = "jpeg"
    PNG = "png"
    TIFF = "tiff"
    WEBP = "webp"
    PDF = "pdf"
    DOCX = "docx"
    XLSX = "xlsx"
    PPTX = "pptx"
    ODT = "odt"
    ODS = "ods"
    ODP = "odp"
    ODG = "odg"
    ZIP = "zip"
    GIF = "gif"
    BMP = "bmp"
    HEIF = "heif"
    MP4 = "mp4"
    MP3 = "mp3"
    WAV = "wav"
    AVI = "avi"
    OGG = "ogg"
    FLAC = "flac"
    MATROSKA = "matroska"
    GZIP = "gzip"
    SEVEN_ZIP = "7z"
    RAR = "rar"
    ELF = "elf"
    PE = "pe"
    UNKNOWN = "unknown"

    @property
    def profile(self) -> TypeProfile:
        return _PROFILES[self]

    @property
    def label(self) -> str:
        return self.profile.label

    @property
    def supported(self) -> bool:
        return self.profile.supported

    @property
    def readable(self) -> bool:
        return self.profile.supported or self.profile.container

    @property
    def is_media(self) -> bool:
        return self.profile.media

    @property
    def extensions(self) -> frozenset[str]:
        return self.profile.extensions


@dataclass(frozen=True, slots=True)
class TypeProfile:
    label: str
    extensions: frozenset[str]
    supported: bool = False
    media: bool = False
    container: bool = False


def _profile(
    label: str, extensions: str, *, supported: bool = False, media: bool = False, container: bool = False
) -> TypeProfile:
    return TypeProfile(label, frozenset(extensions.split()), supported, media, container)


_PROFILES: dict[FileType, TypeProfile] = {
    FileType.JPEG: _profile("imagem JPEG", ".jpg .jpeg .jpe .jfif", supported=True),
    FileType.PNG: _profile("imagem PNG", ".png", supported=True),
    FileType.TIFF: _profile("imagem TIFF", ".tif .tiff .dng", supported=True),
    FileType.WEBP: _profile("imagem WebP", ".webp", supported=True),
    FileType.PDF: _profile("documento PDF", ".pdf", supported=True),
    FileType.DOCX: _profile("documento Word (OOXML)", ".docx .docm .dotx .dotm", supported=True),
    FileType.XLSX: _profile("planilha Excel (OOXML)", ".xlsx .xlsm .xltx .xltm", supported=True),
    FileType.PPTX: _profile("apresentação PowerPoint (OOXML)", ".pptx .pptm .potx .potm .ppsx", supported=True),
    FileType.ODT: _profile("texto OpenDocument", ".odt .ott", supported=True),
    FileType.ODS: _profile("planilha OpenDocument", ".ods .ots", supported=True),
    FileType.ODP: _profile("apresentação OpenDocument", ".odp .otp", supported=True),
    FileType.ODG: _profile("desenho OpenDocument", ".odg .otg", supported=True),
    FileType.ZIP: _profile("arquivo ZIP", ".zip", container=True),
    FileType.GIF: _profile("imagem GIF", ".gif"),
    FileType.BMP: _profile("imagem BMP", ".bmp"),
    FileType.HEIF: _profile("imagem HEIF ou AVIF", ".heic .heif .avif"),
    FileType.MP4: _profile("vídeo ou áudio MP4/QuickTime", ".mp4 .m4v .m4a .mov .3gp", media=True),
    FileType.MP3: _profile("áudio MP3", ".mp3", media=True),
    FileType.WAV: _profile("áudio WAV", ".wav", media=True),
    FileType.AVI: _profile("vídeo AVI", ".avi", media=True),
    FileType.OGG: _profile("áudio ou vídeo Ogg", ".ogg .oga .ogv .opus", media=True),
    FileType.FLAC: _profile("áudio FLAC", ".flac", media=True),
    FileType.MATROSKA: _profile("vídeo Matroska/WebM", ".mkv .webm .mka", media=True),
    FileType.GZIP: _profile("arquivo GZIP", ".gz .tgz"),
    FileType.SEVEN_ZIP: _profile("arquivo 7-Zip", ".7z"),
    FileType.RAR: _profile("arquivo RAR", ".rar"),
    FileType.ELF: _profile("executável ELF", ".elf .so .o"),
    FileType.PE: _profile("executável Windows (PE)", ".exe .dll .sys .scr"),
    FileType.UNKNOWN: _profile("tipo não reconhecido", ""),
}

_PREFIXES: tuple[tuple[bytes, FileType], ...] = (
    (b"\xff\xd8\xff", FileType.JPEG),
    (b"\x89PNG\r\n\x1a\n", FileType.PNG),
    (b"II*\x00", FileType.TIFF),
    (b"MM\x00*", FileType.TIFF),
    (b"%PDF-", FileType.PDF),
    (b"PK\x03\x04", FileType.ZIP),
    (b"PK\x05\x06", FileType.ZIP),
    (b"GIF87a", FileType.GIF),
    (b"GIF89a", FileType.GIF),
    (b"BM", FileType.BMP),
    (b"ID3", FileType.MP3),
    (b"\xff\xfb", FileType.MP3),
    (b"\xff\xf3", FileType.MP3),
    (b"\xff\xf2", FileType.MP3),
    (b"OggS", FileType.OGG),
    (b"fLaC", FileType.FLAC),
    (b"\x1a\x45\xdf\xa3", FileType.MATROSKA),
    (b"\x1f\x8b", FileType.GZIP),
    (b"7z\xbc\xaf\x27\x1c", FileType.SEVEN_ZIP),
    (b"Rar!\x1a\x07", FileType.RAR),
    (b"\x7fELF", FileType.ELF),
    (b"MZ", FileType.PE),
)
_RIFF_KINDS = {b"WEBP": FileType.WEBP, b"WAVE": FileType.WAV, b"AVI ": FileType.AVI}
_HEIF_BRANDS = frozenset({b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"msf1", b"avif", b"avis"})
PDF_SEARCH_WINDOW = SIGNATURE_BYTES


def detect_type(head: bytes) -> FileType:
    if head[:4] == b"RIFF" and len(head) >= 12:
        return _RIFF_KINDS.get(head[8:12], FileType.UNKNOWN)
    if head[4:8] == b"ftyp":
        return FileType.HEIF if head[8:12] in _HEIF_BRANDS else FileType.MP4
    for prefix, file_type in _PREFIXES:
        if head.startswith(prefix):
            return file_type
    if b"%PDF-" in head[:PDF_SEARCH_WINDOW]:
        return FileType.PDF
    return FileType.UNKNOWN


def extension_of(name: str) -> str:
    dot = name.rfind(".")
    if dot <= 0 or dot == len(name) - 1:
        return ""
    return name[dot:].lower()


def expected_type(extension: str) -> FileType | None:
    for file_type, profile in _PROFILES.items():
        if extension in profile.extensions:
            return file_type
    return None


def extension_mismatch(extension: str, detected: FileType) -> FileType | None:
    expected = expected_type(extension)
    if expected is None or extension in detected.extensions:
        return None
    return expected
