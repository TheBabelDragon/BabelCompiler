# VM Profiling & Workload Characterization — Sprint 4

Establish an evidence-based understanding of which Babel operations
deserve hardware acceleration **before** expanding the vector engine.

Profiling is **opt-in**.  With profiling disabled the VM execution path
is identical to Sprint 3; golden and differential tests are unchanged.

---

## 1. Instrumentation (Phase 1)

`babel.profile.ProfileCollector` records:

| Category | What is counted |
|----------|-----------------|
| Opcode counts | Global and per-function dynamic execution counts |
| Type distributions | Operand / result types for LOOKUP, HAS_KEY, ADD (where practical) |
| Sequence lengths | Lengths seen by MAP_SEQ, FOLD, SCAN_LONGEST_MATCH |
| Collection sizes | BUILD_LIST / BUILD_TUPLE / BUILD_MAP arities; map sizes at lookup |
| Map lookups | LOOKUP + HAS_KEY counts and observed map sizes |
| SHA256 | Invocation count and input sizes in **UTF-8 bytes** (same encoding the VM hashes) |
| MAP_SEQ / FOLD | Total element iterations |
| CALL / MAKE_CLOSURE | Frequency |
| Branches | JUMP_IF_FALSE / JUMP_IF_TRUE taken vs not-taken |

Enable via:

```python
from babel.vm import VM
from babel.profile import ProfileCollector

pc = ProfileCollector()
vm = VM(codes, profile=pc)          # or profile=True
result = vm.call("transliterate", "hello")
print(pc.to_json(workload="demo"))
```

Semantics are never altered: `reference == interpreter == VM(profile=off) == VM(profile=on)`.

---

## 2. Workload characterization (Phase 2)

`tools/characterize_workload.py` runs the Ultimate Angelic Cipher
pipeline (transliterate → encode → decode → checksum) on short, medium,
and long inputs, plus ROT13.

Checked-in reports live under `profiles/`:

- `angelic_cipher_{short,medium,long}.json`
- `angelic_cipher_merged.json`
- `rot13.json`

---

## 3. Report schema (Phase 3)

```
schema_version: "1.0.0"
workload: string
workload_inputs: [string]
vm_config: object
notes: string
dynamic:
  opcode_counts: { Op.name: int }
  opcode_by_function: { fn: { Op.name: int } }
  type_distributions: { "op:role": { type: int } }
  seq_lengths: { len: int }
  collection_sizes: { size: int }
  map_lookup_count: int
  map_sizes_observed: { size: int }
  sha256_count: int
  sha256_input_sizes: { size: int }   # size = UTF-8 byte length of input string
  map_seq_iterations: int
  fold_iterations: int
  call_count: int
  make_closure_count: int
  branch_taken: int
  branch_not_taken: int
  entry_calls: { name: int }
  total_opcodes: int
```

- Deterministic serialisation: `json.dumps(..., sort_keys=True)`.
- No timestamps, hostnames, or wall-clock fields in the canonical payload.
- Dynamic counts are separated from any future timing measurements.

---

## 4. Accelerator suitability (Phase 4)

Assessment of candidate operations based on **measurements** from the
Angelic Cipher + ROT13 workloads and semantic analysis.  Frequency alone
does not decide acceleration priority.

### LOOKUP / HAS_KEY

| Dimension | Assessment |
|-----------|------------|
| Frequency | **High** (measured) — dominate encode/decode and ROT13 per-character work |
| Computational cost | Low per op (hash/dict); volume is large (**architectural estimate**, not timed) |
| Parallelization | Excellent — independent keys over a shared table (**architectural**) |
| Memory access | Read-mostly tables; good for ROM / parallel CAM (**architectural**) |
| Data dependencies | None across elements of a batch |
| HW complexity | Low–medium (table ROM + parallel compare / hash) (**architectural**) |
| **Verdict** | **Strong candidate** — batch_lookup / batch_has_key already in vector engine |

