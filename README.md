# BabelForge

Experimental compiler / runtime / accelerator stack whose **first reference workload** is the Ultimate Angelic Cipher.

We do **not** start by designing silicon.

---

## Current status

| Item | Status |
|------|--------|
| Reference oracle | ✅ `reference/angelic_cipher.py` |
| Behavioral spec | ✅ `spec/cipher_behavior.md` |
| Tree IR + interpreter | ✅ Sprint 2 |
| Bytecode + stack VM | ✅ Sprint 3 |
| **Accelerator analysis** | ✅ `spec/accelerator.md` |
| **Tiny vector engine** | ✅ `babel/vector.py` |
| **Vector cipher path** | ✅ matches golden vectors |
| MIT License | ✅ |

**All layers agree bit-for-bit:** reference ≡ IR interpreter ≡ VM ≡ vector engine.

---

## Quick start

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

---

## Layout

```
babel/
  ir.py  interpreter.py          # tree IR
  bytecode.py  compiler.py  vm.py  # stack VM
  vector.py                      # tiny vector engine (Sprint 4)
  programs/
    angelic_cipher_ir.py
    angelic_cipher_vector.py
spec/
  cipher_behavior.md  babel_ir.md  babel_vm.md  accelerator.md
tests/
  test_cipher.py  test_babel_ir.py  test_vm.py  test_vector.py
```

---

## Roadmap

0. Sprint 1 (done) — reference + tests + behavioral spec
1. Sprint 2 (done) — Babel IR + tree interpreter
2. Sprint 3 (done) — bytecode + stack VM
3. Sprint 4 (done) — accelerator-worthy ops + tiny vector engine
4. Tiny vector engine → matrix / systolic array (continue)
5. ISA freeze
6. Memory hierarchy exploration
7. SystemVerilog RTL
8. FPGA bring-up
9. ASIC preparation

---

## License

MIT — see [LICENSE](LICENSE).
