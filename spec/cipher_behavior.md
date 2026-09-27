# Cipher Behavioral Specification

This document defines **what** the Ultimate Angelic Cipher does.
It is the language-independent contract.  The Python reference
implementation (`reference/angelic_cipher.py`) is one realization of
this contract; later Babel IR, VM, and hardware implementations must
produce identical results on the golden test vectors.

---

## 1. Overview

```
Input text (English, Hebrew, mixed, or arbitrary Unicode)
        │
        ▼
  English → Hebrew transliteration
        │
        ▼
  Per-character angelic-pair lookup
        │
        ▼
  Gematria(pair[0]) + Gematria(pair[1])  → decimal string
        │
        ▼
  Encoded sequence of (sum, pair, transliteration)
        │
        ▼
  Optional: decode back to original Hebrew form
  Optional: SHA-256 checksum of the Hebrew form
```

---

## 2. Tables (canonical)

### 2.1 Gematria values

| Letter | Value |
|--------|------:|
| א | 1 |
| ב | 2 |
| ג | 3 |
| ד | 4 |
| ה | 5 |
| ו | 6 |
| ז | 7 |
| ח | 8 |
| ט | 9 |
| י | 10 |
| כ | 20 |
| ל | 30 |
| מ | 40 |
| נ | 50 |
| ס | 60 |
| ע | 70 |
| פ | 80 |
| צ | 90 |
| ק | 100 |
| ר | 200 |
| ש | 300 |
| ת | 400 |

### 2.2 Angelic pairs

Each Hebrew letter maps to an ordered pair of Hebrew letters.
The **encoded value** of a letter is the decimal string of
`Gematria(pair[0]) + Gematria(pair[1])`.

| Letter | Pair | Sum |
|--------|------|----:|
| א | (א, ב) | 3 |
| ב | (ג, ד) | 7 |
| ג | (ה, ו) | 11 |
| ד | (ז, ח) | 15 |
| ה | (ט, י) | 19 |
| ו | (כ, ל) | 50 |
| ז | (מ, נ) | 90 |
| ח | (ס, ע) | 130 |
| ט | (פ, צ) | 170 |
| י | (ק, ר) | 300 |
| כ | (ש, ת) | 700 |
| ל | (א, ג) | 4 |
| מ | (ב, ד) | 6 |
| נ | (ה, ז) | 12 |
| ס | (ו, ח) | 14 |
| ע | (ט, כ) | 29 |
| פ | (י, ל) | 40 |
| צ | (מ, ס) | 100 |
| ק | (נ, ע) | 120 |
| ר | (פ, ק) | 180 |
| ש | (צ, ר) | 290 |
| ת | (ש, א) | 301 |

**Invariant:** all 22 sums are unique.  Therefore the mapping from sum
back to letter is bijective and decode is unambiguous.

### 2.3 English → Hebrew transliteration map

| English | Hebrew |
|---------|--------|
| A | א |
| B | ב |
| C | ג |
| D | ד |
| E | ע |
| F | פ |
| G | ג |
| H | ה |
| I | י |
| J | י |
| K | כ |
| L | ל |
| M | מ |
| N | נ |
| O | ו |
| P | פ |
| Q | ק |
| R | ר |
| S | ס |
| T | ט |
| U | ו |
| V | ו |
| W | ו |
| X | קס  *(two characters)* |
| Y | י |
| Z | ז |
| CH | ח |
| SH | ש |
| TH | ת |
| TS | צ |

---

## 3. Operations

### 3.1 `TRANSLITERATE` (English/mixed → Hebrew form)

1. Convert the entire input string to upper case.
2. Scan left-to-right with longest-match preference:
   - If the next two characters form a digraph present in the map
     (`CH`, `SH`, `TH`, `TS`), emit the corresponding Hebrew letter(s)
     and advance by 2.
   - Else if the next single character is in the map, emit its Hebrew
     equivalent and advance by 1.
   - Else emit the character unchanged and advance by 1.
3. Note that `X` expands to the two-character sequence `קס`.
4. Hebrew letters, digits, punctuation, whitespace and any other
   Unicode code points that are not in the map are left unchanged.

### 3.2 `ENCODE`

For each character `c` of the (already transliterated) string:

- If `c` is one of the 22 Hebrew letters that possess an angelic pair:
  - Let `(a, b) = pair(c)`
  - Let `sum = str(Gematria(a) + Gematria(b))`
  - Let `translit = (names(a), names(b))` where `names` is the
    conventional English transliteration list for that letter.
  - Emit the triple `(sum, (a, b), translit)`
- Otherwise:
  - Emit `("", ("", ""), ([c], [c]))`

The result is a sequence of such triples.

### 3.3 `DECODE`

Given a sequence of triples produced by `ENCODE`:

- For each triple `(val, pair, translit)`:
  - If `val` is non-empty, emit the unique letter that maps to that sum.
  - Otherwise emit `translit[0][0]` (the original unknown character).

`DECODE(ENCODE(s))` must equal `s` for any string `s`.

### 3.4 `CHECKSUM`

`SHA-256` of the UTF-8 encoding of the **Hebrew form** (i.e. the string
after `TRANSLITERATE`), returned as a 64-character lowercase hex digest.

The original application always checksums the post-transliteration
string, never the raw English input.

---

## 4. Required properties (golden invariants)

1. **Round-trip:** `DECODE(ENCODE(TRANSLITERATE(x))) == TRANSLITERATE(x)`
2. **Empty input:** all operations on the empty string yield empty /
   empty-list / the known empty SHA-256 digest.
3. **Unknown characters** (digits, punctuation, emoji, …) survive both
   encode and decode unchanged.
4. **Sums are unique** → decode is deterministic.
5. **Case folding** is performed only for the English letters that
   participate in the transliteration map; the rest of Unicode is
   left intact.

---

## 5. Out of scope for this specification

- UI layout, colours, scrolling, clipboard.
- Any particular programming-language AST or object model.
- Performance, parallelism or hardware mapping (those belong to later
  stages of BabelForge).

This document is the contract.  The reference implementation is the
oracle that demonstrates the contract is realizable.
