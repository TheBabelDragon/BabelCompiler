# -*- coding: utf-8 -*-
"""
Ultimate Angelic Cipher — Reference Implementation (computational core only)

This is the oracle / golden reference. Do not redesign the algorithm here.
All later implementations (Babel IR, VM, accelerator, RTL) must match this
behavior bit-for-bit on the test vectors.
"""

from typing import Dict, Tuple, Iterable, Generator, List
import hashlib

# ------------------- Data ------------------- #
DEFAULT_GEMATRIA: Dict[str, int] = {
    'א': 1, 'ב': 2, 'ג': 3, 'ד': 4, 'ה': 5, 'ו': 6, 'ז': 7, 'ח': 8, 'ט': 9, 'י': 10,
    'כ': 20, 'ל': 30, 'מ': 40, 'נ': 50, 'ס': 60, 'ע': 70, 'פ': 80, 'צ': 90, 'ק': 100,
    'ר': 200, 'ש': 300, 'ת': 400,
}

DEFAULT_ANGELIC_PAIRS: Dict[str, Tuple[str, str]] = {
    'א': ('א', 'ב'), 'ב': ('ג', 'ד'), 'ג': ('ה', 'ו'), 'ד': ('ז', 'ח'),
    'ה': ('ט', 'י'), 'ו': ('כ', 'ל'), 'ז': ('מ', 'נ'), 'ח': ('ס', 'ע'),
    'ט': ('פ', 'צ'), 'י': ('ק', 'ר'), 'כ': ('ש', 'ת'), 'ל': ('א', 'ג'),
    'מ': ('ב', 'ד'), 'נ': ('ה', 'ז'), 'ס': ('ו', 'ח'), 'ע': ('ט', 'כ'),
    'פ': ('י', 'ל'), 'צ': ('מ', 'ס'), 'ק': ('נ', 'ע'), 'ר': ('פ', 'ק'),
    'ש': ('צ', 'ר'), 'ת': ('ש', 'א'),
}

HEBREW_TRANSLITERATIONS: Dict[str, List[str]] = {
    'א': ['Aleph'], 'ב': ['Bet', 'Vet'], 'ג': ['Gimel'], 'ד': ['Dalet'], 'ה': ['He'],
    'ו': ['Vav', 'W'], 'ז': ['Zayin'], 'ח': ['Het', 'Ch'], 'ט': ['Tet'], 'י': ['Yod', 'I'],
    'כ': ['Kaf', 'Kh'], 'ל': ['Lamed'], 'מ': ['Mem'], 'נ': ['Nun'], 'ס': ['Samekh'],
    'ע': ['Ayin'], 'פ': ['Pe', 'F'], 'צ': ['Tsadi', 'Tz'], 'ק': ['Qof', 'K'],
    'ר': ['Resh', 'R'], 'ש': ['Shin', 'Sin'], 'ת': ['Tav', 'Th'],
}

ENGLISH_TO_HEBREW: Dict[str, str] = {
    'A': 'א', 'B': 'ב', 'C': 'ג', 'D': 'ד', 'E': 'ע', 'F': 'פ', 'G': 'ג', 'H': 'ה', 'I': 'י',
    'J': 'י', 'K': 'כ', 'L': 'ל', 'M': 'מ', 'N': 'נ', 'O': 'ו', 'P': 'פ', 'Q': 'ק', 'R': 'ר',
    'S': 'ס', 'T': 'ט', 'U': 'ו', 'V': 'ו', 'W': 'ו', 'X': 'קס', 'Y': 'י', 'Z': 'ז',
    'CH': 'ח', 'SH': 'ש', 'TH': 'ת', 'TS': 'צ',
}


# ------------------- Cipher ------------------- #
class BiblicalAngelicCipher:
    """Pure computational implementation of the Ultimate Angelic Cipher."""

    def __init__(
        self,
        gematria: Dict[str, int] = None,
        angelic_pairs: Dict[str, Tuple[str, str]] = None,
    ):
        self.gematria = gematria if gematria is not None else DEFAULT_GEMATRIA
        self.angelic_pairs = angelic_pairs if angelic_pairs is not None else DEFAULT_ANGELIC_PAIRS

        self.letter_to_sum: Dict[str, str] = {
            ch: str(self.gematria[a] + self.gematria[b])
            for ch, (a, b) in self.angelic_pairs.items()
        }
        self.letter_to_pair: Dict[str, Tuple[str, str]] = {
            ch: (a, b) for ch, (a, b) in self.angelic_pairs.items()
        }
        self.sum_to_letter: Dict[str, str] = {
            v: k for k, v in self.letter_to_sum.items()
        }

    def encode_gen(
        self, text: str
    ) -> Generator[Tuple[str, Tuple[str, str], Tuple[List[str], List[str]]], None, None]:
        """
        Yield for each character:
            (sum_str, (pair0, pair1), (translit0_list, translit1_list))

        For known Hebrew letters that have an angelic pair, sum_str is the
        decimal string of Gematria(pair0) + Gematria(pair1).
        For unknown characters, sum_str is "" and the original character is
        preserved in the transliteration slots.
        """
        for c in text:
            if c in self.letter_to_pair:
                pair = self.letter_to_pair[c]
                value = self.letter_to_sum[c]
                translit_pair = (
                    HEBREW_TRANSLITERATIONS.get(pair[0], [pair[0]]),
                    HEBREW_TRANSLITERATIONS.get(pair[1], [pair[1]]),
                )
                yield (value, pair, translit_pair)
            else:
                yield ("", ("", ""), ([c], [c]))

    def encode(self, text: str) -> List[Tuple[str, Tuple[str, str], Tuple[List[str], List[str]]]]:
        """Convenience: materialize encode_gen into a list."""
        return list(self.encode_gen(text))

    def decode(
        self,
        encoded: Iterable[Tuple[str, Tuple[str, str], Tuple[List[str], List[str]]]],
    ) -> str:
        """
        Inverse of encode_gen / encode.
        Known values are mapped back via sum_to_letter;
        unknown characters are taken from translit[0][0].
        """
        result = []
        for val, pair, translit in encoded:
            if val:
                result.append(self.sum_to_letter[val])
            else:
                result.append(translit[0][0])
        return "".join(result)

    def checksum(self, text: str) -> str:
        """SHA-256 hex digest of the UTF-8 encoding of `text`."""
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def transliterate_english_to_hebrew(self, text: str) -> str:
        """
        Convert English (or mixed) text to a Hebrew-letter representation.

        Rules:
        - Upper-case the input.
        - Prefer longest match (2-character digraphs CH/SH/TH/TS before
          single letters).
        - Characters not present in ENGLISH_TO_HEBREW are left unchanged.
        - Note that 'X' expands to the two-character sequence 'קס'.
        """
        text = text.upper()
        heb = ""
        i = 0
        while i < len(text):
            if i + 1 < len(text) and text[i : i + 2] in ENGLISH_TO_HEBREW:
                heb += ENGLISH_TO_HEBREW[text[i : i + 2]]
                i += 2
            elif text[i] in ENGLISH_TO_HEBREW:
                heb += ENGLISH_TO_HEBREW[text[i]]
                i += 1
            else:
                heb += text[i]
                i += 1
        return heb


def get_default_cipher() -> BiblicalAngelicCipher:
    """Return a cipher instance using the canonical tables."""
    return BiblicalAngelicCipher()