### MAP_SEQ

| Dimension | Assessment |
|-----------|------------|
| Frequency | **High** (measured) — one per encode/decode/rot13 over the character sequence |
| Computational cost | Dominated by the mapped function (closures, lookups) |
| Parallelization | Data-parallel when the mapped fn is pure (**architectural**) |
| Memory access | Sequential read of input; write of output vector |
| Data dependencies | Independent iterations |
| HW complexity | Medium (**architectural**) |
| **Verdict** | **Strong candidate** as the outer parallel skeleton; accelerate together with LOOKUP |

### FOLD

| Dimension | Assessment |
|-----------|------------|
| Frequency | **Low** (measured: 0 in golden profiles) |
| Computational cost | Sequential by definition |
| Parallelization | Limited (associative folds can tree-reduce) (**architectural**) |
| **Verdict** | **Defer** — not hot in this workload |

### SCAN_LONGEST_MATCH

| Dimension | Assessment |
|-----------|------------|
| Frequency | **Moderate** (measured: once per transliterate) |
| Computational cost | **High** — O(n × \|keys\|) naive scan (**algorithmic**, not wall-clock) |
| Parallelization | Prefix-dependent; harder than pure map (**architectural**) |
| **Verdict** | **Strong specialised candidate** — keep as named primitive |

### Integer arithmetic (ADD)

| Dimension | Assessment |
|-----------|------------|
| Frequency | **Low** (measured: essentially absent; gematria precomputed as strings) |
| **Verdict** | **Keep in scalar ALU** — not justified by this workload’s dynamic counts |

### SHA256

| Dimension | Assessment |
|-----------|------------|
| Frequency | **Low** (measured: once per checksum) |
| Computational cost | **High** per invocation (64 rounds; **algorithmic**, not timed here) |
| **Verdict** | **Yes, dedicated crypto unit** — absolute work is large; RTL model exists |

### Summary priority (evidence-based)

1. **LOOKUP / HAS_KEY + MAP_SEQ** — highest measured dynamic volume; ideal for the tiny vector engine.
2. **SCAN_LONGEST_MATCH** — specialised; high algorithmic cost per call.
3. **SHA256** — dedicated unit; not a vector-lane concern.
4. **ADD** — not hot here; retain scalar path.
5. **FOLD** — not observed; defer.

Do **not** accelerate pure bookkeeping opcodes (`LOAD_CONST`, `LOAD_LOCAL`, `RETURN`) despite high counts — they are control overhead, not computational kernels.

No hardware performance claims are made without benchmarks; judgments above mix **measured frequency** with **architectural / algorithmic** cost estimates explicitly labeled as such.

---

### Measurement note: ROT13 table materialization

The ROT13 IR embeds a `MapLit` table inside the per-character lambda body.
The compiler therefore emits `BUILD_MAP` + many `LOAD_CONST` on **every**
character, which appears as very high `LOAD_CONST` / `BUILD_MAP` counts in
`profiles/rot13.json` (e.g. ~40k `LOAD_CONST` across short+medium+long).

These counts are **correct measurements of the current bytecode**, not
profiler error.  They indicate a compiler/IR improvement opportunity
(hoist the table to a once-built constant / global) rather than a need
to accelerate `BUILD_MAP` itself.  True per-character work is the
`LOOKUP` count (~388), which is the accelerator-relevant figure.

## 5. Tests & CI (Phase 5)

- `tests/test_profiling.py` — correctness, disabled-equivalence, deterministic JSON, golden workload counters, regression vs reference.
- Full suite must pass with profiling code present and opt-in.
- Offline CI workflow unchanged.

---

## 6. Evolution

Next steps after this milestone:

- Expand vector engine coverage guided by these profiles.
- Optional lightweight timing harness (wall-clock kept *outside* canonical JSON).
- ISA freeze informed by the priority list above.
- Compiler pass to hoist loop-invariant `MapLit` construction (ROT13 case).
