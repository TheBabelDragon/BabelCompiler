# BabelForge

Experimental compiler / runtime / accelerator stack — Ultimate Angelic Cipher first workload.

## Status

| Item | Status |
|------|--------|
| Reference → IR → VM → vector → ISA | ✅ Sprints 1–5 |
| Memory hierarchy | ✅ Sprint 6 |
| SystemVerilog RTL | ✅ Sprint 7 |
| **FPGA bring-up (iCE40)** | ✅ Sprint 8 |

## Software tests

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

## FPGA (iCEBreaker)

```bash
cd fpga/ice40 && make && make prog
PYTHONPATH=../.. python3 ../host/loader.py /dev/ttyUSB1 --program --tables --run
```

## Roadmap

0–8 done · 9 ASIC preparation

## License

MIT
