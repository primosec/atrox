from __future__ import annotations

import codecs
import os
import threading
from typing import IO

from atrox.domain.ports import OutputSink
from atrox.domain.value_objects import OutputStream

READ_CHUNK_BYTES = 64 * 1_024


class SerializedSink:
    def __init__(self, sink: OutputSink) -> None:
        self._sink = sink
        self._lock = threading.Lock()

    def __call__(self, stream: OutputStream, chunk: str) -> None:
        if not chunk:
            return
        with self._lock:
            self._sink(stream, chunk)


class OutputBudget:
    def __init__(self, max_bytes: int, sink: SerializedSink) -> None:
        self._remaining = max(max_bytes, 0)
        self._max_bytes = max_bytes
        self._sink = sink
        self._lock = threading.Lock()
        self._truncated = False

    @property
    def truncated(self) -> bool:
        with self._lock:
            return self._truncated

    def claim(self, size: int) -> int:
        with self._lock:
            granted = min(size, self._remaining)
            self._remaining -= granted
            newly_truncated = granted < size and not self._truncated
            if granted < size:
                self._truncated = True
        if newly_truncated:
            self._sink(OutputStream.STDERR, truncation_notice(self._max_bytes))
        return granted


class StreamPump:
    def __init__(self, source: IO[bytes], stream: OutputStream, budget: OutputBudget, sink: SerializedSink) -> None:
        self._source = source
        self._stream = stream
        self._budget = budget
        self._sink = sink
        self._decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self._thread = threading.Thread(target=self._pump, name=f"atrox-{stream.value}-pump", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def join(self, timeout: float | None = None) -> bool:
        self._thread.join(timeout)
        return not self._thread.is_alive()

    def _pump(self) -> None:
        descriptor = self._source.fileno()
        forwarding = True
        try:
            while data := os.read(descriptor, READ_CHUNK_BYTES):
                if forwarding:
                    forwarding = self._forward(data)
            if forwarding:
                self._sink(self._stream, self._decoder.decode(b"", final=True))
        except OSError:
            return
        finally:
            self._source.close()

    def _forward(self, data: bytes) -> bool:
        granted = self._budget.claim(len(data))
        self._sink(self._stream, self._decoder.decode(data[:granted]))
        return granted == len(data)


def truncation_notice(max_bytes: int) -> str:
    return f"\n[ATROX] Limite de saída de {max_bytes} bytes atingido; o restante da saída foi descartado.\n"
