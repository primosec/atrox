from __future__ import annotations

import ipaddress
from collections.abc import Callable

import pytest

from network_mapper.application.options import MapOptions
from network_mapper.domain.discovery import DISCOVERY_PORTS
from network_mapper.domain.environment import NeighborReading
from network_mapper.domain.errors import InvalidOptionError
from network_mapper.domain.hardware import DeviceKind
from network_mapper.domain.result import ProbeOutcome, ProbeState
from tests.fakes import (
    CONTEXT,
    OPEN,
    REFUSED,
    FakeEnvironment,
    FakeResolver,
    FakeSweeper,
    build_service,
    neighbor,
)

ARP_READING = NeighborReading(
    True,
    (
        neighbor("192.168.10.1", "50:c7:bf:00:00:01"),
        neighbor("192.168.10.30", "52:54:00:12:34:56"),
        neighbor("192.168.10.31", "3a:11:22:33:44:55"),
        neighbor("10.20.0.1", "b8:27:eb:aa:bb:cc"),
    ),
)


@pytest.mark.parametrize(
    "build",
    [
        lambda: MapOptions(rate=0),
        lambda: MapOptions(rate=501),
        lambda: MapOptions(timeout_ms=99),
        lambda: MapOptions(timeout_ms=2_001),
        lambda: MapOptions(budget=10),
        lambda: MapOptions(budget=271),
    ],
)
def test_options_out_of_range_are_refused(build: Callable[[], MapOptions]) -> None:
    with pytest.raises(InvalidOptionError):
        build()


def test_plan_touches_nothing() -> None:
    sweeper, environment, resolver = FakeSweeper(), FakeEnvironment(), FakeResolver()

    plan = build_service(sweeper, environment, resolver).plan("192.168.10.0/24", MapOptions(names=True))

    assert (plan.host_count, plan.probes) == (254, 254 * len(DISCOVERY_PORTS))
    assert plan.ports == DISCOVERY_PORTS
    assert plan.budget == 260
    assert "servidor DNS configurado" in plan.notes[-1]
    assert sweeper.settings == []
    assert environment.calls == []
    assert resolver.calls == []


def test_largest_network_fits_the_budget_by_default() -> None:
    plan = build_service().plan("10.4.0.0/22")

    assert plan.host_count == 1_022
    assert plan.minimum_seconds < plan.budget == 270
    assert plan.workers == 101


def test_plans_that_do_not_fit_are_refused() -> None:
    with pytest.raises(InvalidOptionError, match="orçamento"):
        build_service().plan("192.168.10.0/24", MapOptions(rate=1))
    with pytest.raises(InvalidOptionError, match="orçamento"):
        build_service().plan("10.4.0.0/22", MapOptions(rate=26, names=True))
    assert build_service().plan("10.4.0.0/22", MapOptions(rate=27)).probes == 7_154


def test_slow_plans_warn_about_partial_results() -> None:
    plan = build_service().plan("10.4.0.0/22", MapOptions(rate=27, timeout_ms=2_000, budget=266))

    assert any("pode acabar antes do fim" in note for note in plan.notes)


def test_hosts_are_interleaved() -> None:
    sweeper = FakeSweeper()

    build_service(sweeper).map("192.168.10.0/30")

    assert sweeper.probes[:4] == [
        ("192.168.10.1", 22),
        ("192.168.10.2", 22),
        ("192.168.10.1", 53),
        ("192.168.10.2", 53),
    ]


