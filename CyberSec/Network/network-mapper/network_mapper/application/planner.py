from __future__ import annotations

import math

from network_mapper.application.options import MAX_WORKERS, NAMES_SECONDS, MapOptions
from network_mapper.domain.discovery import DISCOVERY_PORTS
from network_mapper.domain.errors import InvalidOptionError
from network_mapper.domain.result import MapPlan
from network_mapper.domain.target import MAX_HOSTS, MapTarget

MAX_CONNECTIONS = MAX_HOSTS * len(DISCOVERY_PORTS)
NAMES_NOTE = (
    "Com --names, o nome reverso (PTR) de cada host ativo é pedido ao resolvedor do sistema, que consulta o "
    f"servidor DNS configurado; até {NAMES_SECONDS:g} s no total"
)


def build_plan(target: MapTarget, options: MapOptions) -> MapPlan:
    hosts = target.host_count
    ports = DISCOVERY_PORTS
    probes = hosts * len(ports)
    budget = options.sweep_budget
    workers = min(MAX_WORKERS, probes, math.ceil(options.rate * options.timeout) + 1)
    minimum = probes / options.rate
    maximum = max(minimum, probes * options.timeout / workers) + options.timeout
    if probes > MAX_CONNECTIONS:
        raise InvalidOptionError(f"{probes} conexões planejadas, acima do limite de {MAX_CONNECTIONS}")
    if minimum > budget:
        raise InvalidOptionError(
            f"{probes} conexões a {options.rate} por segundo levam pelo menos {minimum:.0f} s, acima do orçamento "
            f"de {budget:g} s: aumente a taxa ou reduza a rede"
        )
    notes = list(target.notes)
    if maximum > budget:
        notes.append(
            "Se muitos hosts não responderem, o tempo pode acabar antes do fim; o que faltar aparece como não testado"
        )
    if options.names:
        notes.append(NAMES_NOTE)
    extra = NAMES_SECONDS if options.names else 0.0
    return MapPlan(
        target=target,
        host_count=hosts,
        ports=ports,
        rate=options.rate,
        workers=workers,
        timeout=options.timeout,
        names=options.names,
        minimum_seconds=minimum,
        maximum_seconds=min(maximum, budget + options.timeout) + extra,
        budget=budget,
        notes=tuple(notes),
    )
