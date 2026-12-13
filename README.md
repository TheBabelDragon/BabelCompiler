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
| RIBBIT transformation contracts | ✅ `spec/ribbit.md` |
| MIT License | ✅ |

Sprint 3 delivers a stack VM and compiler that preserve tree-IR
semantics: `reference == interpreter == VM` on golden vectors and on
expanded differential tests (boolean lowering, lexical scoping,
closures, indexing/conversion failures, bytecode verification).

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
3. Identify accelerator-worthy operations
4. Tiny vector engine → matrix / systolic array
5. ISA freeze
6. Memory hierarchy exploration
7. SystemVerilog RTL
8. FPGA bring-up
9. ASIC preparation

## License

MIT
