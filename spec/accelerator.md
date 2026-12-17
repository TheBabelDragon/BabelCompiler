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
### `batch_has_key(keys, table) → mask`
### `batch_map(seq, fn) → results`
### `batch_add(a, b) → list[int]`
### `batch_select(mask, if_true, if_false) → list`
### `scan_longest_match(text, table) → string`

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
     → VectorEngine         (pure lookup     remain scalar
       .scan_longest_match   → batch_*)      (batch used by
                                              fusion only)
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
| `SCAN_LONGEST_MATCH` | Always uses `VectorEngine.scan_longest_match` when vector enabled |
| Pure `MAP_SEQ` + `LOOKUP` | Fused into `batch_lookup` / `batch_has_key` when eligibility proven |
| Arbitrary `MAP_SEQ` | Scalar per-element callbacks |
| Standalone `LOOKUP` / `HAS_KEY` | Scalar (batch APIs reserved for fusion) |
| `FOLD`, control, arithmetic | Scalar |

### Fusion eligibility rules (conservative)

A `MAP_SEQ` callback may be fused only when **all** of the following hold:

1. The function is a `Closure` with exactly one parameter.
2. The bytecode is a straight-line pure lookup:
   `<load mapping>  <load key=param0>  <load default>  LOOKUP  RETURN`
3. The mapping is a `dict` resolved from a free variable or constant pool
   entry (no `BUILD_MAP` / side-effecting construction inside the body).
4. The default is a constant, a free variable, or the key itself (`param0`).
5. No other opcodes, no nested calls, no control flow.

**Rejected** (execute scalar):

- Closures that rebuild maps each iteration (e.g. ROT13 `MapLit`-in-lambda).
- Side-effecting or exception-raising intermediate computation.
- Multi-parameter or higher-order bodies.
- Python host callables whose purity cannot be proven.
- Any pattern that fails the structural check above.

When fusion is rejected, the VM records a fallback and runs the ordinary
per-element scalar path.  Observable results, exception types, callback
invocation counts/order, and missing-key defaults are preserved.

### Semantic guarantees

- Input iteration order and output ordering preserved.
- Exception type and observable exception behaviour preserved.
- Callback invocation count and order preserved on the scalar path.
- Mutable mapping behaviour: batch ops see the mapping state at the
  start of the fused call (equivalent to sequential `.get` on a
  non-mutating map).
- Missing-key defaults identical to scalar `mapping.get(key, default)`.
- Exact scalar fallback when eligibility is not proven.
- Closure and lexical-scope semantics unchanged.
- Profiling remains opt-in and independent of the vector backend.

### Scalar fallback coverage

Any of: disabled vector backend, non-Closure callback, multi-param
closure, non-LOOKUP body, map constructed inside the closure, control
flow, nested calls → **scalar path**.

---

## 6. Benchmark methodology and results

`tools/benchmark_vector.py` measures wall-clock time for scalar vs
vector VM on representative workloads.  Timing is **outside** the
canonical profiling JSON (which remains count-only and deterministic).

Measured dimensions:

- Scalar vs vector execution time
- Batch sizes / input lengths
- Lookup / MAP_SEQ / cipher / ROT13 / SCAN throughput
- Fusion hit vs fallback frequency

**Honest reporting:** pure-Python batching may add overhead relative to
the tight scalar loop for small inputs.  The interface establishes a
valid backend boundary for future optimised (NumPy / hardware)
implementations.  **Do not claim a speedup unless benchmarks demonstrate
one.**

Run:

```bash
PYTHONPATH=. python3 tools/benchmark_vector.py
```

Results vary by host; the tool prints measured numbers without asserting
performance targets.

---

## 7. Known limitations

- Fusion only recognises a narrow pure-LOOKUP bytecode pattern.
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
