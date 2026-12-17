# Accelerator Path — Sprint 4 + Sprint 5

Identify operations in the BabelForge workload that are natural
candidates for hardware acceleration, and provide a **tiny vector
engine** that batch-executes them while remaining golden-test equivalent
to the reference oracle.

**Evidence base:** deterministic VM profiling of the Ultimate Angelic
Cipher and ROT13 workloads (`spec/profiling.md`, `profiles/*.json`).
Frequency alone does not decide priority — cost, parallelization, and
HW complexity are weighed together.

Sprint 5 connects the vector engine to the **VM execution pipeline** as
an optional backend.  This is an execution-backend milestone, **not** an
ISA freeze.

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
Single **`table.get(key, default)`** probe per key (no double `in` + index).

### `batch_has_key(keys, table) → mask`
Single **`key in table`** probe per key.

### `batch_map(seq, fn) → results`
### `batch_add(a, b) → list[int]`
### `batch_select(mask, if_true, if_false) → list`
### `scan_longest_match(text, table) → string`
Key order: `sorted(keys, key=lambda k: (-len(k), k))` — matches scalar VM.

These primitives assume an exact `dict` and safe key types.  They are **not**
claimed equivalent for arbitrary mapping subclasses or custom `__hash__` /
`__eq__` keys.

---

## 3. Tiny vector engine

`babel/vector.py` — pure Python reference.  Optional NumPy/hardware
backends can share the same API later.  **No mandatory NumPy dependency.**

---

## 4. Accelerated cipher path (host-level)

`babel/programs/angelic_cipher_vector.py` implements the four cipher
ops with batch primitives.  Golden tests assert equivalence to the
reference oracle.

---

## 5. VM integration architecture (Sprint 5)

```
                    ┌─────────────────────┐
  CodeObject  ───►  │   VM (scalar path)  │  ◄── default
                    │                     │
                    │  vector=True|Engine │
                    └──────────┬──────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
     SCAN_LONGEST_MATCH   MAP_SEQ fusion    LOOKUP/HAS_KEY
     exact dict + str       pure lookup      remain scalar
     else scalar fallback   → single-probe   (batch used by
                            batch_lookup      fusion only)
```

### Backend selection

```python
from babel.vm import VM
from babel.vector import VectorEngine

vm_scalar = VM(codes)                    # default
vm_vector = VM(codes, vector=True)       # opt-in
vm_custom = VM(codes, vector=VectorEngine())

assert not vm_scalar.vector_enabled
assert vm_vector.vector_enabled
assert vm_vector.vector_backend_name == "VectorEngine"
```

- Scalar remains the **default**.
- Vector is **opt-in** and independent of profiling.
- Existing callers are backward compatible (no new required kwargs).
- Unsupported operations transparently use the scalar path.
- Backend selection is observable via `vm.vector_enabled` and
  `vm.vector_backend_name`.

### Supported vectorization patterns

| Pattern | Vector path |
|---------|-------------|
| `SCAN_LONGEST_MATCH` | Vector when `type(table) is dict` and `type(text) is str`; else scalar + fallback count |
| Pure `MAP_SEQ` + `LOOKUP` | Fused into single-probe `batch_lookup` when eligibility proven |
| Arbitrary `MAP_SEQ` | Scalar per-element callbacks |
| Standalone `LOOKUP` / `HAS_KEY` | Scalar (batch APIs reserved for fusion) |
| `FOLD`, control, arithmetic | Scalar |

### Fusion eligibility rules (conservative)

A `MAP_SEQ` callback may be fused only when **all** of the following hold:

1. The function is a `Closure` with exactly one parameter.
2. The bytecode is a straight-line pure lookup:
   `<load mapping>  <load key=param0>  <load default>  LOOKUP  RETURN`
3. The mapping satisfies **`type(mapping) is dict`** (not `isinstance`) —
   subclasses that override `get` / `__contains__` are rejected.
4. Mapping is resolved from a free variable or constant pool entry
   (no `BUILD_MAP` inside the body).
