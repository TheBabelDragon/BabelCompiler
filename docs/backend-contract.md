# Backend Contract

Version: 0.1

A BabelCompiler backend consumes validated IR (or a lowered form) and produces
a target artifact. The pipeline stages are:

```
IR → validation → optimization → lowering → target code generation → artifact
```

Not every stage is fully populated for every target. Backends must declare their
capabilities honestly.

## Required interface shape

A backend should expose (conceptually or as concrete adapters):

1. **Capability declaration**
   - Supported operations / expression kinds
   - Supported types and widths
   - Memory model assumptions
   - Calling convention (if applicable)
   - Alignment requirements
   - Target features / extensions
   - Unsupported-operation diagnostics (clear errors, not silent drops)

2. **Pipeline stages**
   - Accept IR or an intermediate form
   - Validate against declared capabilities
   - Optional optimization / rewrite
   - Lowering to target representation
   - Emit artifact (bytecode, object, RTL, bitstream prep, …)

3. **Diagnostics**
   - Unsupported ops must produce a diagnostic that names the op and the backend.
   - Capability negotiation should fail closed when a required op is missing.

## Implemented and preserved backends / targets

| Target | Status | Notes |
|--------|--------|-------|
| Reference interpreter | Implemented | Golden-tested against Angelic Cipher & ROT13 |
| Stack VM (bytecode) | Implemented | `babel.compiler` + `babel.vm` |
| Vector model | Implemented | `babel.vector`, tests |
| ISA model | Implemented | `babel.isa`, tests |
| RTL (SystemVerilog) | Present | `rtl/src/*`; SHA-256 unit, stack core, vector unit |
| FPGA (iCE40) | Present | Top, host bridge, UART, constraints; board tools external |
| ASIC / OpenLane | Present | Config + checklists; no proprietary tools in CI |

## Capability-gated / future targets

| Target | Status |
|--------|--------|
| CUDA | Not implemented — do not advertise |
| WASM | Not implemented — do not advertise |
| Additional CPU ISAs / SIMD extensions | Partial (vector path exists); further work planned |

## Capability declaration example (illustrative)

```text
Backend: stack-vm
Supported ops: Const, Var, Let, Tuple, List, Get, Len, Concat, Join,
               MapLit, Lookup, HasKey, MapSeq, Fold, Upper, Slice, CharAt,
               StrEq, IsEmpty, Add, IntToStr, StrToInt, If, And, Or, Not,
               ScanLongestMatch, SHA256, Lambda, Call
Types: Unit, Bool, Int, Char, String, List, Tuple, Map, Fn
Memory: stack + heap objects managed by the VM; no raw pointers in IR
Calling: positional params; closures via MAKE_CLOSURE
Unsupported: any future op not listed → CompileError
```

RTL / FPGA / ASIC targets consume lowered or specialized forms (ISA encodings,
memory layout, SHA-256 unit interface) rather than the full tree IR directly.

## Rules for new backends

1. Document the capability set before merging.
2. Add tests that exercise supported paths and that unsupported ops diagnose.
3. Do not claim SSA, type safety, or optimization properties unless the backend
   implements and tests them.
4. Keep baseline CI free of proprietary or hardware-specific tools.

## Relationship to other repositories

- **BabelCodec** may define binary encodings that a backend emits or consumes.
- **BabelForge** may load and authorize the resulting artifact; the backend does
  not perform runtime authorization.
- **SELF-State** may share type vocabulary; state ownership remains with the kernel.
