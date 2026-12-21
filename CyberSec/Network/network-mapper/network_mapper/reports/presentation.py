from __future__ import annotations

from collections import Counter

from network_mapper.domain.discovery import service_of
from network_mapper.domain.result import ActiveHost, MapPlan, MapResult
from network_mapper.domain.scope import IpAddress
from network_mapper.domain.target import network_of

ACTIVE_TRAFFIC = "ativa, contato direto com os hosts da rede"
AUTHORIZATION = "Tráfego ativo: use somente em redes próprias ou com autorização por escrito."
EVIDENCE_CAVEAT = (
    "Ativo quer dizer que o host respondeu (TCP) ou está no cache ARP; silêncio não prova que o endereço está livre."
)
EMPTY = "-"
THIS_COMPUTER = "este computador"
GATEWAY = "gateway padrão"


def number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def duration(seconds: float) -> str:
    return "menos de 1 s" if seconds < 1 else f"{seconds:.0f} s"


def ports_text(ports: tuple[int, ...]) -> str:
    return ",".join(str(port) for port in ports)


def networks_text(plan: MapPlan) -> str:
    return ", ".join(str(network) for network in plan.target.networks)


def detection(host: ActiveHost) -> str:
    parts: list[str] = []
    if host.open_ports:
        parts.append(f"TCP aberta {ports_text(host.open_ports)}")
    elif host.refused_ports:
        parts.append("TCP recusada")
    if host.via_arp:
        parts.append("ARP")
    return " + ".join(parts)


def hardware_label(host: ActiveHost) -> str:
    return host.hardware.label if host.hardware is not None else EMPTY


def markers(host: ActiveHost) -> tuple[str, ...]:
    found: list[str] = []
    if host.this_computer:
        found.append(THIS_COMPUTER)
    if host.gateway:
        found.append(GATEWAY)
    return tuple(found)


def services(host: ActiveHost) -> tuple[str, ...]:
    return tuple(service_of(port) for port in host.open_ports)


def describe_host(host: ActiveHost) -> str:
    details = [*markers(host)]
    if host.hardware is not None:
        details.append(host.hardware.label)
    if host.name:
        details.append(host.name)
    return f"{host.address} ({', '.join(details)})" if details else str(host.address)


def local_in_target(result: MapResult) -> tuple[IpAddress, ...]:
    return tuple(
        address for address in result.local_addresses if network_of(address, result.plan.target.networks) is not None
    )


def hardware_summary(result: MapResult) -> str:
    counts = Counter(host.hardware.label for host in result.hosts if host.hardware is not None)
    return "; ".join(f"{label}: {count}" for label, count in counts.most_common())


def status(result: MapResult) -> str:
    if result.interrupted:
        return "interrupted"
    if not result.succeeded:
        return "failed"
    return "partial" if result.untested else "ok"


def status_label(result: MapResult) -> str:
    return {
        "interrupted": "interrompido, resultado parcial",
        "failed": "nenhuma conexão feita com sucesso",
        "partial": "parcial, o tempo acabou antes do fim",
        "ok": "concluído",
    }[status(result)]


def active_label(result: MapResult) -> str:
    text = f"{number(len(result.hosts))} de {number(result.plan.host_count)}"
    if result.only_arp_count:
        text += f" ({number(result.only_arp_count)} só pelo ARP)"
    return text


def observations(result: MapResult) -> tuple[str, ...]:
    rows = [*result.errors, *result.notes]
    if result.untested:
        rows.append(f"{number(result.untested)} conexão(ões) planejada(s) não testada(s)")
    if result.failed:
        rows.append(f"{number(result.failed)} conexão(ões) com falha local")
    return tuple(rows)
