# BabelForge VM — Sprint 3

Stack-based virtual machine that executes a linearised form of the
Babel IR defined in `spec/babel_ir.md`.

The tree IR remains the source of truth.  The compiler
(`babel.compiler`) lowers a `Program` of tree expressions into
`CodeObject`s of bytecode.  The VM (`babel.vm`) interprets those
code objects.  Golden tests require:

```
reference  ==  tree-IR interpreter  ==  VM
```

on every vector from Sprint 1 / Sprint 2.

---

## 1. Design principles

1. **Stack machine.** Operand stack for expression evaluation; local
   slots for named bindings (`Let`, function parameters).
2. **Same semantics as the tree interpreter.** No new behaviour —
   only a different evaluation strategy.
3. **First-class functions.** Lambdas and top-level functions compile
   to independent `CodeObject`s.  Closures capture the defining frame.
4. **Named domain ops remain opcodes.** `SCAN_LONGEST_MATCH`, `SHA256`,
   `LOOKUP`, `MAP_SEQ`, etc. stay explicit so later accelerator passes
   can rewrite them.
5. **Host intrinsic `__chars`** is still present (Sprint-2 bridge);
   a later sprint may replace it with a native `CHARS` opcode.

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

Full stack effects are documented in the source (`babel/bytecode.py`) and
the design notes in the Sprint 3 implementation.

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
)
```

---

## 5. Execution model

- Call-by-value.
- Each call pushes a frame: `{code, ip, locals, stack, free}`.
- `RETURN` pops the frame and pushes the result onto the caller’s stack.
- Unbound names and type errors raise `VMError`.

---

## 6. Out of scope for Sprint 3

- Register allocation / SSA.
- JIT, tracing, or specialisation.
- Parallelism or accelerator offload.
- Concrete textual assembly syntax.

---

## 7. Evolution

Next: identify accelerator-worthy opcodes (`LOOKUP`, `MAP_SEQ`,
`SCAN_LONGEST_MATCH`, integer arithmetic) and begin a tiny vector path.
Opcode names and stack effects defined here are intended to survive
into the ISA freeze.
