from __future__ import annotations

from collections.abc import Sequence

from port_inventory import TOOL_NAME, TOOL_VERSION
from port_inventory.domain.ports import describe_ports
from port_inventory.domain.result import HostInventory, InventoryResult, OpenPort, ScanPlan
from port_inventory.reports.presentation import (
    ACTIVE_TRAFFIC,
    AUTHORIZATION,
    SERVICE_CAVEAT,
    authority,
    duration,
    listed_ports,
    number,
    observations,
    scope_label,
    status_label,
)

INDENT = "  "
LABEL_WIDTH = 24


def render_plan(plan: ScanPlan) -> str:
    rows = [
        _row("Alvo", plan.target.label),
        _row("Escopo", scope_label(plan)),
        _row("Tráfego", ACTIVE_TRAFFIC),
        _row("Método", "conexão TCP completa, encerrada em seguida; nenhum dado é enviado"),
        _row("Hosts", number(plan.host_count)),
        _row("Portas", f"{number(len(plan.ports))} ({plan.ports_origin}): {describe_ports(plan.ports)}"),
        _row("Conexões", f"{number(plan.probes)}, no máximo {plan.rate} por segundo e {plan.workers} simultâneas"),
        _row("Espera por conexão", f"{plan.timeout * 1_000:.0f} ms"),
        _row("Leitura de banner", "sim, só o que o serviço enviar sozinho" if plan.banner else "não"),
        _row("Duração estimada", f"de {duration(plan.minimum_seconds)} a {duration(plan.maximum_seconds)}"),
        *plan.notes,
        AUTHORIZATION,
    ]
    return f"{TOOL_NAME} {TOOL_VERSION}\n" + _section("Plano", rows)


def render_text(result: InventoryResult) -> str:
    sections = [
        _summary(result),
        *(_host(host, ports) for host, ports in listed_ports(result)),
        _attention(result),
        _observations(result),
    ]
    return "\n".join(section for section in sections if section)


def _summary(result: InventoryResult) -> str:
    plan = result.plan
    return _section(
        "Resumo",
        [
            _row("Alvo", plan.target.label),
            _row("Escopo", scope_label(plan)),
            _row("Situação", status_label(result)),
            _row("Hosts que responderam", f"{number(len(result.responding_hosts))} de {number(plan.host_count)}"),
            _row("Portas abertas", number(result.open_count)),
            _row("Conexões testadas", f"{number(result.tested)} de {number(plan.probes)}"),
            _row("Duração", f"{result.duration_seconds:.2f} s"),
        ],
    )


def _host(host: HostInventory, ports: Sequence[OpenPort]) -> str:
    rows: list[str] = []
    for item in ports:
        rows.append(f"{item.port:<7}{item.service_name}")
        if item.banner:
            rows.append(f"{INDENT * 2}   banner: {item.banner}")
    if not host.open_ports:
        rows.append("Nenhuma porta aberta entre as testadas")
    rows.append(
        f"Fechadas: {number(host.closed)}; sem resposta: {number(host.filtered)}; "
        f"inalcançáveis: {number(host.unreachable)}"
    )
    return _section(f"Host {host.address} ({number(len(host.open_ports))} aberta(s))", rows)


def _attention(result: InventoryResult) -> str:
    rows = [
        f"{authority(host.address, item.port)} {item.service_name}: {item.attention}"
        for host, ports in listed_ports(result)
        for item in ports
        if item.attention
    ]
    return _section("Pontos de atenção", [*rows, SERVICE_CAVEAT]) if rows else ""


def _observations(result: InventoryResult) -> str:
    rows = observations(result)
    return _section("Observações", rows) if rows else ""


def _row(label: str, value: str) -> str:
    return f"{label:<{LABEL_WIDTH}}{value}"


def _section(title: str, rows: Sequence[str]) -> str:
    return "\n".join([title, "-" * len(title), *(f"{INDENT}{row}" for row in rows)]) + "\n"
