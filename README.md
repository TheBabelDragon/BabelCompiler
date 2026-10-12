# BabelForge

Experimental compiler / runtime / accelerator stack whose **first reference workload** is the Ultimate Angelic Cipher.

We do **not** start by designing silicon — but we have arrived at RTL.

---

## Current status

| Item | Status |
|------|--------|
| Reference oracle | ✅ |
| Tree IR + interpreter | ✅ Sprint 2 |
| Bytecode + stack VM | ✅ Sprint 3 |
| Tiny vector engine | ✅ Sprint 4 |
| ISA v0.1 frozen | ✅ Sprint 5 |
| Memory hierarchy | ✅ Sprint 6 (~42 KB on-chip) |
| **SystemVerilog RTL** | ✅ Sprint 7 — core + 5 memory ports |
| MIT License | ✅ |

---

## Quick start (software)

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

## RTL simulation

```bash
iverilog -g2012 -o sim rtl/src/*.sv rtl/tb/tb_babel_core.sv && vvp sim
```

---

## Layout

```
babel/          # Python: IR, VM, vector, ISA, memory
rtl/
  src/          # SystemVerilog modules
  tb/           # Testbench
spec/           # Design docs
tests/          # Golden software suite
```

---

## Roadmap

0–6. Sprints 1–6 (done)
7. Sprint 7 (done) — **SystemVerilog RTL**
8. FPGA bring-up
9. ASIC preparation

---

## License

MIT — see [LICENSE](LICENSE).
