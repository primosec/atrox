from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

COLLECTED = "2026-12-21T13:52:37.925407+00:00"
HOSTILE = "<img src=x onerror=alert(1)> [clique](http://evil.example) ![i](https://evil.example/p.png) `x` | *y* _z_"


def recon(*, finished_at: str = COLLECTED) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "tool": {"id": "recon.atrox_recon", "name": "ATROX Recon", "version": "0.1.0"},
        "target": {"kind": "domain", "value": "example.com", "display": "example.com"},
        "status": "ok",
        "started_at": "2026-12-21T13:52:36.773878+00:00",
        "finished_at": finished_at,
        "summary": ["DNS: 2 IPv4, 2 IPv6, 1 MX, 2 NS"],
        "findings": [
            {"severity": "high", "code": "tls.expired", "message": "Certificado expirado em 2026-01-01"},
            {
                "severity": "low",
                "code": "http.server_version",
                "message": "O cabeçalho Server expõe versão: nginx/1.18",
            },
            {"severity": "estranha", "code": "dns.zero_ttl", "message": "Registros com TTL 0 em: example.com"},
        ],
        "errors": ["rdap: tempo esgotado"],
        "data": {
            "domain": {
                "domain": "example.com",
                "ipv4_addresses": ["104.20.23.154"],
                "ipv6_addresses": ["2606:4700:10::6814:179a"],
                "name_servers": ["elliott.ns.cloudflare.com"],
                "mail_exchangers": ["0 .", "10 mx.example.com"],
            },
            "ip": {
                "addresses": [
                    {
                        "address": "104.20.23.154",
                        "scope": "público",
                        "network_name": "CLOUDFLARENET",
                        "cidrs": ["104.16.0.0/12"],
                        "organization": "Cloudflare, Inc.",
                        "asn": {"number": 13335, "prefix": "104.20.16.0/20", "name": "CLOUDFLARENET"},
                    }
                ]
            },
            "subdomains": {
                "entries": [{"name": "www.example.com", "resolution": "resolved", "addresses": ["1.2.3.4"]}]
            },
            "tls": {
                "host": "example.com",
                "port": 443,
                "verified": False,
                "tls_version": "TLSv1.3",
                "certificate": {"not_after": "2026-01-01T00:00:00+00:00"},
            },
            "http": {
                "final_url": "https://example.com/",
                "server": "nginx/1.18",
                "powered_by": "",
                "technologies": ["PHP"],
            },
        },
    }


def tech_fingerprint(*, final_url: str = "https://example.com/") -> dict[str, Any]:
    return {
        "schema_version": 1,
        "tool": {"id": "recon.tech_fingerprint", "version": "0.1.0"},
        "target": "https://example.com/",
        "status": "ok",
        "started_at": "2026-12-21T13:52:33.905894+00:00",
        "finished_at": "2026-12-21T13:52:33.993753+00:00",
        "tls_verification": True,
        "plan": [{"method": "GET", "destination": "https://example.com/", "description": "", "traffic": "ativa"}],
        "response": {
            "requested_url": "https://example.com/",
            "final_url": final_url,
            "status": 200,
            "reason": "OK",
            "content_type": "text/html; charset=utf-8",
            "redirects": [],
            "notes": [],
        },
        "technologies": [
            {
                "name": "Cloudflare",
                "category": "cdn",
                "category_label": "CDN e proxy",
                "version": None,
                "version_source": None,
                "confidence": 100,
                "evidence": [{"source": "header", "key": "server", "value": "cloudflare"}],
                "implied_by": [],
            },
            {
                "name": "nginx",
                "category": "web_server",
                "category_label": "Servidor web",
                "version": "1.18.0",
                "version_source": "header",
                "confidence": 100,
                "evidence": [{"source": "header", "key": "server", "value": "nginx/1.18.0"}],
                "implied_by": [],
            },
        ],
        "unidentified_declarations": [{"source": "header", "key": "x-generator", "value": "Gerador 2"}],
        "errors": [],
    }


def tech_fingerprint_plan() -> dict[str, Any]:
    return {"schema_version": 1, "target": "https://example.com/", "plan": []}


def asn_explorer() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "tool": {"id": "recon.asn_explorer", "version": "0.1.0"},
        "target": {"kind": "asn", "value": "AS3333", "asn": 3333, "address": None},
        "status": "ok",
        "asn": 3333,
        "started_at": "2026-12-21T13:52:15.427249+00:00",
        "finished_at": "2026-12-21T13:52:20.636097+00:00",
        "origin": None,
        "registry": {
            "registry": "RIPE NCC",
            "name": "RIPE-NCC-AS",
            "organization": "Reseaux IP Europeens Network Coordination Centre (RIPE NCC)",
            "country": None,
            "abuse_emails": ["abuse@ripe.net"],
        },
        "routing": {"holder": "RIPE-NCC-AS", "announced": True, "block": "Assigned by RIPE NCC"},
        "prefixes": {
            "total": 2,
            "ipv4": 1,
            "ipv6": 1,
            "withdrawn": 1,
            "listed": [{"prefix": "193.0.0.0/21", "active": True}, {"prefix": "2001:67c:2e8::/48", "active": False}],
        },
        "neighbours": {"total": 916, "listed": []},
        "skipped": [],
        "errors": [{"section": "neighbours", "message": "tempo esgotado"}],
        "notes": [],
        "sources": [],
    }


