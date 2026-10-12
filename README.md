# BabelForge

Experimental compiler / runtime / accelerator stack whose **first reference workload** is the Ultimate Angelic Cipher.

We did **not** start by designing silicon — we earned it.

---

## Status

| Sprint | Deliverable | State |
|--------|-------------|-------|
| 1 | Reference oracle + golden tests | ✅ |
| 2 | Tree IR + interpreter | ✅ |
| 3 | Bytecode + stack VM | ✅ |
| 4 | Vector engine | ✅ |
| 5 | ISA v0.1 freeze | ✅ |
| 6 | Memory hierarchy (~42 KB) | ✅ |
| 7 | SystemVerilog RTL | ✅ |
| 8 | FPGA bring-up (iCE40) | ✅ |
| 9 | **ASIC preparation** | ✅ |

**Oracle chain:** reference ≡ IR ≡ VM ≡ vector ≡ ISA binary ≡ memory model.

---

## Quick start

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v

cd fpga/ice40 && make && make prog
PYTHONPATH=../.. python3 ../host/loader.py /dev/ttyUSB1 --program --tables --run
```

---

## Layout

```
babel/  rtl/  fpga/  asic/  spec/  tests/  reference/
```

---

## ASIC snapshot

- Logic ~20–35 kGE · On-die ~13–16 KB · 50 MHz SDC baseline
- Checklist: `tests/test_asic_checklist.py` · `spec/asic_prep.md`

---

## License

MIT — see [LICENSE](LICENSE).
