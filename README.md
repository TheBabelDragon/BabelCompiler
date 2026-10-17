# BabelForge

Experimental compiler / runtime / accelerator stack.

**Workloads:** Ultimate Angelic Cipher · ROT13  
**Path:** oracle → IR → VM → vector → ISA → RTL → FPGA → ASIC  
**Crypto:** iterative SHA-256 HW (FIPS 180-4 model verified)

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

## RIBBIT (transformation contracts)

Oracle operations carry explicit contracts: declared claims vs verified results,
information-loss flags, and composition rules. Canonical receipts are versioned
and deterministic. See [spec/ribbit.md](spec/ribbit.md).

```bash
PYTHONPATH=. python3 -m unittest tests.test_ribbit_contracts -v
```

GoblinMode is the adversarial lab for these properties; it is not a patch to
this repository.

## License

MIT
