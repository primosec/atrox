from __future__ import annotations

from datetime import timedelta

import pytest

from atrox.domain.entities import LockoutState
from atrox.domain.services import LockoutPolicy
from tests.fakes import DEFAULT_NOW


@pytest.fixture
def policy() -> LockoutPolicy:
    return LockoutPolicy()


def _fail(policy: LockoutPolicy, times: int) -> LockoutState:
    state = LockoutState()
    for _ in range(times):
        state = policy.register_failure(state, DEFAULT_NOW)
    return state


@pytest.mark.parametrize("failures", [1, 2, 3, 4])
def test_register_failure_does_not_lock_within_free_attempts(policy: LockoutPolicy, failures: int) -> None:
    state = _fail(policy, failures)

    assert state.failed_attempts == failures
    assert state.locked_until is None
    assert policy.remaining_seconds(state, DEFAULT_NOW) == 0


@pytest.mark.parametrize(
    ("failures", "expected_delay"),
    [(5, 30), (6, 60), (7, 120), (8, 240), (9, 480), (10, 900), (11, 900), (40, 900)],
)
def test_register_failure_delay_doubles_until_cap(policy: LockoutPolicy, failures: int, expected_delay: int) -> None:
    state = _fail(policy, failures)

    assert state.locked_until == DEFAULT_NOW + timedelta(seconds=expected_delay)
    assert policy.remaining_seconds(state, DEFAULT_NOW) == expected_delay


def test_lock_is_never_permanent_after_many_failures(policy: LockoutPolicy) -> None:
    state = _fail(policy, 1_000)

    assert policy.remaining_seconds(state, DEFAULT_NOW + timedelta(seconds=policy.max_delay_seconds)) == 0


def test_remaining_seconds_rounds_partial_seconds_up(policy: LockoutPolicy) -> None:
    state = LockoutState(failed_attempts=5, locked_until=DEFAULT_NOW + timedelta(seconds=10, milliseconds=1))

    assert policy.remaining_seconds(state, DEFAULT_NOW) == 11


def test_remaining_seconds_is_zero_after_lock_expires(policy: LockoutPolicy) -> None:
    state = _fail(policy, 5)

    assert policy.remaining_seconds(state, DEFAULT_NOW + timedelta(seconds=30)) == 0


def test_reset_clears_attempts_and_lock(policy: LockoutPolicy) -> None:
    assert policy.reset() == LockoutState(failed_attempts=0, locked_until=None)


def test_custom_policy_parameters_are_honored() -> None:
    policy = LockoutPolicy(free_attempts=2, base_delay_seconds=5, max_delay_seconds=12)

    states = [_fail(policy, failures) for failures in (1, 2, 3, 4)]

    assert [policy.remaining_seconds(state, DEFAULT_NOW) for state in states] == [0, 5, 10, 12]
