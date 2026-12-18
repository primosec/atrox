from __future__ import annotations

from dataclasses import dataclass

MAX_ASN = 4_294_967_295
ASDOT_BASE = 65_536
ASDOT_PART_MAX = 65_535


@dataclass(frozen=True, slots=True)
class SpecialRange:
    first: int
    last: int
    purpose: str
    reference: str

    def contains(self, number: int) -> bool:
        return self.first <= number <= self.last


SPECIAL_RANGES = (
    SpecialRange(0, 0, "reservado, nunca usado em anúncios", "RFC 7607"),
    SpecialRange(23_456, 23_456, "AS_TRANS, marcador de transição para ASN de 32 bits", "RFC 6793"),
    SpecialRange(64_496, 64_511, "reservado para documentação e exemplos", "RFC 5398"),
    SpecialRange(64_512, 65_534, "uso privado", "RFC 6996"),
    SpecialRange(65_535, 65_535, "reservado", "RFC 7300"),
    SpecialRange(65_536, 65_551, "reservado para documentação e exemplos", "RFC 5398"),
    SpecialRange(65_552, 131_071, "reservado pela IANA", "registro de ASN da IANA"),
    SpecialRange(4_200_000_000, 4_294_967_294, "uso privado", "RFC 6996"),
    SpecialRange(4_294_967_295, 4_294_967_295, "reservado", "RFC 7300"),
)


def special_range(number: int) -> SpecialRange | None:
    return next((item for item in SPECIAL_RANGES if item.contains(number)), None)


def format_asn(number: int) -> str:
    return f"AS{number}"


def asdot(number: int) -> str:
    if number < ASDOT_BASE:
        return str(number)
    return f"{number // ASDOT_BASE}.{number % ASDOT_BASE}"
