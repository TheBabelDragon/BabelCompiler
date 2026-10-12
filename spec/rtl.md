# SystemVerilog RTL — Sprint 7

First RTL realisation of Babel ISA v0.1 against the Sprint-6 memory hierarchy.

## Module map

```
rtl/src/
  babel_pkg.sv       — opcodes, parameters, types
  imem.sv            — instruction memory (I)
  table_rom.sv       — domain table ROM (C)
  scratchpad.sv      — scalar locals + stack (S)
  vbuf.sv            — vector element buffer (V)
  host_if.sv         — host doorbell + buffers (H)
  decoder.sv         — 5-byte instruction decoder
  stack_core.sv      — scalar execution unit (subset)
  vector_unit.sv     — batch lookup / has_key
  babel_core.sv      — top-level integration
rtl/tb/
  tb_babel_core.sv   — simulation testbench
```

## Opcode subset in RTL

LOAD_CONST, LOAD_LOCAL, STORE_LOCAL, POP, ADD, JUMP, JUMP_IF_FALSE,
RETURN, VLK, VHK, VSCAN.  Others decode as illegal.

## Parameters

IMEM 8KB, scratch 256 words, VBUF 1024 elems, table 64 entries, DATA_W 32.

## Simulation

```bash
iverilog -g2012 -o sim rtl/src/*.sv rtl/tb/tb_babel_core.sv && vvp sim
```

## Out of scope

Full ISA, closures, SHA-256, bus fabric, FPGA pin maps (Sprint 8).