5. The default is a constant, a free variable, or the key itself (`param0`).
6. The MAP_SEQ input sequence has **`type(seq) in (list, tuple, str)`** —
   checked *before* materialization.  Generators, iterators, custom
   iterables, and list/tuple subclasses are rejected so user-defined
   iteration is never invoked ahead of the scalar path.
7. All keys in the sequence are **safe key types**:
   `str`, `bytes`, `bytearray`, `int`, `float`, `bool`, `None`, or tuples
   thereof.  Custom classes with observable `__hash__` / `__eq__` are rejected.
8. No other opcodes, no nested calls, no control flow.

**Rejected** (execute scalar; `_vector_fallback_count` increments):

- `dict` subclasses (any override of lookup behaviour).
- Custom key types with user-defined hashing or equality.
- Generators, iterators, custom iterables, list/tuple subclasses.
- Closures that rebuild maps each iteration (e.g. ROT13 `MapLit`-in-lambda).
- Side-effecting or exception-raising callbacks.
- Multi-parameter or higher-order bodies.
- Python host callables whose purity cannot be proven.
- Any pattern that fails the structural or domain checks above.

Identity-default fusion (`default is key`) uses a single `mapping.get(k, k)`
probe per key — never a double `has_key` + `lookup` pair.

### Semantic guarantees

- Input iteration order and output ordering preserved.
- Exception type and observable exception behaviour preserved.
- Callback invocation count and order preserved on the scalar path.
- Missing-key defaults identical to scalar `mapping.get(key, default)`.
- Exact scalar fallback when eligibility is not proven.
- Closure and lexical-scope semantics unchanged.
- Profiling remains opt-in and independent of the vector backend.
- **No claim** of equivalence for arbitrary Python mappings or custom keys.

### Scalar fallback coverage

Any of: disabled vector backend, non-Closure callback, multi-param
closure, non-LOOKUP body, map constructed inside the closure, control
flow, nested calls, non-exact-`dict` mapping, unsafe key types,
unsafe sequence types (generators / custom iterables / subclasses),
unsupported SCAN inputs → **scalar path** with observable fallback counter
(exactly one increment per rejected MAP_SEQ).

---

## 6. Benchmark methodology

`tools/benchmark_vector.py` measures wall-clock time for scalar vs
vector VM.  Timing is **outside** the canonical profiling JSON.

Separate sections:

1. **SCAN_LONGEST_MATCH** — short / medium / long / extra-long
2. **Pure LOOKUP fusion** — MAP_SEQ over free/const dict
3. **End-to-end Angelic Cipher** pipeline
4. **ROT13** — expected scalar fallback (MapLit-in-lambda)

Each section reports median / min / max ms and actual `fusion_hits` /
`fallbacks` counters for the vector VM.

**Honest reporting:** pure-Python batching may add overhead relative to
the tight scalar loop.  The interface establishes a valid backend boundary
for future optimised implementations.  **Do not claim a speedup unless
benchmarks demonstrate one.**

```bash
PYTHONPATH=. python3 tools/benchmark_vector.py
```

---

## 7. Known limitations

- Fusion only recognises a narrow pure-LOOKUP bytecode pattern over exact `dict`.
- ROT13 currently rebuilds its table inside the lambda → scalar fallback
  (compiler hoisting of loop-invariant `MapLit` is a future improvement).
- Angelic Cipher encode/decode lambdas are control-flow rich → scalar
  MAP_SEQ; vector benefit is mainly `SCAN_LONGEST_MATCH`.
- Pure-Python `VectorEngine` is a semantic reference, not a fast path.
- No ISA freeze in this milestone.

---

## 8. Evolution toward ISA

| Vector primitive | Future ISA sketch |
|------------------|-------------------|
| `batch_lookup` | `VLK` |
| `batch_has_key` | `VHK` |
| `batch_map` | predicated vector issue |
| `scan_longest_match` | `VSCAN` |
| `batch_add` | `VADD` |

ISA design should wait until fusion coverage, compiler hoisting, and
measured crossover points are better understood.
