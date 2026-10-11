# BabelForge

Experimental compiler / runtime / accelerator stack whose **first reference workload** is the Ultimate Angelic Cipher.

We do **not** start by designing silicon.

The Angelic Cipher is the first workload that forces us to build the compiler, IR, VM, accelerator boundary and verification methodology correctly.

---

## Current status

| Item | Status |
|------|--------|
| Repository created | ✅ |
| Pure computational reference | ✅ `reference/angelic_cipher.py` |
| UI separated | ✅ `apps/pythonista_app.py` |
| Golden test suite (reference) | ✅ 23 tests, all passing |
| Behavioral specification | ✅ `spec/cipher_behavior.md` |
| **Babel semantic model & IR** | ✅ `spec/babel_ir.md` + `babel/` |
| **IR interpreter** | ✅ matches golden vectors |
| **Cipher lowered to IR** | ✅ `babel/programs/angelic_cipher_ir.py` |
| MIT License | ✅ |

---

## Repository layout

```
BabelForge/
├── README.md
├── LICENSE
├── reference/
│   └── angelic_cipher.py      # oracle / golden reference (no UI)
├── apps/
│   └── pythonista_app.py     # Pythonista UI only; calls the reference
├── spec/
│   ├── cipher_behavior.md    # language-independent contract
│   └── babel_ir.md           # Babel IR semantic model (Sprint 2)
├── babel/
│   ├── ir.py                 # IR node definitions
│   ├── interpreter.py        # reference interpreter
│   └── programs/
│       └── angelic_cipher_ir.py  # cipher lowered to IR
├── tests/
│   ├── test_cipher.py        # golden vectors against the reference
│   └── test_babel_ir.py      # IR interpreter vs reference oracle
└── examples/                 # (future)
```

---

## Quick start

```bash
# Run the full golden test suite (reference + IR)
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

All tests must pass.  They are the oracle against which every later
implementation (BabelForge VM, accelerator, RTL) will be checked.

---

## Roadmap (high level)

0. **Sprint 1** (done) — reference + tests + behavioral spec
1. **Sprint 2** (done) — Babel semantic model & IR + reference interpreter
2. **Sprint 3** — BabelForge VM (linearised / stack or register interpreter for the IR)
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