def port_inventory(*, banner: str | None = HOSTILE) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "tool": {"id": "recon.port_inventory", "version": "0.1.0"},
        "target": {"kind": "address", "value": "127.0.0.1", "address": "127.0.0.1"},
        "status": "ok",
        "started_at": "2026-12-21T13:51:39.924832+00:00",
        "finished_at": "2026-12-21T13:51:40.136216+00:00",
        "plan": {"scope": "lab"},
        "connections": {"planned": 3, "tested": 3, "untested": 0},
        "open_ports": 2,
        "unlisted_open_ports": 0,
        "hosts": [
            {
                "address": "127.0.0.1",
                "open": [
                    {
                        "port": 2375,
                        "service": "Docker API sem TLS",
                        "attention": "controle total do host sem autenticação: feche ou exija TLS mútuo",
                        "banner": None,
                    },
                    {"port": 6379, "service": "Redis", "attention": None, "banner": banner},
                ],
                "closed": 1,
            }
        ],
        "observations": [],
    }


def port_inventory_plan() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "tool": {"id": "recon.port_inventory", "version": "0.1.0"},
        "target": {"kind": "address", "value": "127.0.0.1", "address": "127.0.0.1"},
        "plan": {"scope": "lab"},
    }


def network_mapper() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "tool": {"id": "network.network_mapper", "version": "0.1.0"},
        "target": {"kind": "network", "value": "192.168.1.0/29", "networks": ["192.168.1.0/29"]},
        "status": "partial",
        "started_at": "2026-12-21T13:51:44.718008+00:00",
        "finished_at": "2026-12-21T13:51:45.131661+00:00",
        "environment": {"arp_cache": True, "default_gateways": ["192.168.1.1"], "this_computer": ["192.168.1.5"]},
        "active_hosts": 2,
        "only_arp_hosts": 1,
        "hosts": [
            {
                "address": "192.168.1.1",
                "evidence": {"open_ports": [53, 80], "refused_ports": [], "arp": True},
                "services": ["DNS", "HTTP"],
                "mac": "aa:bb:cc:dd:ee:ff",
                "hardware_label": "roteador",
                "name": None,
                "markers": ["default-gateway"],
            },
            {
                "address": "127.0.0.1",
                "evidence": {"open_ports": [], "refused_ports": [22], "arp": False},
                "services": [],
                "mac": None,
                "markers": ["this-computer"],
            },
        ],
        "observations": ["O tempo acabou antes de testar tudo"],
    }


def url_collector() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "tool": {"id": "recon.url_collector", "version": "0.1.0"},
        "scope": {"domain": "example.com", "include_subdomains": True},
        "status": "ok",
        "started_at": "2026-12-21T13:52:06.857985+00:00",
        "finished_at": "2026-12-21T13:52:06.858418+00:00",
        "sources": [{"kind": "file", "location": "/srv/coleta/urls.txt", "status": "ok"}],
        "counts": {"unique": 4, "hosts": 1, "interesting": 3, "credentials_removed": 2},
        "hosts": [{"host": "example.com", "urls": 4}],
        "sensitive_parameters": [{"name": "token", "count": 1}],
        "interesting": [
            {"url": "https://example.com/.git/config", "category": "pages", "reasons": ["version_control"]},
            {"url": "https://example.com/admin/login?token=***", "category": "pages", "reasons": ["admin", "login"]},
            {"url": "https://example.com/novo", "category": "pages", "reasons": ["desconhecido"]},
        ],
        "unlisted_interesting": 0,
        "observations": [],
    }


def metadata_extractor() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "tool": {"id": "recon.metadata_extractor", "name": "ATROX Metadata Extractor", "version": "0.1.0"},
        "target": {"path": "/srv/coleta/publicar", "kind": "directory"},
        "status": "ok",
        "started_at": "2026-12-21T13:52:06.929643+00:00",
        "finished_at": "2026-12-21T13:52:06.931021+00:00",
        "summary": {"files_planned": 3, "files_read": 3, "files_with_metadata": 2, "findings": {"high": 1}},
        "files": [
            {
                "path": "foto.jpg",
                "type_label": "imagem JPEG",
                "status": "analyzed",
                "gps": [{"latitude": -25.43, "longitude": -49.27}],
                "findings": [
                    {
                        "kind": "gps",
                        "severity": "high",
                        "title": "Coordenadas GPS",
                        "explanation": "Mostram onde o arquivo foi criado.",
                        "evidence": "-25.430000, -49.270000",
                    }
                ],
                "details_omitted": False,
            },
            {
                "path": "relatorio.pdf",
                "type_label": "documento PDF",
                "status": "analyzed",
                "findings": [
                    {
                        "kind": "names",
                        "severity": "medium",
                        "title": HOSTILE,
                        "explanation": "Identificam autores.",
                        "evidence": "senha=[REDACTED] token=***",
                    }
                ],
                "details_omitted": False,
            },
            {"path": "leia.txt", "type_label": "tipo não reconhecido", "status": "unsupported", "findings": []},
            {"path": "grande.docx", "status": "analyzed", "finding_count": 4, "details_omitted": True},
        ],
        "observations": [],
    }


ALL_SAMPLES: dict[str, Callable[[], dict[str, Any]]] = {
    "atrox-recon.json": recon,
    "tech-fingerprint.json": tech_fingerprint,
    "asn-explorer.json": asn_explorer,
    "port-inventory.json": port_inventory,
    "network-mapper.json": network_mapper,
    "url-collector.json": url_collector,
    "metadata-extractor.json": metadata_extractor,
}


def write_json(path: Path, document: object) -> Path:
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def populate(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, builder in ALL_SAMPLES.items():
        write_json(folder / name, builder())
    return folder
