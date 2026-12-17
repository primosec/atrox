from __future__ import annotations


def wipe(buffer: bytearray | None) -> None:
    if buffer is None:
        return
    for index in range(len(buffer)):
        buffer[index] = 0


def private_copy(buffer: bytearray | None) -> bytearray | None:
    return None if buffer is None else bytearray(buffer)
