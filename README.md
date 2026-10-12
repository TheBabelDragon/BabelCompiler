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
| ISA v0.1 frozen | ✅ Sprint 5 |
| **Memory hierarchy** | ✅ Sprint 6 — five-space model, ~42 KB on-chip |
| MIT License | ✅ |

**Oracle chain:** reference ≡ IR ≡ VM ≡ vector ≡ ISA binary ≡ memory-backed path.

---

## Quick start

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

---

## Layout

```
babel/
  ir.py  interpreter.py  bytecode.py  compiler.py  vm.py
  vector.py  isa.py  memory.py
  programs/
spec/
  cipher_behavior.md  babel_ir.md  babel_vm.md
  accelerator.md  babel_isa.md  memory_hierarchy.md
tests/
  test_cipher.py  test_babel_ir.py  test_vm.py
  test_vector.py  test_isa.py  test_memory.py
```

---

## Roadmap

0–5. Sprints 1–5 (done) — reference → IR → VM → vector → ISA freeze
6. Sprint 6 (done) — **memory hierarchy**
7. SystemVerilog RTL
8. FPGA bring-up
9. ASIC preparation

---

## License

MIT — see [LICENSE](LICENSE).
