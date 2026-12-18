from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class EvidenceSource(StrEnum):
    HEADER = "header"
    COOKIE = "cookie"
    META = "meta"
    SCRIPT = "script"
    LINK = "link"
    HTML = "html"

    @property
    def label(self) -> str:
        return _SOURCE_LABELS[self]

    @property
    def keyed(self) -> bool:
        return self in {EvidenceSource.HEADER, EvidenceSource.META}


_SOURCE_LABELS: dict[EvidenceSource, str] = {
    EvidenceSource.HEADER: "cabeçalho",
    EvidenceSource.COOKIE: "cookie",
    EvidenceSource.META: "meta tag",
    EvidenceSource.SCRIPT: "script",
    EvidenceSource.LINK: "link",
    EvidenceSource.HTML: "HTML",
}


class Category(StrEnum):
    CMS = "cms"
    ECOMMERCE = "e-commerce"
    SITE_GENERATOR = "gerador-de-site"
    WEB_SERVER = "servidor-web"
    CDN = "cdn"
    CACHE = "cache"
    HOSTING = "hospedagem"
    SECURITY = "seguranca"
    LANGUAGE = "linguagem"
    BACKEND_FRAMEWORK = "framework-backend"
    FRONTEND_FRAMEWORK = "framework-frontend"
    JS_LIBRARY = "biblioteca-js"
    ANALYTICS = "analytics"
    PAYMENT = "pagamento"
    FONTS = "fontes"

    @property
    def label(self) -> str:
        return _CATEGORY_LABELS[self]

    @property
    def order(self) -> int:
        return list(Category).index(self)


_CATEGORY_LABELS: dict[Category, str] = {
    Category.WEB_SERVER: "Servidor web",
    Category.CDN: "CDN e proxy",
    Category.HOSTING: "Hospedagem",
    Category.SECURITY: "Segurança",
    Category.LANGUAGE: "Linguagem",
    Category.BACKEND_FRAMEWORK: "Framework de backend",
    Category.FRONTEND_FRAMEWORK: "Framework de frontend",
    Category.JS_LIBRARY: "Biblioteca JavaScript",
    Category.CMS: "CMS",
    Category.ECOMMERCE: "E-commerce",
    Category.SITE_GENERATOR: "Gerador de site",
    Category.ANALYTICS: "Analytics e marketing",
    Category.PAYMENT: "Pagamento",
    Category.FONTS: "Fontes e ícones",
    Category.CACHE: "Cache",
}


@dataclass(frozen=True, slots=True)
class Rule:
    source: EvidenceSource
    pattern: re.Pattern[str]
    key: str = ""
    version_group: int = 0
    weight: int = 100


@dataclass(frozen=True, slots=True)
class Technology:
    name: str
    category: Category
    rules: tuple[Rule, ...] = ()
    implies: tuple[str, ...] = ()
