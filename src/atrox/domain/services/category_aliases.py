from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from types import MappingProxyType

_SEPARATORS = re.compile(r"[\s_]+")

CATEGORY_ALIASES: Mapping[str, str] = MappingProxyType(
    {
        "exploit": "exploitation",
        "exploits": "exploitation",
        "exploracao": "exploitation",
        "malwares": "malware",
        "malware-analysis": "malware",
        "malware-research": "malware",
        "analise-de-malware": "malware",
        "pentesting": "pentest",
        "pen-test": "pentest",
        "penetration-testing": "pentest",
        "reconnaissance": "recon",
        "reconhecimento": "recon",
        "osint": "recon",
        "networking": "network",
        "net": "network",
        "rede": "network",
        "redes": "network",
        "forensic": "forensics",
        "forense": "forensics",
        "dfir": "forensics",
        "script": "scripts",
        "utils": "scripts",
        "utilities": "scripts",
        "utilitarios": "scripts",
        "report": "reports",
        "reporting": "reports",
        "relatorio": "reports",
        "relatorios": "reports",
    }
)


def normalize_category_name(raw: str) -> str:
    decomposed = unicodedata.normalize("NFKD", raw.strip().lower())
    ascii_text = "".join(character for character in decomposed if not unicodedata.combining(character))
    return _SEPARATORS.sub("-", ascii_text)


def canonical_category_slug(raw: str) -> str:
    normalized = normalize_category_name(raw)
    return CATEGORY_ALIASES.get(normalized, normalized)
