# BabelForge VM — Sprint 3

Stack-based virtual machine that executes a linearised form of the
Babel IR defined in `spec/babel_ir.md`.

The tree IR remains the source of truth.  The compiler
(`babel.compiler`) lowers a `Program` of tree expressions into
`CodeObject`s of bytecode.  The VM (`babel.vm`) interprets those
code objects.  Golden and differential tests require:

```
reference  ==  tree-IR interpreter  ==  VM
```

on every vector from Sprint 1 / Sprint 2, plus expanded semantic
coverage (boolean lowering, lexical scoping, closures, indexing /
conversion failures, and bytecode validation).

---

## 1. Design principles

1. **Stack machine.** Operand stack for expression evaluation; local
   slots for named bindings (`Let`, function parameters).
2. **Same semantics as the tree interpreter.** No new behaviour —
   only a different evaluation strategy.
3. **First-class functions.** Lambdas and top-level functions compile
   to independent `CodeObject`s.  Closures capture the defining frame
   via compiler-recorded free-variable slots (shadow-safe).
4. **Named domain ops remain opcodes.** `SCAN_LONGEST_MATCH`, `SHA256`,
   `LOOKUP`, `MAP_SEQ`, etc. stay explicit so later accelerator passes
   can rewrite them.
5. **Host intrinsic `__chars`** is still present (Sprint-2 bridge);
   a later sprint may replace it with a native `CHARS` opcode.
6. **Bytecode verification.** A static pass (`verify_code`) runs before
   execution: opcode validity, const/local/code-pool indexes, jump
   targets (including rejection of reachable jump-to-end paths),
   free-slot indexes validated against the enclosing frame at each
   `MAKE_CLOSURE`, stack underflow on every reachable path, consistent
   stack depth at control-flow joins, and a reachable `RETURN`.
   Malformed bytecode raises structured `VMError` rather than leaking
   Python exceptions.

---

## 2. Value model

Identical to the tree interpreter:

| Runtime value   | Python representation          |
|-----------------|--------------------------------|
| Unit            | `None`                         |
| Bool            | `bool`                         |
| Int             | `int`                          |
| Char / String   | `str`                          |
| List            | `list`                         |
| Tuple           | `tuple`                        |
| Map             | `dict`                         |
| Function        | `Closure(code, free_vars)`     |

Boolean operators (`And` / `Or` / `Not`) use Python truthiness for
control flow and always yield a real `bool` (matching the interpreter,
including non-boolean truthy/falsy operands).

---

## 3. Instruction set (summary)

| Group | Opcodes |
|-------|---------|
| Constants & locals | `LOAD_CONST`, `LOAD_LOCAL`, `STORE_LOCAL`, `LOAD_GLOBAL`, `POP` |
| Structured data | `BUILD_TUPLE`, `BUILD_LIST`, `BUILD_MAP`, `GET`, `LEN`, `CONCAT`, `JOIN` |
| Maps | `LOOKUP`, `HAS_KEY` |
| Sequence | `MAP_SEQ`, `FOLD` |
| Strings | `UPPER`, `SLICE`, `CHAR_AT`, `STR_EQ`, `IS_EMPTY` |
| Arithmetic | `ADD`, `INT_TO_STR`, `STR_TO_INT` |
| Control | `JUMP`, `JUMP_IF_FALSE`, `JUMP_IF_TRUE`, `NOT` |
| Domain | `SCAN_LONGEST_MATCH`, `SHA256` |
| Calls | `MAKE_CLOSURE`, `CALL`, `RETURN` |

Full stack effects are documented in the source (`babel/bytecode.py`).

---

## 4. Code object

```
CodeObject(
  name: str,
  bytecode: list[Instruction],
  constants: list[Any],
  code_pool: list[CodeObject],
  nlocals: int,
  param_count: int,
  local_names: list[str],
  free_slots: list[(name, slot)],  # capture map for closures
)
```

---

## 5. Execution model

- Call-by-value.
- Each call pushes a frame: `{code, ip, locals, stack, free}`.
- `RETURN` pops the frame and pushes the result onto the caller’s stack.
- Unbound names, type/index errors, and verification failures raise `VMError`.
- Lexical scoping: every `Let` allocates a fresh local slot; outer
  bindings remain visible to sibling expressions and to closures that
  captured them before a shadow.

---

## 6. Sprint 3 status

**Completed in this conformance pass:**

- Boolean lowering matches the interpreter for all truthy/falsy operands.
- Lexical scoping and closure capture (including nested shadowing and
  multiple closures over different environments).
- Differential tests beyond the Angelic Cipher workload.
- Static bytecode verification with structured errors (CFG-aware).
- Deterministic `SCAN_LONGEST_MATCH` (longest-first, lexicographic ties).

**Still out of scope / remaining work:**

- Register allocation / SSA.
- JIT, tracing, or specialisation.
- Parallelism or accelerator offload.
- Concrete textual assembly syntax.
- Native `CHARS` opcode (host `__chars` remains).

---

## 7. Evolution

Next: identify accelerator-worthy opcodes (`LOOKUP`, `MAP_SEQ`,
`SCAN_LONGEST_MATCH`, integer arithmetic) and begin a tiny vector path.
Opcode names and stack effects defined here are intended to survive
into the ISA freeze.
