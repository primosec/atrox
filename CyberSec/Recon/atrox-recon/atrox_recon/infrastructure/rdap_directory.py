from __future__ import annotations

import ipaddress
import threading
import time
from collections.abc import Callable

from atrox_recon.application.ports import JsonFetcher
from atrox_recon.domain.errors import ProtocolError

IANA_BOOTSTRAP_BASE = "https://data.iana.org/rdap/"
DNS_REGISTRY = "dns.json"
IPV4_REGISTRY = "ipv4.json"
IPV6_REGISTRY = "ipv6.json"
BOOTSTRAP_MAX_BYTES = 2_000_000
CACHE_SECONDS = 86_400.0
SERVICE_FIELDS = 2
HTTPS_PREFIX = "https://"

Service = tuple[tuple[str, ...], tuple[str, ...]]


class IanaRdapDirectory:
    def __init__(
        self,
        fetcher: JsonFetcher,
        *,
        base_url: str = IANA_BOOTSTRAP_BASE,
        cache_seconds: float = CACHE_SECONDS,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._fetcher = fetcher
        self._base_url = base_url if base_url.endswith("/") else base_url + "/"
        self._cache_seconds = cache_seconds
        self._monotonic = monotonic
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[float, tuple[Service, ...]]] = {}

    @property
    def bootstrap_location(self) -> str:
        return self._base_url

    def domain_url(self, domain: str, *, timeout: float) -> str | None:
        services = self._services(DNS_REGISTRY, timeout)
        labels = domain.lower().split(".")
        for size in range(len(labels), 0, -1):
            suffix = ".".join(labels[-size:])
            for keys, urls in services:
                if suffix in keys:
                    return _endpoint(urls, f"domain/{domain}")
        return None

    def ip_url(self, address: str, *, timeout: float) -> str | None:
        ip = ipaddress.ip_address(address)
        services = self._services(IPV4_REGISTRY if ip.version == 4 else IPV6_REGISTRY, timeout)
        best: tuple[str, ...] = ()
        best_prefix = -1
        for keys, urls in services:
            for key in keys:
                network = _network(key)
                if network is not None and _contains(network, ip) and network.prefixlen > best_prefix:
                    best, best_prefix = urls, network.prefixlen
        return _endpoint(best, f"ip/{ip}") if best else None

    def _services(self, registry: str, timeout: float) -> tuple[Service, ...]:
        now = self._monotonic()
        with self._lock:
            cached = self._cache.get(registry)
        if cached is not None and cached[0] > now:
            return cached[1]
        payload = self._fetcher.fetch_json(self._base_url + registry, timeout=timeout, max_bytes=BOOTSTRAP_MAX_BYTES)
        services = parse_services(payload)
        with self._lock:
            self._cache[registry] = (now + self._cache_seconds, services)
        return services


def parse_services(payload: object) -> tuple[Service, ...]:
    if not isinstance(payload, dict) or not isinstance(payload.get("services"), list):
        raise ProtocolError("Arquivo de bootstrap RDAP em formato inesperado")
    services: list[Service] = []
    for entry in payload["services"]:
        if not isinstance(entry, list) or len(entry) < SERVICE_FIELDS:
            continue
        keys, urls = entry[0], entry[1]
        if isinstance(keys, list) and isinstance(urls, list):
            services.append(
                (
                    tuple(key.lower() for key in keys if isinstance(key, str)),
                    tuple(url for url in urls if isinstance(url, str)),
                )
            )
    return tuple(services)


def _endpoint(urls: tuple[str, ...], path: str) -> str | None:
    base = next((url for url in urls if url.lower().startswith(HTTPS_PREFIX)), None)
    if base is None:
        return None
    return (base if base.endswith("/") else base + "/") + path


def _network(text: str) -> ipaddress.IPv4Network | ipaddress.IPv6Network | None:
    try:
        return ipaddress.ip_network(text, strict=False)
    except ValueError:
        return None


def _contains(
    network: ipaddress.IPv4Network | ipaddress.IPv6Network,
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> bool:
    if network.version != ip.version:
        return False
    return int(network.network_address) <= int(ip) <= int(network.broadcast_address)
