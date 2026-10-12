# FPGA Bring-up — Sprint 8

Map the Sprint-7 SystemVerilog core onto Lattice iCE40 UP5K (iCEBreaker).

## Host protocol (UART 115200 8N1)

| Cmd | Format | Meaning |
|-----|--------|--------|
| 0x01 | len_u16 + data | Write IMEM |
| 0x02 | idx, key, value_u32 | Table entry |
| 0x03 | idx, value_u32 | Const pool |
| 0x04 | — | START |
| 0x05 | — | Status+result (5-byte reply) |
| 0x06 | addr_u16, value_u32 | VBUF write |

## Build

```bash
cd fpga/ice40 && make && make prog
PYTHONPATH=../.. python3 ../host/loader.py /dev/ttyUSB1 --program --tables --run
```

## Checklist

1. Synthesize / P&R
2. Program bitstream
3. Load BBLP via loader
4. Smoke / cipher path matches software oracle
