# Accelerator Path — Sprint 4

Identify operations in the BabelForge workload that are natural
candidates for hardware acceleration, and provide a **tiny vector
engine** that batch-executes them while remaining golden-test equivalent
to the reference oracle.

**Evidence base:** deterministic VM profiling of the Ultimate Angelic
Cipher and ROT13 workloads (`spec/profiling.md`, `profiles/*.json`).
Frequency alone does not decide priority — cost, parallelization, and
HW complexity are weighed together.

---

## 1. Opcode profile (Angelic Cipher)

| Opcode | Role in cipher | Dynamic intensity | Accelerator candidate? |
|--------|----------------|-------------------|------------------------|
| `LOOKUP` / `HAS_KEY` | Per-character table lookup | **High** | **Yes — batch lookup** |
| `MAP_SEQ` | Map over characters | **High** | **Yes — data-parallel map** |
| `SCAN_LONGEST_MATCH` | Whole-string transliteration | Moderate (high cost) | **Yes — specialized scanner** |
| `BUILD_MAP` / `LOAD_CONST` | Table construction (once) | High count, low cost | No (compile-time / init) |
| `ADD` | Gematria sums | **Low** (precomputed in IR) | Scalar only for now |
| `SHA256` | Checksum | Low frequency, high cost | Yes (crypto unit; later) |
| `FOLD` | Reductions | **Not observed** | Defer |
| Control (`JUMP_*`) | Branch on known/unknown char | Moderate | Predication / mask |

Full measurement methodology and per-op assessment: `spec/profiling.md`.

---

## 2. Selected primitives

### `batch_lookup(keys, table, default) → values`
### `batch_has_key(keys, table) → mask`
### `batch_map(seq, fn) → results`
### `batch_add(a, b) → list[int]`
### `batch_select(mask, if_true, if_false) → list`
### `scan_longest_match(text, table) → string`

---

## 3. Tiny vector engine

`babel/vector.py` — pure Python reference.  Optional NumPy/hardware
backends can share the same API later.

---

## 4. Accelerated cipher path

`babel/programs/angelic_cipher_vector.py` implements the four cipher
ops with batch primitives.  Golden tests assert equivalence to the
reference oracle.

---

## 5. Evolution toward ISA

| Vector primitive | Future ISA sketch |
|------------------|-------------------|
| `batch_lookup` | `VLK` |
| `batch_has_key` | `VHK` |
| `batch_map` | predicated vector issue |
| `scan_longest_match` | `VSCAN` |
| `batch_add` | `VADD` |
