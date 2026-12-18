from __future__ import annotations

from port_inventory.domain.result import HostInventory, InventoryResult, OpenPort, ScanPlan

MAX_LISTED_PORTS = 1_000
ACTIVE_TRAFFIC = "ativa, contato direto com o alvo"
AUTHORIZATION = "Tráfego ativo: use somente em equipamentos próprios ou com autorização por escrito."
SERVICE_CAVEAT = "O serviço é o mais comum naquela porta, não uma identificação confirmada."


def number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def duration(seconds: float) -> str:
    return "menos de 1 s" if seconds < 1 else f"{seconds:.0f} s"


def scope_label(plan: ScanPlan) -> str:
    return plan.scope.label if plan.scope else "definido depois de resolver o nome"


def listed_ports(result: InventoryResult) -> tuple[tuple[HostInventory, tuple[OpenPort, ...]], ...]:
    remaining = MAX_LISTED_PORTS
    listed: list[tuple[HostInventory, tuple[OpenPort, ...]]] = []
    for host in result.responding_hosts:
        ports = host.open_ports[:remaining]
        remaining -= len(ports)
        listed.append((host, ports))
    return tuple(listed)


def hidden_ports(result: InventoryResult) -> int:
    return max(0, result.open_count - MAX_LISTED_PORTS)


def authority(address: str, port: int) -> str:
    return f"[{address}]:{port}" if ":" in address else f"{address}:{port}"


def status(result: InventoryResult) -> str:
    if result.interrupted:
        return "interrupted"
    if not result.succeeded:
        return "failed"
    return "partial" if result.untested else "ok"


def status_label(result: InventoryResult) -> str:
    return {
        "interrupted": "interrompido, resultado parcial",
        "failed": "nenhuma porta testada com sucesso",
        "partial": "parcial, o tempo acabou antes do fim",
        "ok": "concluído",
    }[status(result)]


def observations(result: InventoryResult) -> tuple[str, ...]:
    rows = [*result.errors, *result.notes]
    if result.untested and not result.errors:
        rows.append(f"{number(result.untested)} conexão(ões) planejada(s) não testada(s)")
    if hidden_ports(result):
        rows.append(f"{number(hidden_ports(result))} porta(s) aberta(s) além do limite de listagem")
    failed = sum(host.failed for host in result.hosts)
    if failed:
        rows.append(f"{number(failed)} conexão(ões) com falha local")
    return tuple(rows)
