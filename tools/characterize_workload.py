#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Characterize the Ultimate Angelic Cipher (and optional ROT13) workload
under the instrumented BabelForge VM.

Produces deterministic JSON profiling reports under profiles/.

Usage:
  PYTHONPATH=. python3 tools/characterize_workload.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from babel.compiler import Compiler
from babel.profile import ProfileCollector, merge_reports
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.programs.rot13_ir import build_rot13_program
from babel.vm import VM

# Representative inputs: short / medium / long
SHORT = "hi"
MEDIUM = "Hello, World! CH SH TH TS X"
LONG = ("The quick brown fox jumps over the lazy dog. " * 8).strip()

INPUTS = {
    "short": SHORT,
    "medium": MEDIUM,
    "long": LONG,
}


def characterize_cipher() -> dict:
    prog = build_angelic_cipher_program()
    codes = Compiler().compile_program(prog)
    reports = []

    for label, text in INPUTS.items():
        collector = ProfileCollector()
        vm = VM(codes, profile=collector)

        # Full pipeline: transliterate → encode → decode → checksum(heb)
        heb = vm.call("transliterate", text)
        enc = vm.call("encode", heb)
        dec = vm.call("decode", enc)
        assert dec == heb, f"decode mismatch for {label}"
        _ = vm.call("checksum", heb)

        report = collector.to_report(
            workload="angelic_cipher",
            workload_inputs=[f"{label}:{text[:40]}..." if len(text) > 40 else f"{label}:{text}"],
            vm_config={"profiling": True, "input_size": label},
            notes=f"pipeline transliterate+encode+decode+checksum; input={label}",
        )
        reports.append(report)

        out_path = _REPO / "profiles" / f"angelic_cipher_{label}.json"
        out_path.write_text(
            collector.to_json(
                workload="angelic_cipher",
                workload_inputs=[f"{label}:{text[:40]}..." if len(text) > 40 else f"{label}:{text}"],
                vm_config={"profiling": True, "input_size": label},
                notes=f"pipeline transliterate+encode+decode+checksum; input={label}",
            ),
            encoding="utf-8",
        )
        print(f"wrote {out_path.relative_to(_REPO)} total_opcodes={report['dynamic']['total_opcodes']}")

    merged = merge_reports(reports)
    merged["notes"] = "merged short+medium+long angelic_cipher pipelines"
    merged_path = _REPO / "profiles" / "angelic_cipher_merged.json"
    merged_path.write_text(
        json.dumps(merged, sort_keys=True, indent=2, separators=(",", ": "), ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {merged_path.relative_to(_REPO)}")
    return merged


def characterize_rot13() -> dict:
    prog = build_rot13_program()
    codes = Compiler().compile_program(prog)
    collector = ProfileCollector()
    vm = VM(codes, profile=collector)
    for label, text in INPUTS.items():
        _ = vm.call("rot13", text)
    report_json = collector.to_json(
        workload="rot13",
        workload_inputs=[f"{k}:{v[:40]}..." if len(v) > 40 else f"{k}:{v}" for k, v in INPUTS.items()],
        vm_config={"profiling": True},
        notes="rot13 on short+medium+long",
    )
    out_path = _REPO / "profiles" / "rot13.json"
    out_path.write_text(report_json, encoding="utf-8")
    print(f"wrote {out_path.relative_to(_REPO)}")
    return collector.to_report(
        workload="rot13",
        workload_inputs=list(INPUTS.keys()),
        vm_config={"profiling": True},
    )


def main() -> None:
    print("=== Angelic Cipher characterization ===")
    characterize_cipher()
    print("=== ROT13 characterization ===")
    characterize_rot13()
    print("done")


if __name__ == "__main__":
    main()
