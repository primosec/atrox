from __future__ import annotations

import threading

from atrox.application.common import CancellationSource, PausableCancellationSource


def test_cancellation_source_starts_not_cancelled() -> None:
    assert not CancellationSource().cancelled


def test_cancellation_source_cancel_is_sticky() -> None:
    source = CancellationSource()

    source.cancel()
    source.cancel()

    assert source.cancelled


def test_pausable_source_starts_running() -> None:
    source = PausableCancellationSource()

    assert not source.paused
    assert source.wait_if_paused(timeout=0)


def test_pausable_source_wait_times_out_while_paused() -> None:
    source = PausableCancellationSource()

    source.pause()

    assert source.paused
    assert not source.wait_if_paused(timeout=0.01)


def test_pausable_source_resume_releases_waiters() -> None:
    source = PausableCancellationSource()
    source.pause()
    released = threading.Event()
    waiter = threading.Thread(target=lambda: released.set() if source.wait_if_paused(timeout=5) else None)
    waiter.start()

    source.resume()
    waiter.join(timeout=5)

    assert released.is_set()
    assert not source.paused


def test_pausable_source_cancel_unblocks_paused_wait() -> None:
    source = PausableCancellationSource()
    source.pause()

    source.cancel()

    assert source.cancelled
    assert source.wait_if_paused(timeout=0)
