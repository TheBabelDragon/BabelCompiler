# BabelCompiler

Independent compiler and hardware-targeting project within the TheBabelDragon ecosystem.

**Responsibilities**

- Frontends and parsing
- Typed intermediate representation (Babel IR)
- IR validation and transformation
- Optimization and lowering
- Instruction selection and code generation
- Hardware description and synthesis preparation (RTL, FPGA, ASIC)
- Backend conformance and compiler verification

**Workloads (preserved):** Ultimate Angelic Cipher · ROT13  
**Path (existing):** oracle → IR → VM → vector → ISA → RTL → FPGA → ASIC  
**Crypto:** iterative SHA-256 HW (FIPS 180-4 model verified)

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

## Ecosystem boundaries

| Project | Owns |
|---------|------|
| **BabelCompiler** (this repo) | Source-to-IR, IR passes, target lowering, code generation, RTL/FPGA/ASIC preparation |
| **BabelCodec** | Canonical representation, encoding, CPU reference semantics, binary inspection/conversion |
| **BabelForge** | Execution authorization, runtime lifecycle, verification/event journaling, runtime security |
| **SELF-State Kernel** | Typed authoritative state, invariants, deterministic mutation, cross-language parity |

These repositories communicate via versioned interfaces and adapters. There are **no mandatory runtime dependencies** between them.

See [docs/architecture.md](docs/architecture.md) for the full ownership contracts.

## RIBBIT (transformation contracts)

RIBBIT is a **verification/contracts capability**, not the compiler architecture or runtime.

Oracle operations carry explicit contracts: declared claims vs verified results,
information-loss flags, and composition rules. Canonical receipts are versioned
and deterministic. See [spec/ribbit.md](spec/ribbit.md).

```bash
PYTHONPATH=. python3 -m unittest tests.test_ribbit_contracts -v
```

Claims and measured verification are kept separate. Receipts prove agreement on
recorded data under deterministic serialization; they do not prove algorithm
correctness, authorship, or cryptographic properties beyond what is stated.

## Documentation

- [docs/architecture.md](docs/architecture.md) — compiler stages and repository boundaries
- [docs/ir-contract.md](docs/ir-contract.md) — versioned IR semantics
- [docs/backend-contract.md](docs/backend-contract.md) — backend requirements and capabilities
- [docs/roadmap.md](docs/roadmap.md) — staged targets (CPU, SIMD, CUDA, WASM, hardware)
- [spec/](spec/) — detailed semantic models (IR, VM, ISA, RIBBIT, cipher, RTL, …)

## Status summary

| Area | Status |
|------|--------|
| Tree IR + reference interpreter | Implemented, golden-tested |
| Bytecode compiler + stack VM | Implemented, golden-tested |
| Vector / ISA / memory models | Implemented (see tests) |
| RTL (SystemVerilog) + SHA-256 unit | Present; synthesis tooling external |
| FPGA (iCE40) host/bridge | Present; board tooling external |
| ASIC / OpenLane prep | Present; proprietary tooling not required for CI |
| Static type checker / SSA | Not implemented |
| CUDA / WASM backends | Not implemented (capability-gated future) |

## License

MIT
