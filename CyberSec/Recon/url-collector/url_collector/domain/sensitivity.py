from __future__ import annotations

import re

MASK = "***"
SENSITIVE_FRAGMENTS = (
    "token",
    "secret",
    "passw",
    "senha",
    "pwd",
    "session",
    "sessao",
    "sessid",
    "jwt",
    "bearer",
    "credential",
    "apikey",
    "accesskey",
    "privatekey",
    "signature",
    "authoriz",
    "cookie",
    "csrf",
    "xsrf",
)
SENSITIVE_WORDS = frozenset({"key", "auth", "sig", "pass", "pw", "sid", "otp", "pin", "chave", "ticket", "code"})
SECRET_VALUES = (
    re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"),
    re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"xox[abposr]-[A-Za-z0-9-]{10,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
)
CAMEL_BOUNDARY = re.compile(r"([a-z0-9])([A-Z])")
NON_ALPHANUMERIC = re.compile(r"[^a-z0-9]+")


def is_sensitive_name(name: str) -> bool:
    compact = NON_ALPHANUMERIC.sub("", name.lower())
    if any(fragment in compact for fragment in SENSITIVE_FRAGMENTS):
        return True
    words = NON_ALPHANUMERIC.split(CAMEL_BOUNDARY.sub(r"\1 \2", name).lower())
    return any(word in SENSITIVE_WORDS for word in words)


def looks_like_secret(value: str) -> bool:
    return any(pattern.search(value) for pattern in SECRET_VALUES)
