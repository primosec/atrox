from __future__ import annotations

import zlib

from metadata_extractor.domain.errors import UnsafeContentError

MAX_INFLATED_BYTES = 4 * 1_024 * 1_024


def inflate(data: bytes, limit: int = MAX_INFLATED_BYTES) -> bytes:
    decompressor = zlib.decompressobj()
    result = decompressor.decompress(data, limit)
    if decompressor.unconsumed_tail:
        raise UnsafeContentError(f"conteúdo comprimido passa de {limit // 1_024} KiB ao descomprimir")
    return result
