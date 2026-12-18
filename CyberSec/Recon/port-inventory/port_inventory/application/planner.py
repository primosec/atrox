from __future__ import annotations

import math

from port_inventory.application.options import MAX_PROBES, MAX_WORKERS, PUBLIC_MAX_RATE, InventoryOptions
from port_inventory.domain.errors import InvalidOptionError
from port_inventory.domain.result import ScanPlan
from port_inventory.domain.scope import Scope, ensure_in_scope, ensure_network_in_scope
from port_inventory.domain.services import ServiceCatalog
from port_inventory.domain.target import InventoryTarget, hosts_of

HOSTNAME_NOTE = (
    "O nome será resolvido pelo DNS do sistema na execução; o endereço obtido passa pela mesma regra de escopo "
    "antes de qualquer conexão"
)


def build_plan(target: InventoryTarget, options: InventoryOptions, catalog: ServiceCatalog) -> ScanPlan:
    scope = _scope(target, options)
    hosts = len(hosts_of(target.network)) if target.network is not None else 1
    ports = options.ports or catalog.ports(options.port_set)
    origin = "informadas em --ports" if options.ports else f"conjunto {options.port_set.value}"
    notes: list[str] = []
    rate = options.rate
    if scope is not Scope.LAB and options.authorized_public and rate > PUBLIC_MAX_RATE:
        rate = PUBLIC_MAX_RATE
        notes.append(f"Taxa limitada a {PUBLIC_MAX_RATE} conexões por segundo fora de rede privada")
    if scope is None:
        notes.append(HOSTNAME_NOTE)
    probes = hosts * len(ports)
    workers = min(MAX_WORKERS, probes, math.ceil(rate * options.timeout) + 1)
    minimum = probes / rate
    maximum = max(minimum, probes * options.timeout / workers) + options.timeout
    if probes > MAX_PROBES:
        raise InvalidOptionError(
            f"{probes} conexões planejadas ({hosts} hosts x {len(ports)} portas), acima do limite de {MAX_PROBES}: "
            "reduza a rede ou a lista de portas"
        )
    if minimum > options.budget:
        raise InvalidOptionError(
            f"{probes} conexões a {rate} por segundo levam pelo menos {minimum:.0f} s, acima do orçamento de "
            f"{options.budget:g} s: reduza a rede ou as portas, ou aumente a taxa"
        )
    if maximum > options.budget:
        notes.append(
            "Se muitos hosts não responderem, o tempo pode acabar antes do fim; o que faltar aparece como não testado"
        )
    return ScanPlan(
        target=target,
        scope=scope,
        host_count=hosts,
        ports=ports,
        ports_origin=origin,
        rate=rate,
        workers=workers,
        timeout=options.timeout,
        banner=options.banner,
        minimum_seconds=minimum,
        maximum_seconds=min(maximum, options.budget + options.timeout),
        budget=options.budget,
        notes=tuple(notes),
    )


def _scope(target: InventoryTarget, options: InventoryOptions) -> Scope | None:
    if target.network is not None:
        return ensure_network_in_scope(target.network)
    if target.address is not None:
        return ensure_in_scope(target.address, authorized_public=options.authorized_public)
    return None
