# BabelForge

Experimental compiler / runtime / accelerator stack whose **first reference workload** is the Ultimate Angelic Cipher.

We do **not** start by designing silicon.

The Angelic Cipher is the first workload that forces us to build the compiler, IR, VM, accelerator boundary and verification methodology correctly.

---

## Current status (Sprint 1 complete)

| Item | Status |
|------|--------|
| Repository created | ✅ |
| Pure computational reference | ✅ `reference/angelic_cipher.py` |
| UI separated | ✅ `apps/pythonista_app.py` |
| Golden test suite | ✅ 23 tests, all passing |
| Behavioral specification | ✅ `spec/cipher_behavior.md` |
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
│   └── cipher_behavior.md    # language-independent contract
├── tests/
│   └── test_cipher.py        # golden vectors + invariants
└── examples/                 # (future)
```

---

## Quick start

```bash
# Run the golden test suite
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

All 23 tests must pass.  They are the oracle against which every later
implementation (Babel IR, BabelForge VM, accelerator, RTL) will be checked.

---

## Roadmap (high level)

0. **Sprint 1** (done) — reference + tests + behavioral spec  
1. **Sprint 2** — Babel semantic model & IR  
2. BabelForge VM (interpreter for the IR)  
3. Identify accelerator-worthy operations  
4. Tiny vector engine → matrix / systolic array  
5. ISA freeze  
6. Memory hierarchy exploration  
7. SystemVerilog RTL  
8. FPGA bring-up  
9. ASIC preparation

See the original design notes for the full staged plan.

---

## License

MIT — see [LICENSE](LICENSE).
