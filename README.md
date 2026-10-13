# BabelForge

Experimental compiler / runtime / accelerator stack — Angelic Cipher + ROT13 workloads.

## Status

Sprints 1–9 complete (oracle → ASIC prep). Sprint 10: second workload, OpenLane, SHA-256 stub.

**98 tests** — both workloads match across IR / VM / ISA.

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

## Layout

`babel/` `rtl/` `fpga/` `asic/` `openlane/` `spec/` `tests/` `reference/`

## License

MIT
