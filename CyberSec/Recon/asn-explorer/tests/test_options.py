from __future__ import annotations

from collections.abc import Callable

import pytest

from asn_explorer.application.options import ExplorerOptions
from asn_explorer.domain.errors import InvalidOptionError


def test_defaults_are_valid() -> None:
    options = ExplorerOptions()

    assert (options.timeout, options.max_prefixes, options.max_neighbours) == (20.0, 30, 15)
    assert options.include_routing is True


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (lambda: ExplorerOptions(timeout=0), "tempo máximo"),
        (lambda: ExplorerOptions(timeout=46), "tempo máximo"),
        (lambda: ExplorerOptions(max_prefixes=-1), "prefixos listados"),
        (lambda: ExplorerOptions(max_prefixes=10_001), "prefixos listados"),
        (lambda: ExplorerOptions(max_neighbours=1_001), "vizinhos listados"),
    ],
)
def test_out_of_range_values_are_refused(build: Callable[[], ExplorerOptions], message: str) -> None:
    with pytest.raises(InvalidOptionError, match=message):
        build()


def test_limits_are_inclusive() -> None:
    assert ExplorerOptions(timeout=1, max_prefixes=0, max_neighbours=0).timeout == 1
    assert ExplorerOptions(timeout=45, max_prefixes=10_000, max_neighbours=1_000).max_prefixes == 10_000
