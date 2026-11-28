# BabelCompiler Roadmap

Version: 0.1

Staged targets and work items. Items marked **implemented** are present in the
repository and covered by existing tests or hardware descriptions. Items marked
**planned** or **experimental** are not to be advertised as complete.

## Near term (foundation)

- [x] Tree IR + reference interpreter (Angelic Cipher, ROT13 golden vectors)
- [x] Bytecode compiler + stack VM
- [x] RIBBIT contracts and deterministic receipts
- [x] Vector / ISA / memory model modules
- [x] SystemVerilog RTL core (including iterative SHA-256 unit)
- [x] iCE40 FPGA host/bridge and constraints
- [x] ASIC / OpenLane preparation material
- [x] Explicit architecture boundaries and IR/backend contracts (this release)
- [ ] IR schema versioning and deterministic AST serialization
- [ ] Dedicated IR validation pass (malformed / unsupported / incompatible)
- [ ] Backend capability registry with negotiation helpers

## CPU / software targets

- [x] Reference interpreter (CPU)
- [x] Stack VM
- [ ] Additional CPU code-generation backends (native or via Codec)
- [ ] SIMD / vector lowering beyond the current vector model

## Accelerator / parallel targets

- [ ] CUDA backend (capability-gated; not implemented)
- [ ] WASM backend (capability-gated; not implemented)

## Hardware targets

- [x] RTL (SystemVerilog) sources
- [x] FPGA (iCE40) bring-up path
- [x] ASIC prep (OpenLane config, constraints, checklists)
- [ ] Formal equivalence / larger regression against golden models on hardware
- [ ] Additional FPGA families (as needed)

## Verification and contracts

- [x] RIBBIT oracle contracts and adversarial regressions
- [x] Golden vectors for SHA-256 model and ROT13
- [ ] Broader end-to-end compiler pipeline tests (IR → artifact → check)
- [ ] Optional property-based tests for IR transformations

## Explicit non-goals for v0.1

- Replacing working implementations with stubs
- Claiming SSA, static type safety, or optimization correctness without code
- Requiring proprietary FPGA/ASIC tooling in default CI
- Merging BabelForge runtime responsibilities into the compiler
- Advertising CUDA or WASM as implemented
