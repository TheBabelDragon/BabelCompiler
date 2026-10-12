# ASIC Preparation — Sprint 9

Foundry-oriented freeze package: area/power ballpark, I/O map, synthesis
constraints, and a compliance checklist tied to the golden oracle.

## Design freeze

| Block | In v0.1? |
|-------|:--------:|
| babel_core + memories | Yes |
| Domain table ROM | Yes |
| UART host bridge | Optional |
| Closures / SHA-256 / DRAM | No |

**ISA:** v0.1 frozen. **Oracle:** software golden suite.

## On-die memory

| Instance | Size |
|----------|------|
| IMEM | 8 KB |
| Scratchpad | 1 KB |
| VBUF | 4 KB |
| Table + const | < 1 KB |
| **Total** | **~13–16 KB** |

## Area / power (28 nm ballpark)

- Logic: ~20–35 kGE (excl. SRAM macros)
- Active: ~5–25 mW @ 50–100 MHz, 0.9 V

## Pads (minimal)

clk, rst_n, uart_rx, uart_tx, done, error, test_en, power.

## Compliance

See `tests/test_asic_checklist.py` and §9 of the full checklist in-repo.

## Next physical steps

OpenLane / commercial DC → SRAM macros → floorplan → DRC/LVS → MPW.
