from __future__ import annotations

from urllib.parse import urlencode

from atrox_recon.application.ports import JsonFetcher
from atrox_recon.domain.errors import ProtocolError

CRT_SH_ENDPOINT = "https://crt.sh/"
CRT_SH_NAME = "crt.sh (Certificate Transparency)"
MAX_ENTRIES = 20_000
NAME_FIELDS = ("name_value", "common_name")


class CrtShSource:
    def __init__(self, fetcher: JsonFetcher) -> None:
        self._fetcher = fetcher

    @property
    def name(self) -> str:
        return CRT_SH_NAME

    def location(self, domain: str) -> str:
        return f"{CRT_SH_ENDPOINT}?{urlencode({'q': f'%.{domain}', 'output': 'json'})}"

    def collect(self, domain: str, *, timeout: float, max_bytes: int) -> tuple[str, ...]:
        payload = self._fetcher.fetch_json(self.location(domain), timeout=timeout, max_bytes=max_bytes)
        if not isinstance(payload, list):
            raise ProtocolError("Resposta inesperada do crt.sh")
        names: list[str] = []
        for entry in payload[:MAX_ENTRIES]:
            if not isinstance(entry, dict):
                continue
            for field in NAME_FIELDS:
                value = entry.get(field)
                if isinstance(value, str):
                    names.extend(value.splitlines())
        return tuple(dict.fromkeys(names))
