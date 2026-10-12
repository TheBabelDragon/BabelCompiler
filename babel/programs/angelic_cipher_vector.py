# -*- coding: utf-8 -*-
"""
Angelic Cipher via the tiny vector engine (Sprint 4).

Same contract as the reference / IR / VM paths, but hot loops are
expressed with batch primitives so they map onto a future accelerator.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from babel.vector import VectorEngine, get_vector_engine
from reference.angelic_cipher import (
    DEFAULT_GEMATRIA,
    DEFAULT_ANGELIC_PAIRS,
    HEBREW_TRANSLITERATIONS,
    ENGLISH_TO_HEBREW,
)

_LETTER_TO_SUM: Dict[str, str] = {
    ch: str(DEFAULT_GEMATRIA[a] + DEFAULT_GEMATRIA[b])
    for ch, (a, b) in DEFAULT_ANGELIC_PAIRS.items()
}
_LETTER_TO_PAIR: Dict[str, Tuple[str, str]] = dict(DEFAULT_ANGELIC_PAIRS)
_SUM_TO_LETTER: Dict[str, str] = {v: k for k, v in _LETTER_TO_SUM.items()}


class VectorAngelicCipher:
    """Accelerator-shaped realisation of the Ultimate Angelic Cipher."""

    def __init__(self, engine: Optional[VectorEngine] = None):
        self.v = engine if engine is not None else get_vector_engine()

    def transliterate(self, text: str) -> str:
        return self.v.scan_longest_match(text.upper(), ENGLISH_TO_HEBREW)

    def encode(
        self, text: str
    ) -> List[Tuple[str, Tuple[str, str], Tuple[List[str], List[str]]]]:
        chars = list(text)
        if not chars:
            return []

        mask = self.v.batch_has_key(chars, _LETTER_TO_SUM)
        sums = self.v.batch_lookup(chars, _LETTER_TO_SUM, "")
        pairs = self.v.batch_lookup(
            chars, _LETTER_TO_PAIR, ("", "")
        )

        results: List[
            Tuple[str, Tuple[str, str], Tuple[List[str], List[str]]]
        ] = []
        for i, c in enumerate(chars):
            if mask[i]:
                a, b = pairs[i]
                t0 = HEBREW_TRANSLITERATIONS.get(a, [a])
                t1 = HEBREW_TRANSLITERATIONS.get(b, [b])
                results.append((sums[i], (a, b), (t0, t1)))
            else:
                results.append(("", ("", ""), ([c], [c])))
        return results

    def decode(
        self,
        encoded: List[
            Tuple[str, Tuple[str, str], Tuple[List[str], List[str]]]
        ],
    ) -> str:
        if not encoded:
            return ""

        vals = [t[0] for t in encoded]
        mask = [bool(v) for v in vals]
        decoded_known = self.v.batch_lookup(vals, _SUM_TO_LETTER, "")
        decoded_unknown = [t[2][0][0] for t in encoded]

        chars = self.v.batch_select(mask, decoded_known, decoded_unknown)
        return "".join(chars)

    def checksum(self, text: str) -> str:
        import hashlib

        return hashlib.sha256(text.encode("utf-8")).hexdigest()


def get_vector_cipher() -> VectorAngelicCipher:
    return VectorAngelicCipher()
