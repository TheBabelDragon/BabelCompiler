# Babel IR Contract

Version: 0.1 (aligned with existing tree IR implementation)  
Schema identifier: `babel-ir/0.1` (informal; formal versioning may be introduced later)

This document formalizes the **actual** capabilities of the Babel intermediate
representation as implemented in `babel/ir.py` and described in
`spec/babel_ir.md`. Claims of SSA form, static type safety, optimization
correctness, or backend completeness are **not** made unless implemented and
tested.

## 1. Module and function structure

- A program is a `Program` containing a list of `FunctionDef` and an optional
  `entry` name.
- Each `FunctionDef` has:
  - `name: str`
  - `params: List[Tuple[str, Type]]`
  - `body: Expr`
  - `return_type: Type`
- No modules, namespaces, or separate compilation units beyond a single
  `Program` object exist in the current implementation.

## 2. Types

| Type | Implementation | Notes |
|------|----------------|-------|
| `Unit` | `Unit()` | Singleton |
| `Bool` | `Bool()` | |
| `Int` | `Int()` | Arbitrary-precision (Python `int`) |
| `Char` | `Char()` | Length-1 string refinement |
| `String` | `String()` | UTF-8 |
| `List[T]` | `ListType(elem)` | |
| `Tuple[T…]` | `TupleType(elems)` | |
| `Map[K,V]` | `MapType(key, value)` | |
| `Fn[A→B]` | `FnType(params, result)` | Higher-order |

Equality of types is structural. The reference interpreter performs **dynamic**
type checks; there is no static type checker or inference in this release.

## 3. Values, constants, and operands

- `Const(value, ty)` — literal of a known type.
- `Var(name)` — name lookup in the current environment.
- Operands are themselves expressions (tree-shaped, expression-oriented IR).
- No explicit SSA names, phi nodes, or register allocation at this level.

## 4. Control flow and basic blocks

- Control is expression-based: `If`, `And`, `Or`, `Not`, `Let`, `Lambda`/`Call`.
- There are **no** basic blocks, CFG, or explicit jumps in the tree IR.
- The bytecode compiler introduces `JUMP`, `JUMP_IF_FALSE`, `JUMP_IF_TRUE` when
  lowering to the stack VM.

## 5. Instruction / expression semantics

Core expression classes (see `babel/ir.py`):

- Structured data: `TupleExpr`, `ListExpr`, `Get`, `Len`, `Concat`, `Join`
- Maps: `MapLit`, `Lookup`, `HasKey`
- Sequence: `MapSeq`, `Fold`
- Strings: `Upper`, `Slice`, `CharAt`, `StrEq`, `IsEmpty`
- Arithmetic / convert: `Add`, `IntToStr`, `StrToInt`
- Control: `If`, `And`, `Or`, `Not`
- Domain: `ScanLongestMatch`, `SHA256`
- Functions: `Lambda`, `Call`, `Let`

Evaluation model (reference interpreter):

- Call-by-value
- Pure (no program-visible side effects)
- Unbound variables and type mismatches are hard errors
- Integer overflow does not occur

## 6. Target-independent vs target-specific

- The tree IR is **target-independent**.
- Domain ops (`ScanLongestMatch`, `SHA256`) are named so later passes can
  rewrite them for hardware; they are still pure and defined for the reference
  interpreter.
- Target-specific forms appear after lowering (bytecode ops, ISA encodings,
  RTL modules).

## 7. Validation and diagnostics

- Structural construction is unchecked at construction time (Python dataclasses).
- The reference interpreter raises `EvalError` (or underlying exceptions) on
  unbound names, type mismatches, and out-of-bounds accesses.
- The bytecode compiler raises `CompileError` for unsupported expression kinds.
- There is no separate IR schema validator or diagnostic emitter beyond these.

Additional validation tests (malformed programs, missing entry, type-inconsistent
constants) are provided under `tests/` to lock the current behavior.

## 8. Serialization and stable identity

- IR is currently constructed as in-memory Python objects.
- No official binary or text serialization format is defined in this version.
- Deterministic identity for verification is provided at the **receipt** layer
  (RIBBIT) and for golden program outputs, not yet for the IR AST itself.
- Future work may introduce a stable textual or binary IR dump with a versioned
  schema; until then, programs are compared by semantic golden vectors.

## 9. Compatibility rules

- New expression kinds must be added to the interpreter, compiler, and tests
  together, or explicitly marked unsupported.
- Removing or changing the meaning of an existing op is a breaking change and
  requires a schema version bump and migration notes.
- Backends must declare the subset of ops they support (see backend contract).

## 10. Explicit non-claims

The current IR does **not** provide:

- SSA form
- Static type checking or inference
- Proven optimization correctness
- Memory model / pointers / mutation
- Parallelism or vectorization at the IR level (vector work lives in later stages)
- Formal verified compilation

These may appear in later versions; they must be implemented and tested before
being advertised.
