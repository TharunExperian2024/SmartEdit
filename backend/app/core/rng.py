"""Seeded pseudo-random generator (mulberry32).

A tiny, deterministic 32-bit PRNG. It is intentionally a bit-for-bit port of the
JavaScript ``mulberry32`` used in the frontend (``frontend/src/lib/rng.ts``) so
that, if we ever reproduce an arrangement client-side, both sides agree. The
server-side arranger is authoritative, but keeping parity is cheap insurance.

We avoid Python's ``random`` module entirely so arrangements are reproducible
regardless of interpreter hash seeding.
"""

from __future__ import annotations

from typing import List, Sequence, TypeVar

_MASK = 0xFFFFFFFF
T = TypeVar("T")


def _imul(a: int, b: int) -> int:
    """Emulate JS ``Math.imul``: low 32 bits of the integer product."""
    return ((a & _MASK) * (b & _MASK)) & _MASK


class Rng:
    """Deterministic PRNG seeded by a 32-bit integer."""

    def __init__(self, seed: int) -> None:
        self._a = seed & _MASK

    def next_float(self) -> float:
        """Return a float in [0, 1) — matches mulberry32 output exactly."""
        self._a = (self._a + 0x6D2B79F5) & _MASK
        a = self._a
        t = _imul(a ^ (a >> 15), 1 | a)
        t = ((t + _imul(t ^ (t >> 7), 61 | t)) & _MASK) ^ t
        t &= _MASK
        return ((t ^ (t >> 14)) & _MASK) / 4294967296.0

    def next_int(self, upper: int) -> int:
        """Return an int in [0, upper)."""
        if upper <= 0:
            return 0
        return int(self.next_float() * upper)

    def chance(self, probability: float) -> bool:
        return self.next_float() < probability

    def shuffle(self, items: Sequence[T]) -> List[T]:
        """Seeded Fisher–Yates. Returns a new list; input is not mutated."""
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.next_int(i + 1)
            out[i], out[j] = out[j], out[i]
        return out

    def pick(self, items: Sequence[T]) -> T:
        return items[self.next_int(len(items))]
