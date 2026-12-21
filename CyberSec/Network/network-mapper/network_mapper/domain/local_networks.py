from __future__ import annotations

import ipaddress
from collections.abc import Iterable

from network_mapper.domain.environment import ConnectedRoute, HostContext
from network_mapper.domain.errors import LocalNetworkError
from network_mapper.domain.scope import IpAddress, is_private_network
from network_mapper.domain.target import MAX_HOSTS, MAX_IPV4_ADDRESSES, MapTarget, local_target

FALLBACK_PREFIX = 24
UNAVAILABLE = (
    "--local depende das tabelas do Linux em /proc/net e elas não estão disponíveis neste sistema: "
    "informe a rede privada como alvo"
)


def select_local_networks(context: HostContext, source: IpAddress | None) -> MapTarget:
    if not context.available:
        raise LocalNetworkError(UNAVAILABLE)
    private = [route for route in context.connected if is_private_network(route.network)]
    interface, origin = _primary_interface(context, private, source)
    own = tuple(address for address in (source, *context.addresses) if isinstance(address, ipaddress.IPv4Address))
    chosen: list[ipaddress.IPv4Network] = []
    notes = [origin]
    for route in (route for route in private if route.interface == interface):
        network = _fit(route, own, notes)
        if network is None or network in chosen:
            continue
        if _host_count((*chosen, network)) > MAX_HOSTS:
            notes.append(f"{network} não cabe no limite de {MAX_HOSTS} hosts por execução: informe-a como alvo")
            continue
        chosen.append(network)
    notes.extend(_left_out(context.connected, private, interface))
    if not chosen:
        raise LocalNetworkError(
            f"Nenhuma rede privada de até /22 encontrada na interface {interface}: informe a rede como alvo"
        )
    return local_target(tuple(chosen), tuple(notes))


def _primary_interface(
    context: HostContext, private: list[ConnectedRoute], source: IpAddress | None
) -> tuple[str, str]:
    primary = context.primary_default
    if primary is not None:
        own = f", este computador {source}" if source is not None else ""
        return primary.interface, (
            f"Rede escolhida pela rota padrão: interface {primary.interface}, gateway {primary.gateway}{own}"
        )
    if len(private) == 1:
        return private[0].interface, f"Sem rota padrão: usada a única rede privada conectada ({private[0].interface})"
    listed = ", ".join(_describe(route) for route in private) or "nenhuma"
    raise LocalNetworkError(
        f"Sem rota padrão e com {len(private)} redes privadas conectadas ({listed}): informe a rede como alvo"
    )


def _fit(
    route: ConnectedRoute, own: tuple[ipaddress.IPv4Address, ...], notes: list[str]
) -> ipaddress.IPv4Network | None:
    if route.network.num_addresses <= MAX_IPV4_ADDRESSES:
        return route.network
    inside = next((address for address in own if address in route.network), None)
    if inside is None:
        notes.append(f"{_describe(route)} é maior que /22 e não contém endereço deste computador: não mapeada")
        return None
    reduced = ipaddress.IPv4Network((inside, FALLBACK_PREFIX), strict=False)
    notes.append(f"{_describe(route)} é maior que /22: mapeada só a {reduced}, onde está este computador")
    return reduced


def _left_out(connected: Iterable[ConnectedRoute], private: list[ConnectedRoute], interface: str) -> tuple[str, ...]:
    others = [_describe(route) for route in private if route.interface != interface]
    public = [_describe(route) for route in connected if route not in private and not route.network.is_loopback]
    notes: list[str] = []
    if others:
        notes.append(f"Também conectadas e não mapeadas (informe uma delas como alvo): {', '.join(others)}")
    if public:
        notes.append(f"Redes conectadas que não são privadas, nunca mapeadas: {', '.join(public)}")
    return tuple(notes)


def _host_count(networks: tuple[ipaddress.IPv4Network, ...]) -> int:
    return sum(1 for network in networks for _ in network.hosts())


def _describe(route: ConnectedRoute) -> str:
    return f"{route.network} ({route.interface})"
