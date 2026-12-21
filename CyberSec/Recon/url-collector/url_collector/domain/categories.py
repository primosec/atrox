from __future__ import annotations

from enum import Enum
from urllib.parse import unquote


class Category(Enum):
    PAGES = "pages"
    SERVER_CODE = "server_code"
    SCRIPTS = "scripts"
    STYLES = "styles"
    IMAGES = "images"
    DOCUMENTS = "documents"
    DATA = "data"
    ARCHIVES = "archives"
    BACKUPS = "backups"
    CONFIG = "config"
    MEDIA = "media"
    OTHER = "other"

    @property
    def label(self) -> str:
        return CATEGORY_LABELS[self]


CATEGORY_LABELS = {
    Category.PAGES: "Páginas e rotas",
    Category.SERVER_CODE: "Código de servidor",
    Category.SCRIPTS: "Scripts",
    Category.STYLES: "Estilos",
    Category.IMAGES: "Imagens",
    Category.DOCUMENTS: "Documentos",
    Category.DATA: "Dados",
    Category.ARCHIVES: "Compactados",
    Category.BACKUPS: "Backups e cópias",
    Category.CONFIG: "Configuração",
    Category.MEDIA: "Fontes e mídia",
    Category.OTHER: "Outros",
}
EXTENSIONS: dict[Category, frozenset[str]] = {
    Category.PAGES: frozenset({"html", "htm", "xhtml", "shtml"}),
    Category.SERVER_CODE: frozenset(
        {
            "php",
            "php3",
            "php4",
            "php5",
            "php7",
            "phtml",
            "asp",
            "aspx",
            "ashx",
            "asmx",
            "axd",
            "jsp",
            "jspx",
            "do",
            "action",
            "cgi",
            "pl",
            "py",
            "rb",
            "cfm",
        }
    ),
    Category.SCRIPTS: frozenset({"js", "mjs", "cjs", "jsx", "ts", "tsx", "map", "wasm"}),
    Category.STYLES: frozenset({"css", "scss", "sass", "less"}),
    Category.IMAGES: frozenset({"png", "jpg", "jpeg", "gif", "svg", "webp", "ico", "bmp", "tif", "tiff", "avif"}),
    Category.DOCUMENTS: frozenset(
        {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt", "ods", "odp", "rtf", "txt", "md", "epub"}
    ),
    Category.DATA: frozenset({"json", "jsonld", "xml", "csv", "tsv", "rss", "atom", "db", "sqlite", "sqlite3", "mdb"}),
    Category.ARCHIVES: frozenset({"zip", "rar", "7z", "tar", "gz", "tgz", "bz2", "xz", "zst", "war", "jar", "apk"}),
    Category.BACKUPS: frozenset(
        {"bak", "old", "orig", "backup", "bkp", "swp", "swo", "tmp", "temp", "save", "sav", "copy", "sql", "dump"}
    ),
    Category.CONFIG: frozenset(
        {
            "env",
            "ini",
            "yml",
            "yaml",
            "conf",
            "cfg",
            "config",
            "toml",
            "properties",
            "htaccess",
            "htpasswd",
            "npmrc",
            "ds_store",
        }
    ),
    Category.MEDIA: frozenset({"woff", "woff2", "ttf", "otf", "eot", "mp3", "mp4", "webm", "ogg", "wav", "avi", "mov"}),
}
CATEGORY_BY_EXTENSION = {extension: category for category, names in EXTENSIONS.items() for extension in names}
BACKUP_SUFFIX = "~"
ENV_PREFIX = ".env"


def file_name(path: str) -> str:
    return unquote(path.rsplit("/", 1)[-1]).lower()


def extension_of(name: str) -> str:
    _, dot, extension = name.rpartition(".")
    return extension if dot else ""


def classify(path: str) -> Category:
    name = file_name(path)
    if not name:
        return Category.PAGES
    if name.endswith(BACKUP_SUFFIX):
        return Category.BACKUPS
    if name.startswith(ENV_PREFIX):
        return Category.CONFIG
    extension = extension_of(name)
    if not extension:
        return Category.PAGES
    return CATEGORY_BY_EXTENSION.get(extension, Category.OTHER)
