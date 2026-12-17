# BabelForge

Experimental compiler / runtime / accelerator stack.

**Workloads:** Ultimate Angelic Cipher · ROT13  
**Path:** oracle → IR → VM → vector → ISA → RTL → FPGA → ASIC  
**Crypto:** iterative SHA-256 HW (FIPS 180-4 model verified)

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

## Current status

| Item | Status |
|------|--------|
| Pure computational reference | ✅ `reference/angelic_cipher.py` |
| Behavioral specification | ✅ `spec/cipher_behavior.md` |
| **Babel semantic model & IR** | ✅ `spec/babel_ir.md` + `babel/ir.py` |
| **IR interpreter** | ✅ matches reference oracle on golden vectors |
| **Cipher lowered to IR** | ✅ `babel/programs/angelic_cipher_ir.py` |
| **BabelForge VM / bytecode** | ✅ Sprint 3 — semantic conformance (`spec/babel_vm.md`) |
| **VM profiling & characterization** | ✅ Sprint 4 — opt-in counters, deterministic JSON (`spec/profiling.md`) |
| **Vector execution backend** | ✅ Sprint 5 — opt-in VectorEngine in VM (`spec/accelerator.md`) |
| Tiny vector engine (reference) | ✅ `babel/vector.py` + accelerated cipher path |
| RIBBIT transformation contracts | ✅ `spec/ribbit.md` |
| MIT License | ✅ |

Sprint 3 delivers a stack VM and compiler that preserve tree-IR
semantics: `reference == interpreter == VM` on golden vectors and on
expanded differential tests (boolean lowering, lexical scoping,
closures, indexing/conversion failures, bytecode verification).

## Profiling (Sprint 4)

Opt-in VM instrumentation records dynamic opcode counts, map/sequence
statistics, SHA-256 sizes, and branch distribution without changing
semantics.  Canonical JSON reports under `profiles/` characterize the
Angelic Cipher and ROT13 workloads.  See [spec/profiling.md](spec/profiling.md).

```bash
PYTHONPATH=. python3 tools/characterize_workload.py
PYTHONPATH=. python3 -m unittest tests.test_profiling -v
```

## Vector execution backend (Sprint 5)

Optional VM backend that routes eligible operations through
`babel.vector.VectorEngine`.  Scalar remains the default; vector is
opt-in and independent of profiling.

```python
from babel.vm import VM

vm = VM(codes)                 # scalar (default)
vm = VM(codes, vector=True)    # opt-in vector backend
```

- `SCAN_LONGEST_MATCH` uses the vector scanner when enabled.
- Pure map-over-lookup `MAP_SEQ` patterns may fuse into `batch_lookup`.
- Unsafe / unproven callbacks fall back to scalar execution.
- Differential tests: `tests/test_vector_vm.py`.
- Timing harness: `tools/benchmark_vector.py` (reports measured times;
  does not claim unsupported speedups).

See [spec/accelerator.md](spec/accelerator.md) for architecture, fusion
eligibility rules, semantic guarantees, and known limitations.

```bash
PYTHONPATH=. python3 -m unittest tests.test_vector_vm -v
PYTHONPATH=. python3 tools/benchmark_vector.py
```

## RIBBIT (transformation contracts)

Oracle operations carry explicit contracts: declared claims vs verified results,
information-loss flags, and composition rules. Canonical receipts are versioned
and deterministic. See [spec/ribbit.md](spec/ribbit.md).

```bash
PYTHONPATH=. python3 -m unittest tests.test_ribbit_contracts -v
```

GoblinMode is the adversarial lab for these properties; it is not a patch to
this repository.

## Roadmap (high level)

0. **Sprint 1** (done) — reference + tests + behavioral spec
1. **Sprint 2** (done) — Babel semantic model & IR + reference interpreter
2. **Sprint 3** (done — semantic conformance) — BabelForge VM (stack interpreter for the IR)
3. **Sprint 4** (done — profiling) — deterministic VM profiling + accelerator suitability assessment
4. **Sprint 5** (done — vector execution backend) — optional VectorEngine integration in VM
5. ISA freeze (informed by fusion coverage + measured crossover points)
6. Memory hierarchy exploration
7. SystemVerilog RTL
8. FPGA bring-up
9. ASIC preparation

## License

MIT
