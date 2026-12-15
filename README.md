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
| **Loop-invariant MapLit hoisting** | ✅ Sprint 5 — semantics-preserving IR pass (`spec/optimize.md`) |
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

Sprint 5 hoists pure constant `MapLit` nodes out of `MapSeq`/`Fold`
callbacks when safe, cutting repeated `BUILD_MAP` work (ROT13).  Toggle with
`Compiler(optimize=False)`.  See [spec/optimize.md](spec/optimize.md).

```bash
PYTHONPATH=. python3 -m unittest tests.test_optimize -v
PYTHONPATH=. python3 tools/bench_hoist.py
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
4. **Sprint 5** (done — MapLit hoist) — loop-invariant constant map hoisting (`spec/optimize.md`)
5. Tiny vector engine → matrix / systolic array
6. ISA freeze
7. Memory hierarchy exploration
8. SystemVerilog RTL
9. FPGA bring-up
10. ASIC preparation

## License

MIT
