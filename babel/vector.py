# -*- coding: utf-8 -*-
"""
Tiny vector engine (Sprint 4 + Sprint 5 safety).

Batch primitives that mirror accelerator-worthy Babel opcodes.
All results must match the scalar reference / VM on golden vectors.
See ``spec/accelerator.md``.

Semantic contract for batch_lookup / batch_has_key:
  - Intended for exact ``dict`` instances with safe key types
    (str, bytes, int, bool, float, None, or tuples thereof).
  - Each key is probed **once** (``dict.get`` / ``in``), matching the
    scalar VM's single ``mapping.get(key, default)`` behaviour.
  - Not claimed equivalent for arbitrary mapping subclasses or custom
    ``__hash__`` / ``__eq__`` keys.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Sequence, TypeVar

T = TypeVar("T")
K = TypeVar("K")
V = TypeVar("V")


class VectorEngine:
    """
    Reference vector engine — pure Python, no NumPy.

    A later backend may swap in NumPy / hardware while keeping this API.
    """

    def batch_lookup(
        self, keys: Sequence[K], table: Dict[K, V], default: V
    ) -> List[V]:
        """For each key: single ``table.get(key, default)`` probe."""
        # One probe per key — matches scalar mapping.get(key, default).
        return [table.get(k, default) for k in keys]

    def batch_has_key(
        self, keys: Sequence[K], table: Dict[K, Any]
    ) -> List[bool]:
        """Boolean presence mask; one ``in`` probe per key."""
        return [k in table for k in keys]

    def batch_map(self, seq: Sequence[T], fn: Callable[[T], Any]) -> List[Any]:
        """Apply fn to every element (scalar loop; SIMD later)."""
        return [fn(x) for x in seq]

    def batch_add(
        self, a: Sequence[int], b: Sequence[int]
    ) -> List[int]:
        """Element-wise integer addition.  Lengths must match."""
        if len(a) != len(b):
            raise ValueError(
                f"batch_add length mismatch: {len(a)} vs {len(b)}"
            )
        return [x + y for x, y in zip(a, b)]

    def batch_select(
        self,
        mask: Sequence[bool],
        if_true: Sequence[T],
        if_false: Sequence[T],
    ) -> List[T]:
        """Predicated select: result[i] = if_true[i] if mask[i] else if_false[i]."""
        if not (len(mask) == len(if_true) == len(if_false)):
            raise ValueError("batch_select: length mismatch")
        return [
            t if m else f for m, t, f in zip(mask, if_true, if_false)
        ]

    def scan_longest_match(
        self, text: str, table: Dict[str, str]
    ) -> str:
        """
        Left-to-right longest-match scan (same algorithm as the VM opcode).

        Keys tried longest-first; equal-length keys ordered lexicographically
        (matches scalar ``sorted(..., key=lambda k: (-len(k), k))``).
        Unmatched characters pass through.

        Callers must ensure ``type(table) is dict`` and ``type(text) is str``;
        the VM falls back to scalar for unsupported types.
        """
        keys = sorted(table.keys(), key=lambda k: (-len(k), k))
        out: List[str] = []
        i = 0
        n = len(text)
        while i < n:
            matched = False
            for k in keys:
                kl = len(k)
                if i + kl <= n and text[i : i + kl] == k:
                    out.append(table[k])
                    i += kl
                    matched = True
                    break
            if not matched:
                out.append(text[i])
                i += 1
        return "".join(out)


def get_vector_engine() -> VectorEngine:
    return VectorEngine()
