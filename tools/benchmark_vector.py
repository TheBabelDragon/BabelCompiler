#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sprint 5 timing benchmark: scalar VM vs vector VM.

Wall-clock only — not part of the deterministic profiling JSON.
Reports measured times honestly; does not claim speedups.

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
    Var,
)
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.programs.rot13_ir import build_rot13_program
from babel.vm import VM


def _time_call(fn, n_warmup: int = 3, n_runs: int = 15) -> list[float]:
    for _ in range(n_warmup):
        fn()
    samples = []
    for _ in range(n_runs):
        t0 = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t0)
    return samples


def _fmt(samples: list[float]) -> str:
    med = statistics.median(samples)
    return f"median={med*1e3:.3f} ms  min={min(samples)*1e3:.3f}  max={max(samples)*1e3:.3f}"


def bench_cipher(label: str, text: str) -> None:
    codes = Compiler().compile_program(build_angelic_cipher_program())
    vs = VM(codes)
    vv = VM(codes, vector=True)

    def scalar_pipeline():
        heb = vs.call("transliterate", text)
        enc = vs.call("encode", heb)
        _ = vs.call("decode", enc)
        _ = vs.call("checksum", heb)

    def vector_pipeline():
        heb = vv.call("transliterate", text)
        enc = vv.call("encode", heb)
        _ = vv.call("decode", enc)
        _ = vv.call("checksum", heb)

    s = _time_call(scalar_pipeline)
    v = _time_call(vector_pipeline)
    print(f"[cipher {label} len={len(text)}]")
    print(f"  scalar  {_fmt(s)}")
    print(f"  vector  {_fmt(v)}")
    print(f"  fusion_hits={vv._vector_fusion_hits}  fallbacks={vv._vector_fallback_count}")


def bench_rot13(label: str, text: str) -> None:
    codes = Compiler().compile_program(build_rot13_program())
    vs = VM(codes)
    vv = VM(codes, vector=True)
    s = _time_call(lambda: vs.call("rot13", text))
    v = _time_call(lambda: vv.call("rot13", text))
    print(f"[rot13 {label} len={len(text)}]")
    print(f"  scalar  {_fmt(s)}")
    print(f"  vector  {_fmt(v)}")
    print(f"  fusion_hits={vv._vector_fusion_hits}  fallbacks={vv._vector_fallback_count}")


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
    print(f"[pure-lookup {label} len={len(text)}]")
    print(f"  scalar  {_fmt(s)}")
    print(f"  vector  {_fmt(v)}")
    print(f"  fusion_hits={vv._vector_fusion_hits}  fallbacks={vv._vector_fallback_count}")


def main() -> None:
    short = "hi"
    medium = "Hello, World! CH SH TH TS X"
    long = ("The quick brown fox jumps over the lazy dog. " * 20).strip()
    xlong = long * 5

    print("=== Sprint 5 vector backend timing ===")
    print("(pure-Python VectorEngine; no speedup claimed without evidence)\n")

    for label, text in [("short", short), ("medium", medium), ("long", long), ("xlong", xlong)]:
        bench_cipher(label, text)
        print()

    for label, text in [("short", short), ("medium", medium), ("long", long), ("xlong", xlong)]:
        bench_rot13(label, text)
        print()

    for label, text in [("short", short), ("medium", medium), ("long", long), ("xlong", xlong)]:
        bench_pure_lookup(label, text)
        print()

    print("done")


if __name__ == "__main__":
    main()
