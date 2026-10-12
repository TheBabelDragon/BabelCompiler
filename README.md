# BabelForge

Experimental compiler / runtime / accelerator stack whose **first reference workload** is the Ultimate Angelic Cipher.

We do **not** start by designing silicon.

---

## Current status

| Item | Status |
|------|--------|
| Reference oracle | ✅ |
| Tree IR + interpreter | ✅ Sprint 2 |
| Bytecode + stack VM | ✅ Sprint 3 |
| Tiny vector engine | ✅ Sprint 4 |
| **ISA v0.1 frozen** | ✅ Sprint 5 — encodings + binary format |
| MIT License | ✅ |

**All layers agree bit-for-bit:** reference ≡ IR ≡ VM ≡ vector ≡ ISA binary round-trip.

---

## Quick start

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

---

## Layout

```
babel/
  ir.py  interpreter.py
  bytecode.py  compiler.py  vm.py
  vector.py
  isa.py                         # ISA v0.1 codec + freeze checks
  programs/
spec/
  cipher_behavior.md  babel_ir.md  babel_vm.md
  accelerator.md  babel_isa.md   # frozen ISA
tests/
  test_cipher.py  test_babel_ir.py  test_vm.py
  test_vector.py  test_isa.py
```

---

## Roadmap

0. Sprint 1 (done) — reference + tests + behavioral spec
1. Sprint 2 (done) — Babel IR + tree interpreter
2. Sprint 3 (done) — bytecode + stack VM
3. Sprint 4 (done) — accelerator ops + tiny vector engine
4. Sprint 5 (done) — **ISA freeze v0.1**
5. Memory hierarchy exploration
6. SystemVerilog RTL
7. FPGA bring-up
8. ASIC preparation

---

## License

MIT — see [LICENSE](LICENSE).
