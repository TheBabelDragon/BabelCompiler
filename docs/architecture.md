# BabelCompiler Architecture

Version: 0.1  
Scope: compiler stages, repository boundaries, and ownership contracts.

## Project identity

**BabelCompiler** is the independent compiler and hardware-targeting project
within TheBabelDragon. It owns source-to-IR compilation, IR passes,
optimization, lowering, code generation, and preparation of hardware
descriptions (RTL / FPGA / ASIC).

It does **not** own runtime authorization, execution lifecycle, or authoritative
shared state. Those belong to sibling repositories.

## Ownership contracts

### BabelCompiler (this repository)

- Source-to-IR compilation and frontends
- Typed intermediate representation (Babel IR)
- IR validation, transformation, and optimization
- Target lowering and instruction selection
- Code generation for supported targets
- Hardware description and synthesis preparation (RTL, FPGA constraints, ASIC prep)
- Backend conformance tests and compiler verification artifacts
- RIBBIT transformation contracts and deterministic receipts (verification layer)

Supported by actual implementations today: tree IR, reference interpreter,
bytecode compiler, stack VM, vector/ISA models, SystemVerilog RTL (including
SHA-256 unit), iCE40 FPGA host/bridge, OpenLane/ASIC checklist material.

### BabelCodec

- Canonical representation and encoding of values and instructions
- CPU reference semantics and instruction representation contracts
- Adapter and interoperability boundaries
- Binary inspection and conversion contracts

BabelCompiler may consume BabelCodec formats via versioned adapters; it does
not embed Codec ownership.

### BabelForge

- Execution authorization
- Runtime lifecycle and execution
- Verification and event journaling at runtime
- Runtime security boundaries

BabelCompiler produces artifacts that a BabelForge runtime may authorize and
execute. Compiler and runtime remain separate processes with versioned
interfaces.

### SELF-State Kernel

- Typed authoritative state
- Invariants and deterministic mutation
- Cross-language state parity

Compiler IR and runtime state models must remain compatible through explicit
contracts; neither repository owns the other’s state machine.

## Compiler pipeline stages

```
Source / program construction
        ↓
   Babel IR (tree, expression-oriented)
        ↓
   IR validation (structural + dynamic type checks in reference path)
        ↓
   Transformation / optimization (future; currently identity or direct lower)
        ↓
   Lowering → bytecode (stack VM)  or  vector/ISA forms
        ↓
   Target code generation / artifact
        ↓
   (optional) RTL / FPGA / ASIC preparation
```

Concrete stages implemented today:

1. **Program construction** — Python data structures (`babel.ir.Program`).
2. **Reference interpretation** — `babel.interpreter` (call-by-value, pure).
3. **Bytecode compilation** — `babel.compiler` → `CodeObject`.
4. **Stack VM execution** — `babel.vm`.
5. **Vector / ISA / memory** — supporting modules and tests.
6. **RTL** — `rtl/src/*.sv` (core, decoder, SHA-256 unit, vector unit, …).
7. **FPGA** — iCE40 top, UART host bridge, constraints.
8. **ASIC prep** — OpenLane config, synthesis scripts, checklists.

## Interface rules

- Prefer versioned schemas (IR schema version, receipt schema, contract schema).
- No mandatory runtime import of BabelForge, BabelCodec, or SELF-State from
  BabelCompiler production paths.
- Adapters live at boundaries; they are optional and version-checked.
- Hardware tooling (Yosys, nextpnr, OpenLane, vendor FPGA/ASIC tools) is
  **not** required for baseline CI. CI remains offline Python 3.12 unit tests.

## RIBBIT placement

RIBBIT (Reproducible Invariants, Behavioral Boundaries, and Independent Tests)
lives in this repository as a **verification and contracts** capability for
oracle transformations. It is not the compiler pipeline, not the runtime, and
not a substitute for BabelForge execution authorization.

See `spec/ribbit.md` and `babel/contracts.py` / `babel/receipt.py`.

## Historical note

Earlier documentation referred to this codebase as “BabelForge”. That name is
reserved for the runtime / authorization project. This repository is
BabelCompiler. Existing IR, VM, RTL, FPGA, ASIC, SHA-256, ROT13, and RIBBIT
work is preserved and remains the source of truth for those components.
