from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

REDACTED = "[REDACTED]"

_SENSITIVE_KEY = re.compile(
    r"(pass(?!ive(?![a-z]))|secret|token|api[_-]?key|auth(?!or(?:i[sz]ed|ity|s)?(?![a-z]))"
    r"|bearer|credential|private[_-]?key|session|cookie)",
    re.IGNORECASE,
)

_INLINE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?P<prefix>(?<![A-Za-z0-9_])-{0,2}(?:[A-Za-z0-9]+[_.-])*"
        r"(?:pass(?:word|wd|phrase)?|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|auth|key)"
        r"[\"']?\s*[=:]\s*[\"']?)(?P<value>[^\s\"',;&]+)",
        re.IGNORECASE,
    ),
    re.compile(r"(?P<prefix>\bAuthorization\s*[:=]\s*(?:Basic|Digest|Negotiate)\s+)(?P<value>\S+)", re.IGNORECASE),
    re.compile(r"(?P<prefix>\bBearer\s+)(?P<value>[A-Za-z0-9._~+/=-]+)", re.IGNORECASE),
    re.compile(r"(?P<prefix>://[^/\s:@]+:)(?P<value>[^@\s]+)(?=@)"),
    re.compile(r"(?P<prefix>)(?P<value>-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----)"),
    re.compile(r"(?P<prefix>)(?P<value>\b(?:AKIA|ASIA)[0-9A-Z]{16}\b)"),
    re.compile(r"(?P<prefix>)(?P<value>\bgh[pousr]_[A-Za-z0-9]{30,}\b)"),
    re.compile(r"(?P<prefix>)(?P<value>\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b)"),
)


class SecretRedactor:
    def redact_text(self, text: str) -> str:
        redacted = text
        for pattern in _INLINE_PATTERNS:
            redacted = pattern.sub(lambda match: f"{match.group('prefix')}{REDACTED}", redacted)
        return redacted

    def redact_arguments(self, arguments: Iterable[str]) -> tuple[str, ...]:
        result: list[str] = []
        hide_next = False
        for argument in arguments:
            if hide_next:
                result.append(REDACTED)
            elif _expects_secret(argument):
                result.append(argument)
            else:
                result.append(self.redact_text(argument))
            hide_next = _expects_secret(argument)
        return tuple(result)

    def redact_mapping(self, values: Mapping[str, str]) -> dict[str, str]:
        return {
            key: REDACTED if _SENSITIVE_KEY.search(key) else self.redact_text(value) for key, value in values.items()
        }


def _expects_secret(argument: str) -> bool:
    return argument.startswith("-") and "=" not in argument and _SENSITIVE_KEY.search(argument) is not None
