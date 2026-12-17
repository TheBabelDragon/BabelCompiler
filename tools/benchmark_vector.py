#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sprint 5 timing benchmark: scalar VM vs vector VM.

Separates SCAN, pure-lookup fusion, and end-to-end cipher measurements.
Reports median times and actual fusion/fallback counters.
Does not claim speedups.

Usage:
  PYTHONPATH=. python3 tools/benchmark_vector.py
"""

from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from babel.compiler import Compiler
from babel.ir import (
    STRING,
    Call,
    Const,
    FunctionDef,
    Lambda,
    Let,
    Lookup,
    MapLit,
    MapSeq,
    Program,
    ScanLongestMatch,
    Upper,
    Var,
)
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.programs.rot13_ir import build_rot13_program
from babel.vm import VM
from reference.angelic_cipher import ENGLISH_TO_HEBREW


def _time_call(fn, n_warmup: int = 3, n_runs: int = 15):
    for _ in range(n_warmup):
        fn()
    samples = []
    for _ in range(n_runs):
        t0 = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t0)
    return samples


def _fmt(samples):
    med = statistics.median(samples)
    return f"median={med*1e3:.3f} ms  min={min(samples)*1e3:.3f}  max={max(samples)*1e3:.3f}"


def _report(label, s_samples, v_samples, vv):
    print(f"[{label}]")
    print(f"  scalar  {_fmt(s_samples)}")
    print(f"  vector  {_fmt(v_samples)}")
    print(
        f"  fusion_hits={vv._vector_fusion_hits}  "
        f"fallbacks={vv._vector_fallback_count}"
    )


def bench_scan(label: str, text: str) -> None:
    table_pairs = [(Const(k, STRING), Const(v, STRING)) for k, v in ENGLISH_TO_HEBREW.items()]
    prog = Program(
        functions=[
            FunctionDef(
                name="scan",
                params=[("t", STRING)],
                body=ScanLongestMatch(Upper(Var("t")), MapLit(table_pairs)),
                return_type=STRING,
            )
        ],
        entry="scan",
    )
    codes = Compiler().compile_program(prog)
    vs = VM(codes)
    vv = VM(codes, vector=True)
    s = _time_call(lambda: vs.call("scan", text))
    v = _time_call(lambda: vv.call("scan", text))
    _report(f"scan {label} len={len(text)}", s, v, vv)


def bench_pure_lookup(label: str, text: str) -> None:
    table = {chr(c): chr(c).upper() for c in range(ord("a"), ord("z") + 1)}
    encode_char = Lambda(
        params=["c"],
        body=Lookup(Var("table"), Var("c"), Const("?", STRING)),
    )
    body = Let(
        "table",
        MapLit([(Const(k, STRING), Const(v, STRING)) for k, v in table.items()]),
        Let(
            "chars",
            Call(Var("__chars"), [Var("text")]),
            MapSeq(Var("chars"), encode_char),
        ),
    )
    prog = Program(
        functions=[
            FunctionDef(
                name="map_lookup",
                params=[("text", STRING)],
                body=body,
                return_type=STRING,
            )
        ],
        entry="map_lookup",
    )
    codes = Compiler().compile_program(prog)
    vs = VM(codes)
    vv = VM(codes, vector=True)
    s = _time_call(lambda: vs.call("map_lookup", text))
    v = _time_call(lambda: vv.call("map_lookup", text))
    _report(f"pure-lookup-fusion {label} len={len(text)}", s, v, vv)


def bench_cipher_e2e(label: str, text: str) -> None:
    codes = Compiler().compile_program(build_angelic_cipher_program())
    vs = VM(codes)
    vv = VM(codes, vector=True)

    def pipeline(vm):
        heb = vm.call("transliterate", text)
        enc = vm.call("encode", heb)
        _ = vm.call("decode", enc)
        _ = vm.call("checksum", heb)

    s = _time_call(lambda: pipeline(vs))
    v = _time_call(lambda: pipeline(vv))
    _report(f"cipher-e2e {label} len={len(text)}", s, v, vv)


def bench_rot13(label: str, text: str) -> None:
    codes = Compiler().compile_program(build_rot13_program())
    vs = VM(codes)
    vv = VM(codes, vector=True)
    s = _time_call(lambda: vs.call("rot13", text))
    v = _time_call(lambda: vv.call("rot13", text))
    _report(f"rot13 (no fusion; MapLit-in-lambda) {label} len={len(text)}", s, v, vv)


def main() -> None:
    short = "hi"
    medium = "Hello, World! CH SH TH TS X"
    long = ("The quick brown fox jumps over the lazy dog. " * 20).strip()
    xlong = long * 5

    print("=== Sprint 5 vector backend timing ===")
    print("(pure-Python VectorEngine; measured times only — no speedup claimed)\n")

    print("--- SCAN_LONGEST_MATCH ---")
    for label, text in [("short", short), ("medium", medium), ("long", long), ("xlong", xlong)]:
        bench_scan(label, text)
        print()

    print("--- Pure LOOKUP fusion (MAP_SEQ) ---")
    for label, text in [("short", short), ("medium", medium), ("long", long), ("xlong", xlong)]:
        bench_pure_lookup(label, text)
        print()

    print("--- End-to-end Angelic Cipher ---")
    for label, text in [("short", short), ("medium", medium), ("long", long), ("xlong", xlong)]:
        bench_cipher_e2e(label, text)
        print()

    print("--- ROT13 (expected scalar fallback) ---")
    for label, text in [("short", short), ("medium", medium), ("long", long)]:
        bench_rot13(label, text)
        print()

    print("done")


if __name__ == "__main__":
    main()
