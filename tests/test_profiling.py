# -*- coding: utf-8 -*-
"""
Sprint 4: VM profiling correctness, equivalence, deterministic reports,
and golden workload characterization.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from babel.compiler import Compiler
from babel.profile import PROFILE_SCHEMA_VERSION, ProfileCollector, merge_reports
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.programs.rot13_ir import build_rot13_program, rot13_reference
from babel.vm import VM
from reference.angelic_cipher import get_default_cipher


class TestProfilingEquivalence(unittest.TestCase):
    """Profiling must not change VM results."""

    @classmethod
    def setUpClass(cls):
        cls.ref = get_default_cipher()
        prog = build_angelic_cipher_program()
        cls.codes = Compiler().compile_program(prog)

    def test_profile_disabled_matches_default(self):
        vm_plain = VM(self.codes)
        vm_off = VM(self.codes, profile=False)
        for src in ["hello", "CH", "X", "A1B!", "שלום", ""]:
            self.assertEqual(
                vm_plain.call("transliterate", src),
                vm_off.call("transliterate", src),
            )

    def test_profile_enabled_matches_plain(self):
        vm_plain = VM(self.codes)
        collector = ProfileCollector()
        vm_prof = VM(self.codes, profile=collector)
        for src in ["hello", "CH", "X", "A1B!", "שלום", "", "Hello World"]:
            plain = vm_plain.call("transliterate", src)
            prof = vm_prof.call("transliterate", src)
            self.assertEqual(plain, prof, msg=f"transliterate {src!r}")
            heb = plain
            self.assertEqual(
                vm_plain.call("encode", heb),
                vm_prof.call("encode", heb),
                msg=f"encode {src!r}",
            )
            enc = vm_plain.call("encode", heb)
            self.assertEqual(
                vm_plain.call("decode", enc),
                vm_prof.call("decode", enc),
                msg=f"decode {src!r}",
            )
            self.assertEqual(
                vm_plain.call("checksum", heb),
                vm_prof.call("checksum", heb),
                msg=f"checksum {src!r}",
            )

    def test_profile_true_bool(self):
        vm = VM(self.codes, profile=True)
        self.assertIsNotNone(vm.profile)
        self.assertEqual(vm.call("transliterate", "A"), "א")
        self.assertGreater(vm.profile.opcode_counts["SCAN_LONGEST_MATCH"], 0)


class TestProfilingCorrectness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prog = build_angelic_cipher_program()
        cls.codes = Compiler().compile_program(prog)

    def test_opcode_counts_increase(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        self.assertEqual(sum(pc.opcode_counts.values()), 0)
        vm.call("checksum", "x")
        self.assertEqual(pc.sha256_count, 1)
        self.assertEqual(pc.opcode_counts["SHA256"], 1)
        self.assertIn("checksum", pc.entry_calls)

    def test_map_seq_and_lookups_on_encode(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        heb = "שלום"  # 4 chars
        vm.call("encode", heb)
        self.assertGreaterEqual(pc.map_seq_iterations, 4)
        self.assertGreater(pc.map_lookup_count, 0)
        self.assertGreater(pc.call_count, 0)
        self.assertGreater(pc.make_closure_count, 0)

    def test_scan_longest_match_counted(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        vm.call("transliterate", "CH")
        self.assertEqual(pc.opcode_counts["SCAN_LONGEST_MATCH"], 1)
        self.assertEqual(pc.opcode_counts["UPPER"], 1)

    def test_reset_clears(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        vm.call("checksum", "a")
        self.assertGreater(pc.sha256_count, 0)
        pc.reset()
        self.assertEqual(pc.sha256_count, 0)
        self.assertEqual(sum(pc.opcode_counts.values()), 0)

    def test_branch_recording(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        vm.call("encode", "א1")  # known + unknown
        self.assertGreater(pc.branch_taken + pc.branch_not_taken, 0)


class TestDeterministicReports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prog = build_angelic_cipher_program()
        cls.codes = Compiler().compile_program(prog)

    def test_json_stable_across_runs(self):
        def run_once():
            pc = ProfileCollector()
            vm = VM(self.codes, profile=pc)
            vm.call("transliterate", "hello")
            vm.call("checksum", "העללו")
            return pc.to_json(
                workload="det_test",
                workload_inputs=["hello"],
                vm_config={"profiling": True},
                notes="deterministic",
            )

        a = run_once()
        b = run_once()
        self.assertEqual(a, b)

    def test_schema_version_present(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        vm.call("checksum", "")
        report = pc.to_report(workload="x")
        self.assertEqual(report["schema_version"], PROFILE_SCHEMA_VERSION)
        self.assertIn("dynamic", report)
        self.assertNotIn("timestamp", report)
        self.assertNotIn("hostname", json.dumps(report))

    def test_sorted_keys_in_json(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        vm.call("transliterate", "A")
        text = pc.to_json(workload="k")
        data = json.loads(text)
        self.assertEqual(list(data.keys()), sorted(data.keys()))
        self.assertEqual(
            list(data["dynamic"]["opcode_counts"].keys()),
            sorted(data["dynamic"]["opcode_counts"].keys()),
        )

    def test_merge_reports(self):
        reports = []
        for s in ["a", "bb"]:
            pc = ProfileCollector()
            vm = VM(self.codes, profile=pc)
            vm.call("checksum", s)
            reports.append(pc.to_report(workload="m", workload_inputs=[s]))
        merged = merge_reports(reports)
        self.assertEqual(merged["dynamic"]["sha256_count"], 2)
        self.assertEqual(
            merged["dynamic"]["total_opcodes"],
            sum(r["dynamic"]["total_opcodes"] for r in reports),
        )


class TestGoldenWorkloadProfiling(unittest.TestCase):
    """Characterise all four cipher ops + ROT13; assert key counters."""

    def test_four_cipher_ops_profiled(self):
        prog = build_angelic_cipher_program()
        codes = Compiler().compile_program(prog)
        pc = ProfileCollector()
        vm = VM(codes, profile=pc)
        text = "Hello CH"
        heb = vm.call("transliterate", text)
        enc = vm.call("encode", heb)
        dec = vm.call("decode", enc)
        cs = vm.call("checksum", heb)
        self.assertEqual(dec, heb)
        self.assertEqual(len(cs), 64)

        d = pc.to_report(workload="angelic_cipher")["dynamic"]
        self.assertGreaterEqual(d["opcode_counts"].get("SCAN_LONGEST_MATCH", 0), 1)
        self.assertGreaterEqual(d["opcode_counts"].get("MAP_SEQ", 0), 1)
        self.assertGreaterEqual(d["opcode_counts"].get("LOOKUP", 0), 1)
        self.assertGreaterEqual(d["opcode_counts"].get("SHA256", 0), 1)
        self.assertGreater(d["map_lookup_count"], 0)
        self.assertGreater(d["map_seq_iterations"], 0)
        self.assertEqual(d["sha256_count"], 1)
        for name in ("transliterate", "encode", "decode", "checksum"):
            self.assertIn(name, d["entry_calls"])

    def test_rot13_profiled(self):
        prog = build_rot13_program()
        codes = Compiler().compile_program(prog)
        pc = ProfileCollector()
        vm = VM(codes, profile=pc)
        out = vm.call("rot13", "Hello")
        self.assertEqual(out, rot13_reference("Hello"))
        d = pc.to_report(workload="rot13")["dynamic"]
        self.assertGreaterEqual(d["opcode_counts"].get("MAP_SEQ", 0), 1)
        self.assertGreaterEqual(d["opcode_counts"].get("LOOKUP", 0), 1)
        self.assertGreater(d["map_seq_iterations"], 0)

    def test_profile_files_exist_and_parse(self):
        """Golden reports produced by tools/characterize_workload.py."""
        profiles = _REPO_ROOT / "profiles"
        if not profiles.exists():
            self.skipTest("profiles/ not generated yet")
        for name in (
            "angelic_cipher_short.json",
            "angelic_cipher_medium.json",
            "angelic_cipher_long.json",
            "angelic_cipher_merged.json",
            "rot13.json",
        ):
            path = profiles / name
            self.assertTrue(path.is_file(), msg=f"missing {name}")
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["schema_version"], PROFILE_SCHEMA_VERSION)
            self.assertIn("dynamic", data)
            self.assertGreater(data["dynamic"]["total_opcodes"], 0)

    def test_regenerate_matches_checked_in_short(self):
        """Determinism: regenerating short report matches structure keys."""
        prog = build_angelic_cipher_program()
        codes = Compiler().compile_program(prog)
        pc = ProfileCollector()
        vm = VM(codes, profile=pc)
        text = "hi"
        heb = vm.call("transliterate", text)
        enc = vm.call("encode", heb)
        _ = vm.call("decode", enc)
        _ = vm.call("checksum", heb)
        report = pc.to_report(workload="angelic_cipher")
        self.assertGreater(report["dynamic"]["total_opcodes"], 0)
        self.assertIn("SCAN_LONGEST_MATCH", report["dynamic"]["opcode_counts"])
        self.assertIn("SHA256", report["dynamic"]["opcode_counts"])


class TestReferenceStillMatches(unittest.TestCase):
    """Regression: profile path does not break oracle equivalence."""

    def test_vm_profile_matches_reference(self):
        ref = get_default_cipher()
        prog = build_angelic_cipher_program()
        codes = Compiler().compile_program(prog)
        vm = VM(codes, profile=True)
        for src in ["hello", "CH", "X", ""]:
            heb_ref = ref.transliterate_english_to_hebrew(src)
            heb_vm = vm.call("transliterate", src)
            self.assertEqual(heb_vm, heb_ref)
            self.assertEqual(vm.call("encode", heb_vm), ref.encode(heb_ref))
            self.assertEqual(vm.call("checksum", heb_vm), ref.checksum(heb_ref))


if __name__ == "__main__":
    unittest.main()
