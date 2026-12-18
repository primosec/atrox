from __future__ import annotations

from collections.abc import Callable

import pytest

from port_inventory.application.options import InventoryOptions
from port_inventory.domain.errors import InvalidOptionError, OutOfScopeError
from port_inventory.domain.result import PortState, ProbeOutcome
from port_inventory.domain.scope import Scope
from port_inventory.domain.services import PortSet
from tests.fakes import FILTERED, OPEN, FakeResolver, FakeSweeper, build_service


@pytest.mark.parametrize(
    "build",
    [
        lambda: InventoryOptions(rate=0),
        lambda: InventoryOptions(rate=501),
        lambda: InventoryOptions(timeout_ms=99),
        lambda: InventoryOptions(timeout_ms=2_001),
        lambda: InventoryOptions(budget=0),
        lambda: InventoryOptions(budget=271),
    ],
)
def test_options_out_of_range_are_refused(build: Callable[[], InventoryOptions]) -> None:
    with pytest.raises(InvalidOptionError):
        build()


def test_plan_touches_nothing() -> None:
    sweeper, resolver = FakeSweeper(), FakeResolver()
    service = build_service(sweeper, resolver)

    plan = service.plan("192.168.1.0/24", InventoryOptions(port_set=PortSet.WEB))
    named = service.plan("servidor.lab")

    assert plan.scope is Scope.LAB
    assert (plan.host_count, plan.probes) == (254, 254 * len(plan.ports))
    assert named.scope is None
    assert "regra de escopo" in named.notes[0]
    assert sweeper.settings == []
    assert resolver.calls == []


def test_default_scan_of_a_full_lan_fits_the_budget() -> None:
    assert build_service().plan("192.168.1.0/24").minimum_seconds < 270


def test_explicit_ports_replace_the_set() -> None:
    plan = build_service().plan("10.0.0.1", InventoryOptions(ports=(1, 2)))

    assert plan.ports == (1, 2)
    assert plan.ports_origin == "informadas em --ports"
    assert plan.workers == 2


def test_oversized_plans_are_refused() -> None:
    service = build_service()

    with pytest.raises(InvalidOptionError, match="acima do limite"):
        service.plan("192.168.1.0/24", InventoryOptions(port_set=PortSet.SYSTEM))
    with pytest.raises(InvalidOptionError, match="orçamento"):
        service.plan("10.0.0.1", InventoryOptions(port_set=PortSet.SYSTEM, rate=1))


def test_public_address_is_slowed_down() -> None:
    options = InventoryOptions(authorized_public=True, rate=500)

    plan = build_service().plan("8.8.8.8", options)

    assert plan.scope is Scope.PUBLIC
    assert plan.rate == 20
    assert "Taxa limitada" in plan.notes[0]
    assert build_service().plan("10.0.0.1", options).rate == 500


def test_inventory_groups_results_by_host() -> None:
    sweeper = FakeSweeper(
        {
            ("10.0.0.1", 22): ProbeOutcome(PortState.OPEN, banner="SSH-2.0-teste"),
            ("10.0.0.1", 80): FILTERED,
            ("10.0.0.2", 22): FILTERED,
            ("10.0.0.2", 80): FILTERED,
        }
    )

    result = build_service(sweeper).inventory("10.0.0.0/30", InventoryOptions(ports=(22, 80)))

    assert sweeper.probes == [("10.0.0.1", 22), ("10.0.0.2", 22), ("10.0.0.1", 80), ("10.0.0.2", 80)]
    first, second = result.hosts
    assert [(item.port, item.service_name, item.banner) for item in first.open_ports] == [(22, "SSH", "SSH-2.0-teste")]
    assert first.filtered == 1
    assert not second.responded
    assert result.responding_hosts == (first,)
    assert result.succeeded
    assert result.untested == 0


def test_hostname_is_resolved_once_and_pinned() -> None:
    sweeper = FakeSweeper()
    resolver = FakeResolver({"servidor.lab": ("fd00::5", "192.168.1.5", "192.168.1.6")})

    result = build_service(sweeper, resolver).inventory("servidor.lab", InventoryOptions(ports=(22,)))

    assert sweeper.probes == [("192.168.1.5", 22)]
    assert resolver.calls == ["servidor.lab"]
    assert result.plan.scope is Scope.LAB
    assert result.notes == ("servidor.lab resolvido para 192.168.1.5; não testados: 192.168.1.6, fd00::5",)


@pytest.mark.parametrize("address", ["8.8.8.8", "169.254.169.254", "::ffff:8.8.8.8"])
def test_hostname_pointing_outside_the_scope_is_refused_before_contact(address: str) -> None:
    sweeper = FakeSweeper()

    with pytest.raises(OutOfScopeError):
        build_service(sweeper, FakeResolver({"x.lab": (address,)})).inventory("x.lab")
    assert sweeper.settings == []


def test_public_hostname_keeps_the_public_rate() -> None:
    sweeper = FakeSweeper()
    service = build_service(sweeper, FakeResolver({"x.example": ("8.8.8.8",)}))

    service.inventory("x.example", InventoryOptions(authorized_public=True, rate=300, ports=(80,)))

    assert sweeper.settings[0].rate == 20


def test_resolution_failure_is_a_failed_result() -> None:
    result = build_service().inventory("nada.lab")

    assert not result.succeeded
    assert result.errors == ("Não foi possível resolver nada.lab",)
    assert not build_service(resolver=FakeResolver({"v.lab": ()})).inventory("v.lab").succeeded


def test_local_failures_are_not_a_success() -> None:
    broken = ProbeOutcome(PortState.ERROR, detail="Falha local ao conectar: Permission denied")

    result = build_service(FakeSweeper(default=broken)).inventory("10.0.0.1", InventoryOptions(ports=(1, 2)))

    assert not result.succeeded
    assert result.errors == ("Falha local ao conectar: Permission denied",)


def test_partial_sweep_counts_untested() -> None:
    sweeper = FakeSweeper(limit=3, out_of_time=True)

    result = build_service(sweeper).inventory("10.0.0.1", InventoryOptions(ports=tuple(range(1, 11))))

    assert (result.tested, result.untested) == (3, 7)
    assert result.out_of_time


def test_host_accepting_everything_is_flagged() -> None:
    result = build_service(FakeSweeper(default=OPEN)).inventory("10.0.0.1")

    assert "aceitou quase todas as portas" in result.notes[0]
