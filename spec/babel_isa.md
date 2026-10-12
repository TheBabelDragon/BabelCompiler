# Babel ISA v0.1 — Frozen (Sprint 5)

This document **freezes** the BabelForge instruction set architecture
for the path from the stack VM and vector engine toward RTL / FPGA / ASIC.

After this sprint, opcode numbers, instruction formats, and binary
layout defined here must not change without a version bump.

---

## 1. Design goals

1. **Stable encodings.** Hardware teams can hard-wire decode logic.
2. **Covers both scalar and vector.** Scalar ops from the stack VM;
   vector ops from the Sprint-4 engine.
3. **Simple binary format.** Easy to emit from the compiler and to
   load onto an FPGA soft-core or testbench.
4. **Oracle fidelity.** Any compliant implementation must pass the
   same golden vectors as the reference / IR / VM / vector paths.

---

## 2. Instruction format

All instructions are fixed-width little-endian:

```
┌──────────┬──────────────┐
│ opcode   │  arg (u32)   │
│ 1 byte   │  4 bytes     │
└──────────┴──────────────┘
```

Total: **5 bytes per instruction**.  Opcode `0x00` is reserved.

---

## 3. Scalar opcode map (frozen)

Numbers match `babel.bytecode.Op` and must not be reassigned.

| Opcode | Hex | Name |
|-------:|:---:|------|
| 1 | 01 | LOAD_CONST |
| 2 | 02 | LOAD_LOCAL |
| 3 | 03 | STORE_LOCAL |
| 4 | 04 | LOAD_GLOBAL |
| 5 | 05 | POP |
| 10 | 0A | BUILD_TUPLE |
| 11 | 0B | BUILD_LIST |
| 12 | 0C | BUILD_MAP |
| 13 | 0D | GET |
| 14 | 0E | LEN |
| 15 | 0F | CONCAT |
| 16 | 10 | JOIN |
| 20 | 14 | LOOKUP |
| 21 | 15 | HAS_KEY |
| 30 | 1E | MAP_SEQ |
| 31 | 1F | FOLD |
| 40 | 28 | UPPER |
| 41 | 29 | SLICE |
| 42 | 2A | CHAR_AT |
| 43 | 2B | STR_EQ |
| 44 | 2C | IS_EMPTY |
| 50 | 32 | ADD |
| 51 | 33 | INT_TO_STR |
| 52 | 34 | STR_TO_INT |
| 60 | 3C | JUMP |
| 61 | 3D | JUMP_IF_FALSE |
| 62 | 3E | JUMP_IF_TRUE |
| 63 | 3F | NOT |
| 70 | 46 | SCAN_LONGEST_MATCH |
| 71 | 47 | SHA256 |
| 80 | 50 | MAKE_CLOSURE |
| 81 | 51 | CALL |
| 82 | 52 | RETURN |

---

## 4. Vector opcode map (frozen)

| Opcode | Hex | Name | VectorEngine API |
|-------:|:---:|------|------------------|
| 100 | 64 | VLK | batch_lookup |
| 101 | 65 | VHK | batch_has_key |
| 102 | 66 | VMAP | batch_map |
| 103 | 67 | VADD | batch_add |
| 104 | 68 | VSEL | batch_select |
| 105 | 69 | VSCAN | scan_longest_match |

---

## 5. Binary module format

Function blob magic: `BBL0`.  Program magic: `BBLP`.

See `babel/isa.py` for the full layout (header, constants, nested
code, bytecode section).

---

## 6. Compliance

An implementation is **Babel ISA v0.1 compliant** if it accepts the
binary format, and scalar execution of the Angelic Cipher matches the
golden vectors.

Reference: `babel/isa.py`, `tests/test_isa.py`.

---

## 7. Versioning

- **Major** (BBL0 → BBL1): breaking encoding or opcode renumbering.
- New opcodes only in reserved ranges without a major bump.

Sprint 5 freezes **v0.1**.
