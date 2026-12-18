from __future__ import annotations

import errno
import signal
import socket
import threading
import time
from collections.abc import Callable, Iterator

import pytest

from port_inventory.application.contracts import SweepSettings
from port_inventory.domain.errors import ResolutionError
from port_inventory.domain.result import PortState, ProbeOutcome
from port_inventory.infrastructure.resolver import SystemResolver
from port_inventory.infrastructure.tcp_prober import TcpConnectProber
from port_inventory.infrastructure.threaded_sweeper import ThreadedSweeper
from tests.fakes import CLOSED

Serve = Callable[[bytes], int]


def _settings(rate: int = 500, workers: int = 4, budget: float = 10.0) -> SweepSettings:
    return SweepSettings(rate, workers, 0.5, budget, banner=False)


def _probes(count: int) -> Iterator[tuple[str, int]]:
    return (("10.0.0.1", port) for port in range(1, count + 1))


class RecordingProber:
    def __init__(self, delay: float = 0.0) -> None:
        self._delay = delay
        self._lock = threading.Lock()
        self.ports: list[int] = []
        self.active = 0
        self.peak = 0

    def probe(self, address: str, port: int, *, timeout: float, banner: bool) -> ProbeOutcome:
        with self._lock:
            self.ports.append(port)
            self.active += 1
            self.peak = max(self.peak, self.active)
        time.sleep(self._delay)
        with self._lock:
            self.active -= 1
        return CLOSED


class FailingProber:
    def probe(self, address: str, port: int, *, timeout: float, banner: bool) -> ProbeOutcome:
        raise ValueError("defeito")


def test_open_port_is_detected_without_reading(serve: Serve) -> None:
    outcome = TcpConnectProber().probe("127.0.0.1", serve(b"SSH-2.0-teste\r\n"), timeout=1, banner=False)

    assert outcome == ProbeOutcome(PortState.OPEN)


def test_banner_is_first_line_and_sanitized(serve: Serve) -> None:
    port = serve(b"220 ftp\x1b[2J pronto\xff\r\nsegunda linha\r\n")

    outcome = TcpConnectProber().probe("127.0.0.1", port, timeout=1, banner=True)

    assert outcome.banner.startswith("220 ftp\\x1b[2J pronto")
    assert "\x1b" not in outcome.banner
    assert "segunda" not in outcome.banner


def test_silent_service_is_open_without_banner(serve: Serve) -> None:
    outcome = TcpConnectProber().probe("127.0.0.1", serve(b""), timeout=0.1, banner=True)

    assert outcome == ProbeOutcome(PortState.OPEN)


def test_closed_port_is_detected(serve: Serve) -> None:
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
        outcome = TcpConnectProber().probe("127.0.0.1", port, timeout=1, banner=False)

    assert outcome.state is PortState.CLOSED


@pytest.mark.parametrize(
    ("error", "state"),
    [
        (TimeoutError(), PortState.FILTERED),
        (OSError(errno.EHOSTUNREACH, "x"), PortState.UNREACHABLE),
        (OSError(errno.ENETUNREACH, "x"), PortState.UNREACHABLE),
        (OSError(errno.ECONNRESET, "x"), PortState.CLOSED),
        (OSError(errno.EPERM, "x"), PortState.ERROR),
        (OSError(errno.EMFILE, "x"), PortState.ERROR),
    ],
)
def test_socket_errors_are_classified(error: OSError, state: PortState, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object) -> None:
        raise error

    monkeypatch.setattr(socket.socket, "connect", fail)

    outcome = TcpConnectProber().probe("10.0.0.1", 1, timeout=1, banner=False)

    assert outcome.state is state
    assert bool(outcome.detail) is (state is PortState.ERROR)


def test_self_connection_is_not_an_open_port(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", lambda *_args: None)
    monkeypatch.setattr(socket.socket, "getsockname", lambda _self: ("127.0.0.1", 40_000))
    monkeypatch.setattr(socket.socket, "getpeername", lambda _self: ("127.0.0.1", 40_000))

    assert TcpConnectProber().probe("127.0.0.1", 40_000, timeout=1, banner=False).state is PortState.CLOSED


def test_sweep_tests_each_port_once() -> None:
    prober = RecordingProber()

    report = ThreadedSweeper(prober).sweep(_probes(50), _settings(workers=8))

    assert sorted(prober.ports) == list(range(1, 51))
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


def test_resolver_deduplicates_and_translates_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    entries = [(socket.AF_INET, 1, 6, "", ("10.0.0.1", 0)), (socket.AF_INET, 1, 6, "", ("10.0.0.1", 0))]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_args, **_kwargs: entries)
    assert SystemResolver().resolve("x.lab") == ("10.0.0.1",)

    def fail(*_args: object, **_kwargs: object) -> None:
        raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")

    monkeypatch.setattr(socket, "getaddrinfo", fail)
    with pytest.raises(ResolutionError, match="Name or service not known"):
        SystemResolver().resolve("x.lab")
