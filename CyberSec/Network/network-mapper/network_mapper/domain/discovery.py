from __future__ import annotations

DISCOVERY_SERVICES: dict[int, str] = {
    22: "SSH",
    53: "DNS",
    80: "HTTP",
    135: "RPC do Windows",
    443: "HTTPS",
    445: "SMB",
    8080: "HTTP alternativo",
}
DISCOVERY_PORTS: tuple[int, ...] = tuple(sorted(DISCOVERY_SERVICES))


def service_of(port: int) -> str:
    return DISCOVERY_SERVICES.get(port, str(port))
