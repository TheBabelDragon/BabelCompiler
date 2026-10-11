# BabelForge

Experimental compiler / runtime / accelerator stack whose **first reference workload** is the Ultimate Angelic Cipher.

We do **not** start by designing silicon.

The Angelic Cipher is the first workload that forces us to build the compiler, IR, VM, accelerator boundary and verification methodology correctly.

---

## Current status

| Item | Status |
|------|--------|
| Pure computational reference | ✅ `reference/angelic_cipher.py` |
| UI separated | ✅ `apps/pythonista_app.py` |
| Golden test suite (reference) | ✅ |
| Behavioral specification | ✅ `spec/cipher_behavior.md` |
| Babel semantic model & IR | ✅ `spec/babel_ir.md` + `babel/ir.py` |
| IR interpreter | ✅ matches golden vectors |
| Cipher lowered to IR | ✅ `babel/programs/angelic_cipher_ir.py` |
| **Bytecode + compiler** | ✅ `babel/bytecode.py` + `babel/compiler.py` |
| **Stack VM** | ✅ `babel/vm.py` — matches golden vectors |
| MIT License | ✅ |

---

## Repository layout

```
BabelForge/
├── README.md
├── LICENSE
├── reference/
│   └── angelic_cipher.py       # oracle / golden reference
├── apps/
│   └── pythonista_app.py
├── spec/
│   ├── cipher_behavior.md      # language-independent contract
│   ├── babel_ir.md             # tree IR semantic model
│   └── babel_vm.md             # bytecode + stack VM (Sprint 3)
├── babel/
│   ├── ir.py                   # tree IR nodes
│   ├── interpreter.py          # tree-IR interpreter
│   ├── bytecode.py             # opcodes + CodeObject
│   ├── compiler.py             # tree IR → bytecode
│   ├── vm.py                   # stack VM
│   └── programs/
│       └── angelic_cipher_ir.py
├── tests/
│   ├── test_cipher.py          # reference oracle
│   ├── test_babel_ir.py        # IR interpreter vs oracle
│   └── test_vm.py              # VM vs oracle
└── examples/
```

---

## Quick start

```bash
# Full golden suite: reference + IR interpreter + VM
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

All layers must agree bit-for-bit.

---

## Roadmap

0. **Sprint 1** (done) — reference + tests + behavioral spec
1. **Sprint 2** (done) — Babel semantic model & IR + tree interpreter
2. **Sprint 3** (done) — BabelForge VM (bytecode + stack interpreter)
3. Identify accelerator-worthy operations
4. Tiny vector engine → matrix / systolic array
5. ISA freeze
6. Memory hierarchy exploration
7. SystemVerilog RTL
8. FPGA bring-up
9. ASIC preparation

---

## License

MIT — see [LICENSE](LICENSE).
