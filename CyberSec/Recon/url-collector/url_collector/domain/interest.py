from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from urllib.parse import unquote

from url_collector.domain.categories import Category, extension_of, file_name


class Interest(Enum):
    ADMIN = "admin"
    LOGIN = "login"
    API = "api"
    GRAPHQL = "graphql"
    API_DOCS = "api_docs"
    VERSION_CONTROL = "version_control"
    UPLOAD = "upload"
    DEBUG = "debug"
    BACKUP = "backup"
    CONFIG = "config"
    SOURCE_MAP = "source_map"

    @property
    def label(self) -> str:
        return INTEREST_LABELS[self]


INTEREST_LABELS = {
    Interest.ADMIN: "painel administrativo",
    Interest.LOGIN: "login e autenticação",
    Interest.API: "API",
    Interest.GRAPHQL: "GraphQL",
    Interest.API_DOCS: "documentação de API",
    Interest.VERSION_CONTROL: "controle de versão exposto",
    Interest.UPLOAD: "envio de arquivos",
    Interest.DEBUG: "depuração ou diagnóstico",
    Interest.BACKUP: "backup ou cópia",
    Interest.CONFIG: "arquivo de configuração",
    Interest.SOURCE_MAP: "mapa de código-fonte",
}
WORD_SPLIT = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True, slots=True)
class InterestRule:
    interest: Interest
    words: frozenset[str] = frozenset()
    segments: frozenset[str] = frozenset()
    prefixes: tuple[str, ...] = ()

    def matches(self, segment: str, words: frozenset[str]) -> bool:
        if segment in self.segments or segment.startswith(self.prefixes):
            return True
        return not self.words.isdisjoint(words)


RULES = (
    InterestRule(
        Interest.ADMIN,
        words=frozenset(
            {
                "admin",
                "administrator",
                "administrador",
                "administracao",
                "phpmyadmin",
                "adminer",
                "painel",
                "cpanel",
                "webadmin",
                "backoffice",
                "manager",
                "console",
            }
        ),
    ),
    InterestRule(
        Interest.LOGIN,
        words=frozenset(
            {"login", "logon", "signin", "entrar", "sso", "oauth", "oauth2", "auth", "authenticate", "saml", "cas"}
        ),
        segments=frozenset({"sign-in", "sign_in", "log-in", "log_in"}),
    ),
    InterestRule(Interest.API, words=frozenset({"api", "apis"}), segments=frozenset({"rest"})),
    InterestRule(Interest.GRAPHQL, words=frozenset({"graphql", "graphiql", "gql"})),
    InterestRule(
        Interest.API_DOCS,
        words=frozenset({"swagger", "openapi", "redoc", "apidocs"}),
        segments=frozenset({"api-docs", "api_docs"}),
    ),
    InterestRule(
        Interest.VERSION_CONTROL,
        segments=frozenset({".svn", ".hg", ".bzr", "_darcs", "cvs"}),
        prefixes=(".git",),
    ),
    InterestRule(Interest.UPLOAD, words=frozenset({"upload", "uploads", "uploader", "fileupload", "anexo", "anexos"})),
    InterestRule(
        Interest.DEBUG,
        words=frozenset({"debug", "phpinfo", "trace", "actuator", "profiler", "heapdump", "elmah", "xdebug"}),
        segments=frozenset({"server-status", "server-info"}),
    ),
    InterestRule(Interest.BACKUP, words=frozenset({"backup", "backups", "bkp", "dump", "dumps"})),
)
CATEGORY_INTERESTS = {
    Category.BACKUPS: Interest.BACKUP,
    Category.CONFIG: Interest.CONFIG,
}
SOURCE_MAP_EXTENSION = "map"


def interests_of(path: str, category: Category) -> tuple[Interest, ...]:
    found: dict[Interest, None] = {}
    for segment in _segments(path):
        words = frozenset(word for word in WORD_SPLIT.split(segment) if word)
        for rule in RULES:
            if rule.matches(segment, words):
                found[rule.interest] = None
    extra = CATEGORY_INTERESTS.get(category)
    if extra is not None:
        found[extra] = None
    if extension_of(file_name(path)) == SOURCE_MAP_EXTENSION:
        found[Interest.SOURCE_MAP] = None
    return tuple(interest for interest in Interest if interest in found)


def _segments(path: str) -> tuple[str, ...]:
    return tuple(unquote(segment).lower() for segment in path.split("/") if segment)