def test_map_combines_tcp_arp_markers_and_vendors() -> None:
    sweeper = FakeSweeper(
        {
            ("192.168.10.1", 53): OPEN,
            ("192.168.10.1", 80): OPEN,
            ("192.168.10.1", 22): REFUSED,
            ("192.168.10.20", 22): OPEN,
            ("192.168.10.40", 445): REFUSED,
        }
    )
    environment = FakeEnvironment(reading=ARP_READING)

    result = build_service(sweeper, environment).map("192.168.10.0/24")

    hosts = {str(host.address): host for host in result.hosts}
    assert list(hosts) == ["192.168.10.1", "192.168.10.20", "192.168.10.30", "192.168.10.31", "192.168.10.40"]
    gateway = hosts["192.168.10.1"]
    assert (gateway.open_ports, gateway.refused_ports, gateway.via_arp, gateway.gateway) == (
        (53, 80),
        (22,),
        True,
        True,
    )
    assert gateway.hardware is not None
    assert gateway.hardware.vendor is not None
    assert gateway.hardware.vendor.name == "TP-Link"
    assert hosts["192.168.10.20"].this_computer
    assert hosts["192.168.10.20"].hardware is None
    virtual = hosts["192.168.10.30"]
    assert virtual.only_arp
    assert virtual.hardware is not None
    assert virtual.hardware.vendor is not None
    assert virtual.hardware.vendor.kind is DeviceKind.VIRTUAL
    assert hosts["192.168.10.31"].hardware is not None
    assert hosts["192.168.10.31"].hardware.label == "endereço aleatório ou virtual"
    assert hosts["192.168.10.40"].refused_ports == (445,)
    assert result.only_arp_count == 2
    assert result.gateways == CONTEXT.gateways
    assert result.arp_available
    assert result.succeeded
    assert environment.calls == ["context", "neighbors"]


def test_silence_and_unreachable_prove_nothing() -> None:
    sweeper = FakeSweeper({("10.0.0.1", 80): ProbeOutcome(ProbeState.UNREACHABLE)})

    result = build_service(sweeper).map("10.0.0.0/30")

    assert result.hosts == ()
    assert result.succeeded


def test_local_failures_are_not_a_success() -> None:
    broken = ProbeOutcome(ProbeState.ERROR, detail="Falha local ao conectar: Permission denied")

    result = build_service(FakeSweeper(default=broken)).map("10.0.0.1")

    assert not result.succeeded
    assert result.failed == len(DISCOVERY_PORTS)
    assert result.errors == ("Falha local ao conectar: Permission denied",)


def test_partial_sweep_counts_untested() -> None:
    result = build_service(FakeSweeper(limit=3, out_of_time=True)).map("10.0.0.1")

    assert (result.tested, result.untested) == (3, len(DISCOVERY_PORTS) - 3)
    assert result.out_of_time


def test_names_are_requested_only_for_active_hosts() -> None:
    sweeper = FakeSweeper({("192.168.10.5", 80): OPEN})
    resolver = FakeResolver({"192.168.10.5": "nas.lab"}, unanswered=1)

    result = build_service(sweeper, resolver=resolver).map("192.168.10.0/24", MapOptions(names=True))

    assert resolver.calls == [("192.168.10.5",)]
    assert result.hosts[0].name == "nas.lab"
    assert any("sem resposta" in note for note in result.notes)


def test_names_are_skipped_after_an_interruption() -> None:
    resolver = FakeResolver()

    result = build_service(FakeSweeper(default=OPEN, interrupted=True), resolver=resolver).map(
        "10.0.0.1", MapOptions(names=True)
    )

    assert resolver.calls == []
    assert result.interrupted


def test_interruption_while_resolving_names_is_reported() -> None:
    resolver = FakeResolver(interrupted=True)

    result = build_service(FakeSweeper(default=OPEN), resolver=resolver).map("10.0.0.1", MapOptions(names=True))

    assert result.interrupted


def test_missing_arp_and_ipv6_are_noted() -> None:
    environment = FakeEnvironment(reading=NeighborReading(False))

    result = build_service(environment=environment).map("fd00::/126")

    assert not result.arp_available
    assert any("Cache ARP indisponível" in note for note in result.notes)
    assert any("IPv6" in note for note in result.notes)


def test_network_answering_for_everyone_is_flagged() -> None:
    result = build_service(FakeSweeper(default=REFUSED)).map("10.0.0.0/27")

    assert any("Quase todos os endereços" in note for note in result.notes)
    assert not build_service(FakeSweeper(default=REFUSED)).map("127.0.0.0/27").notes


def test_local_target_uses_the_route_lookup_without_traffic() -> None:
    environment = FakeEnvironment()

    target = build_service(environment=environment).local_target()

    assert environment.calls == ["context", "source 192.168.10.1"]
    assert target.networks == (ipaddress.IPv4Network("192.168.10.0/24"),)
    assert "este computador 192.168.10.20" in target.notes[0]


def test_public_source_address_is_ignored() -> None:
    environment = FakeEnvironment(source=ipaddress.IPv4Address("8.8.8.8"))

    target = build_service(environment=environment).local_target()

    assert "este computador" not in target.notes[0]
