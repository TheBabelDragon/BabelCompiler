# OpenLane design: babel_core

```bash
cp ../../rtl/src/*.sv src/
# flow.tcl -design $(pwd)   # with OPENLANE_ROOT + PDK set
```

CLOCK_PERIOD 20 ns (50 MHz). Replace behavioural SRAMs with PDK macros before tape-in.
