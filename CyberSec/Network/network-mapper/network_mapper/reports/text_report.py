from __future__ import annotations

from collections.abc import Sequence

from network_mapper import TOOL_NAME, TOOL_VERSION
from network_mapper.domain.discovery import service_of
from network_mapper.domain.result import ActiveHost, MapPlan, MapResult
from network_mapper.domain.scope import SCOPE_LABEL, IpNetwork
from network_mapper.domain.target import network_of
from network_mapper.reports.presentation import (
    ACTIVE_TRAFFIC,
    AUTHORIZATION,
    EMPTY,
    EVIDENCE_CAVEAT,
    active_label,
    detection,
    duration,
    hardware_label,
    local_in_target,
    markers,
    networks_text,
    number,
    observations,
    services,
    status_label,
)

INDENT = "  "
LABEL_WIDTH = 24
COLUMN_GAP = "  "
MAX_NAME_WIDTH = 40
ADDRESS_WIDTH = 15
HEADERS = ("Endereço", "Detecção", "MAC", "Fabricante ou tipo", "Nome", "Marcadores")


def render_plan(plan: MapPlan) -> str:
    ports = ", ".join(f"{port} {service_of(port)}" for port in plan.ports)
    rows = [
        _row("Alvo", plan.target.label),
        _row("Redes", networks_text(plan)),
        _row("Escopo", SCOPE_LABEL),
        _row("Tráfego", ACTIVE_TRAFFIC),
        _row("Método", "conexão TCP completa, encerrada em seguida, sem enviar dados; depois, leitura do cache ARP"),
        _row("Portas de descoberta", ports),
        _row("Hosts", number(plan.host_count)),
        _row("Conexões", f"{number(plan.probes)}, no máximo {plan.rate} por segundo e {plan.workers} simultâneas"),
        _row("Espera por conexão", f"{plan.timeout * 1_000:.0f} ms"),
        _row("Nomes (PTR)", "sim, pelo resolvedor do sistema" if plan.names else "não"),
        _row("Duração estimada", f"de {duration(plan.minimum_seconds)} a {duration(plan.maximum_seconds)}"),
        *plan.notes,
        AUTHORIZATION,
    ]
    return f"{TOOL_NAME} {TOOL_VERSION}\n" + _section("Plano", rows)


def render_text(result: MapResult) -> str:
    sections = [_summary(result), _hosts(result), _map(result), _observations(result)]
    return "\n".join(section for section in sections if section)


def _summary(result: MapResult) -> str:
    plan = result.plan
    rows = [
        _row("Alvo", plan.target.label),
        _row("Redes", networks_text(plan)),
        _row("Situação", status_label(result)),
        _row("Hosts ativos", active_label(result)),
        _row("Conexões testadas", f"{number(result.tested)} de {number(plan.probes)}"),
        _row("Gateway padrão", ", ".join(str(gateway) for gateway in result.gateways) or "não encontrado"),
        _row("Este computador", ", ".join(str(address) for address in local_in_target(result)) or "fora do alvo"),
        _row("Cache ARP", "lido" if result.arp_available else "indisponível"),
        _row("Duração", f"{result.duration_seconds:.2f} s"),
    ]
    return _section("Resumo", rows)


def _hosts(result: MapResult) -> str:
    if not result.hosts:
        return _section("Hosts ativos", ["Nenhum host ativo encontrado entre os testados", EVIDENCE_CAVEAT])
    table = [HEADERS, *(_columns(host) for host in result.hosts)]
    widths = [max(len(row[index]) for row in table) for index in range(len(HEADERS))]
    lines = [
        COLUMN_GAP.join(cell.ljust(width) for cell, width in zip(row, widths, strict=True)).rstrip() for row in table
    ]
    return _section("Hosts ativos", [*lines, EVIDENCE_CAVEAT])


def _columns(host: ActiveHost) -> tuple[str, ...]:
    name = host.name[:MAX_NAME_WIDTH] if host.name else EMPTY
    mac = host.hardware.mac if host.hardware is not None else EMPTY
    return (str(host.address), detection(host), mac, hardware_label(host), name, ", ".join(markers(host)) or EMPTY)


def _map(result: MapResult) -> str:
    rows: list[str] = []
    networks = result.plan.target.networks
    for network in networks:
        rows.extend(_network_block(network, result.hosts))
    outside = [gateway for gateway in result.gateways if network_of(gateway, networks) is None]
    rows.extend(f"Gateway padrão {gateway} (fora do alvo)" for gateway in outside)
    return _section("Mapa", rows)


def _network_block(network: IpNetwork, hosts: Sequence[ActiveHost]) -> list[str]:
    inside = [host for host in hosts if host.address.version == network.version and host.address in network]
    ordered = sorted(inside, key=lambda host: (not host.gateway, not host.this_computer, int(host.address)))
    rows = [f"Rede {network} ({number(len(inside))} ativo(s))"]
    rows.extend(f"{INDENT}+-- {_map_line(host)}" for host in ordered)
    if not inside:
        rows.append(f"{INDENT}+-- nenhum host ativo")
    return rows


def _map_line(host: ActiveHost) -> str:
    tags = " ".join(f"[{marker}]" for marker in markers(host))
    details = [hardware_label(host)] if host.hardware is not None else []
    if host.name:
        details.append(host.name)
    if host.open_ports:
        details.append(f"serviços: {', '.join(services(host))}")
    text = " ".join(part for part in (tags, "; ".join(details)) if part)
    return f"{host.address!s:<{ADDRESS_WIDTH}} {text}".rstrip()


def _observations(result: MapResult) -> str:
    rows = observations(result)
    return _section("Observações", rows) if rows else ""


def _row(label: str, value: str) -> str:
    return f"{label:<{LABEL_WIDTH}}{value}"


def _section(title: str, rows: Sequence[str]) -> str:
    return "\n".join([title, "-" * len(title), *(f"{INDENT}{row}" for row in rows)]) + "\n"
