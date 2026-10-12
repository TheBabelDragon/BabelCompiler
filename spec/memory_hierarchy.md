# Memory Hierarchy — Sprint 6

Defines the address spaces and data motion for a BabelForge
implementation of the frozen ISA (v0.1), sized against the Angelic
Cipher workload.

---

## 1. Workload observations

| Resource | Cipher footprint | Implication |
|----------|------------------|-------------|
| Program binary (BBLP) | ~4 KB | Fits in on-chip IMEM |
| Domain tables | ~30 + 22 entries | Tiny table ROM |
| Typical text | tens of chars | Vector buffer ≤ 1 KB |
| Stack / frames | shallow | Small scratchpad |

**Everything fits on-chip.** No DRAM required for the reference workload.

---

## 2. Address spaces

| Space | Name | Access | Contents |
|-------|------|--------|----------|
| **I** | Instruction | Fetch | BBL0/BBLP binary |
| **C** | Constant / table ROM | Read-only | Const pools + domain tables |
| **S** | Scalar scratchpad | R/W | Locals + operand stack |
| **V** | Vector buffer | R/W | Batch keys / masks / values |
| **H** | Host I/O | DMA / MMIO | Input text, output results |

---

## 3. Sizing (cipher-class SoC)

| Block | Capacity |
|-------|----------|
| IMEM | 8 KB |
| Table ROM | 4 KB |
| Scalar scratchpad | 2 KB |
| Vector buffer | 16 KB |
| Host buffers | 4 KB in / 8 KB out |
| **Total on-chip** | **~42 KB** |

---

## 4. Data motion (encode hot path)

```
H:text → V:KEYS → VHK → V:MASK
                  VLK → V:VALS
                  pack triples → H:out
```

---

## 5. Software model

`babel/memory.py` — `MemorySystem` with the five spaces.  Structural
contract for Sprint 7 SystemVerilog SRAM ports.

---

## 6. Out of scope

Caches, MMU, multi-core coherence, full DMA engine, ECC.
