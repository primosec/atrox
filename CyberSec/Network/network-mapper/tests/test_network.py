from __future__ import annotations

import errno
import signal
import socket
import threading
import time
from collections.abc import Callable, Iterator

import pytest

from network_mapper.application.contracts import SweepSettings
from network_mapper.domain.result import ProbeOutcome, ProbeState
from network_mapper.infrastructure.reverse_resolver import SystemReverseResolver, system_lookup
from network_mapper.infrastructure.tcp_prober import TcpConnectProber
from network_mapper.infrastructure.threaded_sweeper import ThreadedSweeper
from tests.fakes import REFUSED

Serve = Callable[..., int]


def _settings(rate: int = 500, workers: int = 4, budget: float = 10.0) -> SweepSettings:
    return SweepSettings(rate, workers, 0.5, budget)


def _probes(count: int) -> Iterator[tuple[str, int]]:
    return ((f"10.0.{index // 250}.{index % 250 + 1}", 80) for index in range(count))


class RecordingProber:
    def __init__(self, delay: float = 0.0) -> None:
        self._delay = delay
        self._lock = threading.Lock()
        self.addresses: list[str] = []
        self.active = 0
        self.peak = 0

    def probe(self, address: str, port: int, *, timeout: float) -> ProbeOutcome:
        with self._lock:
            self.addresses.append(address)
            self.active += 1
            self.peak = max(self.peak, self.active)
        time.sleep(self._delay)
        with self._lock:
            self.active -= 1
        return REFUSED


class FailingProber:
    def probe(self, address: str, port: int, *, timeout: float) -> ProbeOutcome:
        raise ValueError("defeito")


def test_open_port_proves_activity(serve: Serve) -> None:
    outcome = TcpConnectProber().probe("127.0.0.1", serve(), timeout=1)

    assert outcome == ProbeOutcome(ProbeState.OPEN)
    assert outcome.state.proves_activity


def test_refused_port_proves_activity_on_any_loopback_address() -> None:
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
        outcome = TcpConnectProber().probe("127.0.0.3", port, timeout=1)

    assert outcome.state is ProbeState.REFUSED
    assert outcome.state.proves_activity


@pytest.mark.parametrize(
    ("error", "state"),
    [
        (TimeoutError(), ProbeState.SILENT),
        (OSError(errno.EHOSTUNREACH, "x"), ProbeState.UNREACHABLE),
        (OSError(errno.ENETUNREACH, "x"), ProbeState.UNREACHABLE),
        (OSError(errno.ECONNRESET, "x"), ProbeState.REFUSED),
        (OSError(errno.EPERM, "x"), ProbeState.ERROR),
        (OSError(errno.EMFILE, "x"), ProbeState.ERROR),
    ],
)
def test_socket_errors_are_classified(error: OSError, state: ProbeState, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object) -> None:
        raise error

    monkeypatch.setattr(socket.socket, "connect", fail)

    outcome = TcpConnectProber().probe("10.0.0.1", 80, timeout=1)

    assert outcome.state is state
    assert bool(outcome.detail) is (state is ProbeState.ERROR)
    assert state.proves_activity is (state in {ProbeState.OPEN, ProbeState.REFUSED})


def test_self_connection_is_refused_not_open(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", lambda *_args: None)
    monkeypatch.setattr(socket.socket, "getsockname", lambda _self: ("127.0.0.1", 40_000))
    monkeypatch.setattr(socket.socket, "getpeername", lambda _self: ("127.0.0.1", 40_000))

    assert TcpConnectProber().probe("127.0.0.1", 40_000, timeout=1).state is ProbeState.REFUSED


def test_sweep_tests_each_probe_once() -> None:
    prober = RecordingProber()

    report = ThreadedSweeper(prober).sweep(_probes(50), _settings(workers=8))

    assert len(set(prober.addresses)) == 50
    assert len(report.records) == 50
    assert not report.interrupted
    assert not report.out_of_time


def test_sweep_respects_rate_and_workers() -> None:
    prober = RecordingProber(delay=0.05)
    started = time.monotonic()

    ThreadedSweeper(prober).sweep(_probes(21), _settings(rate=100, workers=3))

    assert time.monotonic() - started >= 0.2
    assert prober.peak <= 3


def test_sweep_stops_at_the_budget() -> None:
    report = ThreadedSweeper(RecordingProber()).sweep(_probes(1_000), _settings(rate=100, budget=0.2))

    assert report.out_of_time
    assert 0 < len(report.records) < 100


def test_idle_workers_do_not_wait_for_their_turn() -> None:
    started = time.monotonic()

    ThreadedSweeper(RecordingProber()).sweep(_probes(1), _settings(rate=1, workers=5))

    assert time.monotonic() - started < 1


def test_interruption_keeps_partial_results() -> None:
    timer = threading.Timer(0.3, signal.raise_signal, [signal.SIGINT])
    timer.start()

    report = ThreadedSweeper(RecordingProber()).sweep(_probes(1_000), _settings(rate=50))

    assert report.interrupted
    assert 0 < len(report.records) < 1_000


def test_unexpected_failure_is_not_hidden() -> None:
    with pytest.raises(ValueError, match="defeito"):
        ThreadedSweeper(FailingProber()).sweep(_probes(10), _settings())


def test_reverse_names_are_collected_in_parallel() -> None:
    def lookup(address: str) -> str:
        return "" if address.endswith(".9") else f"host-{address.rsplit('.', 1)[1]}.lab"

    report = SystemReverseResolver(lookup).resolve(["10.0.0.1", "10.0.0.2", "10.0.0.9"], timeout=2)

    assert dict(report.names) == {"10.0.0.1": "host-1.lab", "10.0.0.2": "host-2.lab"}
    assert report.unanswered == 0
    assert not report.interrupted


def test_reverse_lookup_stops_at_the_deadline() -> None:
    release = threading.Event()

    def slow(address: str) -> str:
        release.wait(5)
        return "tarde.lab"

    started = time.monotonic()
    report = SystemReverseResolver(slow).resolve([f"10.0.0.{index}" for index in range(1, 11)], timeout=0.3)
    release.set()

    assert time.monotonic() - started < 2
    assert report.unanswered == 10
    assert dict(report.names) == {}


def test_reverse_lookup_without_addresses_does_nothing() -> None:
    assert SystemReverseResolver(lambda _address: "x").resolve([], timeout=1).unanswered == 0


def test_reverse_lookup_can_be_interrupted() -> None:
    release = threading.Event()
    timer = threading.Timer(0.3, signal.raise_signal, [signal.SIGINT])
    timer.start()

    report = SystemReverseResolver(lambda _address: "x" if release.wait(5) else "").resolve(["10.0.0.1"], timeout=5)
    release.set()

    assert report.interrupted


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("roteador.lab.", "roteador.lab"),
        ("10.0.0.1", ""),
        ("nome\x1b[2Jfalso", "nome\\x1b[2Jfalso"),
        ("a" * 300, "a" * 250 + "..."),
    ],
)
def test_system_lookup_sanitizes_names(answer: str, expected: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket, "gethostbyaddr", lambda _address: (answer, [], ["10.0.0.1"]))

    assert system_lookup("10.0.0.1") == expected


def test_system_lookup_failure_is_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(_address: str) -> None:
        raise socket.herror(1, "Unknown host")

    monkeypatch.setattr(socket, "gethostbyaddr", fail)

    assert system_lookup("10.0.0.1") == ""
