from __future__ import annotations

import ipaddress
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from network_mapper.domain.environment import Neighbor
from network_mapper.domain.hardware import VendorCatalog
from network_mapper.domain.result import ActiveHost, ProbeRecord, ProbeState
from network_mapper.domain.scope import IpAddress, canonical


@dataclass(frozen=True, slots=True)
class Surroundings:
    neighbors: tuple[Neighbor, ...]
    local_addresses: tuple[IpAddress, ...]
    gateways: tuple[ipaddress.IPv4Address, ...]


def assemble_hosts(
    addresses: Sequence[IpAddress],
    records: Sequence[ProbeRecord],
    surroundings: Surroundings,
    vendors: VendorCatalog,
) -> tuple[ActiveHost, ...]:
    grouped: dict[str, list[ProbeRecord]] = defaultdict(list)
    for record in records:
        grouped[record.address].append(record)
    macs = {neighbor.address: neighbor.mac for neighbor in surroundings.neighbors}
    hosts: list[ActiveHost] = []
    for address in addresses:
        host = _host(address, grouped.get(str(address), []), macs.get(address), surroundings, vendors)
        if host is not None:
            hosts.append(host)
    return tuple(sorted(hosts, key=lambda host: (host.address.version, host.address)))


def with_names(hosts: Sequence[ActiveHost], names: Mapping[str, str]) -> tuple[ActiveHost, ...]:
    return tuple(replace(host, name=names.get(str(host.address), "")) for host in hosts)


def failures(records: Sequence[ProbeRecord], limit: int) -> tuple[str, ...]:
    details = dict.fromkeys(
        record.outcome.detail
        for record in records
        if record.outcome.state is ProbeState.ERROR and record.outcome.detail
    )
    return tuple(details)[:limit]


def _host(
    address: IpAddress,
    records: Sequence[ProbeRecord],
    mac: str | None,
    surroundings: Surroundings,
    vendors: VendorCatalog,
) -> ActiveHost | None:
    opened = _ports(records, ProbeState.OPEN)
    refused = _ports(records, ProbeState.REFUSED)
    if not opened and not refused and mac is None:
        return None
    return ActiveHost(
        address=canonical(address),
        open_ports=opened,
        refused_ports=refused,
        via_arp=mac is not None,
        hardware=vendors.identify(mac) if mac is not None else None,
        this_computer=address in surroundings.local_addresses,
        gateway=address in surroundings.gateways,
    )


def _ports(records: Sequence[ProbeRecord], state: ProbeState) -> tuple[int, ...]:
    return tuple(sorted(record.port for record in records if record.outcome.state is state))
