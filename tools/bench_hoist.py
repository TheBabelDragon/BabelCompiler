# -*- coding: utf-8 -*-
"""
Reproducible micro-benchmark for Sprint 5 MapLit hoisting.

Timing is wall-clock and intentionally *not* written into golden profiling
JSON files.  Run::

    PYTHONPATH=. python3 tools/bench_hoist.py
"""

from __future__ import annotations

import statistics
import time
from typing import Callable, List

from babel.compiler import Compiler
from babel.programs.rot13_ir import build_rot13_program, rot13_reference
from babel.vm import VM


def _time_call(fn: Callable[[], None], repeats: int = 7, loops: int = 200) -> List[float]:
    samples: List[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        for _ in range(loops):
            fn()
        samples.append(time.perf_counter() - t0)
    return samples


def main() -> None:
    text = ("The quick brown fox jumps over the lazy dog. " * 4).strip()
    assert rot13_reference(text)

    codes_off = Compiler(optimize=False).compile_program(build_rot13_program())
    codes_on = Compiler(optimize=True).compile_program(build_rot13_program())
    vm_off = VM(codes_off)
    vm_on = VM(codes_on)

    out_off = vm_off.call("rot13", text)
    out_on = vm_on.call("rot13", text)
    assert out_off == out_on == rot13_reference(text)

    samples_off = _time_call(lambda: vm_off.call("rot13", text))
    samples_on = _time_call(lambda: vm_on.call("rot13", text))

    med_off = statistics.median(samples_off)
    med_on = statistics.median(samples_on)
    speedup = med_off / med_on if med_on > 0 else float("inf")

    print("=== Sprint 5 MapLit hoist benchmark (ROT13) ===")
    print(f"input_chars={len(text)}  repeats=7  loops=200")
    print(f"unoptimized median_s={med_off:.6f}  samples={samples_off}")
    print(f"optimized   median_s={med_on:.6f}  samples={samples_on}")
    print(f"speedup_x={speedup:.3f}  (higher is better; wall-clock only)")
    print("note: timings are environment-dependent; use opcode profiles for CI.")


if __name__ == "__main__":
    main()
