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
from babel.ir import (
    BOOL,
    INT,
    STRING,
    Add,
    Const,
    Fold,
    FunctionDef,
    HasKey,
    If,
    Lambda,
    ListType,
    Lookup,
    MapLit,
    MapSeq,
    MapType,
    Program,
    SHA256,
    Var,
)
from babel.profile import PROFILE_SCHEMA_VERSION, ProfileCollector, merge_reports
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.programs.rot13_ir import build_rot13_program, rot13_reference
from babel.vm import VM
from reference.angelic_cipher import get_default_cipher

_SHORT = "hi"
_MEDIUM = "Hello, World! CH SH TH TS X"
_LONG = ("The quick brown fox jumps over the lazy dog. " * 8).strip()
_INPUTS = {"short": _SHORT, "medium": _MEDIUM, "long": _LONG}


def _micro_program() -> dict:
    """Compile a small IR suite for exact-value profiling tests."""
    fns = [
        FunctionDef(
            name="sum_fold",
            params=[("xs", ListType(INT))],
            return_type=INT,
            body=Fold(
                Var("xs"),
                Const(0, INT),
                Lambda(["acc", "x"], Add(Var("acc"), Var("x"))),
            ),
        ),
        FunctionDef(
            name="map_ids",
            params=[("xs", ListType(INT))],
            return_type=ListType(INT),
            body=MapSeq(Var("xs"), Lambda(["x"], Add(Var("x"), Const(1, INT)))),
        ),
        FunctionDef(
            name="lookup_test",
            params=[("k", STRING)],
            return_type=STRING,
            body=Lookup(
                MapLit(
                    [
                        (Const("a", STRING), Const("A", STRING)),
                        (Const("b", STRING), Const("B", STRING)),
                    ]
                ),
                Var("k"),
                Const("?", STRING),
            ),
        ),
        FunctionDef(
            name="has_test",
            params=[("k", STRING)],
            return_type=BOOL,
            body=HasKey(
                MapLit([(Const("a", STRING), Const("A", STRING))]),
                Var("k"),
            ),
        ),
        FunctionDef(
            name="chk",
            params=[("s", STRING)],
            return_type=STRING,
            body=SHA256(Var("s")),
        ),
        FunctionDef(
            name="branchy",
            params=[("b", BOOL)],
            return_type=INT,
            body=If(Var("b"), Const(1, INT), Const(0, INT)),
        ),
        FunctionDef(
            name="do_map",
            params=[("xs", ListType(INT)), ("fn", STRING)],
            return_type=ListType(INT),
            body=MapSeq(Var("xs"), Var("fn")),
        ),
        FunctionDef(
            name="do_fold",
            params=[("xs", ListType(INT)), ("fn", STRING)],
            return_type=INT,
            body=Fold(Var("xs"), Const(0, INT), Var("fn")),
        ),
        FunctionDef(
            name="do_lookup",
            params=[("m", MapType(STRING, STRING)), ("k", STRING)],
            return_type=STRING,
            body=Lookup(Var("m"), Var("k"), Const("?", STRING)),
        ),
    ]
    return Compiler().compile_program(Program(functions=fns, entry="sum_fold"))


def _cipher_pipeline_json(codes, label: str, text: str) -> str:
    pc = ProfileCollector()
    vm = VM(codes, profile=pc)
    heb = vm.call("transliterate", text)
    enc = vm.call("encode", heb)
    assert vm.call("decode", enc) == heb
    vm.call("checksum", heb)
    return pc.to_json(
        workload="angelic_cipher",
        workload_inputs=[
            f"{label}:{text[:40]}..." if len(text) > 40 else f"{label}:{text}"
        ],
        vm_config={"profiling": True, "input_size": label},
        notes=f"pipeline transliterate+encode+decode+checksum; input={label}",
    )


def _rot13_json(codes) -> str:
    pc = ProfileCollector()
    vm = VM(codes, profile=pc)
    for t in _INPUTS.values():
        vm.call("rot13", t)
    return pc.to_json(
        workload="rot13",
        workload_inputs=[
            f"{k}:{v[:40]}..." if len(v) > 40 else f"{k}:{v}" for k, v in _INPUTS.items()
        ],
        vm_config={"profiling": True},
        notes="rot13 on short+medium+long",
    )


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

    def test_disabled_does_not_mutate_collector(self):
        """profile=False must not touch any collector (none is attached)."""
        vm = VM(self.codes, profile=False)
        self.assertIsNone(vm.profile)
        vm.call("transliterate", "hello")
        vm.call("checksum", "x")
        self.assertIsNone(vm.profile)


class TestProfilingCorrectness(unittest.TestCase):
    """Exact-value counter checks against known micro-workloads."""

    @classmethod
    def setUpClass(cls):
        cls.codes = _micro_program()
        cls.cipher_codes = Compiler().compile_program(build_angelic_cipher_program())

    def test_opcode_counted_once_per_execution(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        vm.call("chk", "ab")
        self.assertEqual(pc.opcode_counts["SHA256"], 1)
        self.assertEqual(pc.sha256_count, 1)
        total = sum(pc.opcode_counts.values())
        self.assertEqual(
            total, json.loads(pc.to_json(workload="t"))["dynamic"]["total_opcodes"]
        )

    def test_map_seq_iterations_exact(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        self.assertEqual(vm.call("map_ids", []), [])
        self.assertEqual(pc.map_seq_iterations, 0)
        self.assertEqual(pc.seq_lengths[0], 1)
        self.assertEqual(pc.opcode_counts.get("MAP_SEQ", 0), 1)

        pc.reset()
        self.assertEqual(vm.call("map_ids", [10, 20, 30]), [11, 21, 31])
        self.assertEqual(pc.map_seq_iterations, 3)
        self.assertEqual(pc.seq_lengths[3], 1)

    def test_fold_iterations_exact(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        self.assertEqual(vm.call("sum_fold", []), 0)
        self.assertEqual(pc.fold_iterations, 0)
        self.assertEqual(pc.seq_lengths[0], 1)
        self.assertEqual(pc.opcode_counts.get("FOLD", 0), 1)

        pc.reset()
        self.assertEqual(vm.call("sum_fold", [1, 2, 3, 4]), 10)
        self.assertEqual(pc.fold_iterations, 4)
        self.assertEqual(pc.seq_lengths[4], 1)

    def test_lookup_and_has_key_exact(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        self.assertEqual(vm.call("lookup_test", "a"), "A")
        self.assertEqual(pc.map_lookup_count, 1)
        self.assertEqual(pc.map_sizes_observed[2], 1)
        self.assertEqual(pc.opcode_counts.get("LOOKUP", 0), 1)

        pc.reset()
        self.assertIs(vm.call("has_test", "z"), False)
        self.assertEqual(pc.map_lookup_count, 1)
        self.assertEqual(pc.map_sizes_observed[1], 1)
        self.assertEqual(pc.opcode_counts.get("HAS_KEY", 0), 1)

        pc.reset()
        self.assertIs(vm.call("has_test", "a"), True)
        self.assertEqual(pc.map_lookup_count, 1)

    def test_sha256_input_size_utf8_bytes(self):
        """SHA256 input size is UTF-8 byte length, not Python character count."""
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        vm.call("chk", "ab")
        self.assertEqual(pc.sha256_count, 1)
        self.assertEqual(pc.sha256_input_sizes[2], 1)

        pc.reset()
        s = "ש"
        self.assertEqual(len(s), 1)
        self.assertEqual(len(s.encode("utf-8")), 2)
        digest = vm.call("chk", s)
        self.assertEqual(len(digest), 64)
        self.assertEqual(pc.sha256_count, 1)
        self.assertEqual(pc.sha256_input_sizes[2], 1)
        self.assertNotIn(1, pc.sha256_input_sizes)

        pc.reset()
        vm.call("chk", "")
        self.assertEqual(pc.sha256_input_sizes[0], 1)

    def test_branch_outcomes_exact(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        self.assertEqual(vm.call("branchy", True), 1)
        self.assertEqual(vm.call("branchy", False), 0)
        self.assertEqual(pc.branch_taken, 1)
        self.assertEqual(pc.branch_not_taken, 1)
        jump_ops = pc.opcode_counts.get("JUMP_IF_FALSE", 0) + pc.opcode_counts.get(
            "JUMP_IF_TRUE", 0
        )
        self.assertEqual(pc.branch_taken + pc.branch_not_taken, jump_ops)

    def test_empty_input_checksum(self):
        pc = ProfileCollector()
        vm = VM(self.cipher_codes, profile=pc)
        digest = vm.call("checksum", "")
        self.assertEqual(len(digest), 64)
        self.assertEqual(pc.sha256_count, 1)
        self.assertEqual(pc.sha256_input_sizes[0], 1)

    def test_reset_clears_all_counters(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        vm.call("sum_fold", [1, 2])
        vm.call("chk", "x")
        vm.call("branchy", True)
        self.assertGreater(pc.fold_iterations, 0)
        self.assertGreater(pc.sha256_count, 0)
        self.assertGreater(pc.branch_taken + pc.branch_not_taken, 0)
        pc.reset()
        self.assertEqual(pc.sha256_count, 0)
        self.assertEqual(pc.fold_iterations, 0)
        self.assertEqual(pc.map_seq_iterations, 0)
        self.assertEqual(pc.map_lookup_count, 0)
        self.assertEqual(pc.branch_taken, 0)
        self.assertEqual(pc.branch_not_taken, 0)
        self.assertEqual(sum(pc.opcode_counts.values()), 0)
        self.assertEqual(len(pc.entry_calls), 0)

    def test_nested_calls_accumulate(self):
        pc = ProfileCollector()
        vm = VM(self.cipher_codes, profile=pc)
        heb = vm.call("transliterate", "hi")
        vm.call("encode", heb)
        vm.call("checksum", heb)
        self.assertEqual(pc.entry_calls["transliterate"], 1)
        self.assertEqual(pc.entry_calls["encode"], 1)
        self.assertEqual(pc.entry_calls["checksum"], 1)
        self.assertEqual(pc.sha256_count, 1)
        self.assertGreater(pc.map_seq_iterations, 0)

    def test_scan_longest_match_counted(self):
        pc = ProfileCollector()
        vm = VM(self.cipher_codes, profile=pc)
        vm.call("transliterate", "CH")
        self.assertEqual(pc.opcode_counts["SCAN_LONGEST_MATCH"], 1)
        self.assertEqual(pc.opcode_counts["UPPER"], 1)

    def test_encode_map_seq_iterations_match_char_count(self):
        pc = ProfileCollector()
        vm = VM(self.cipher_codes, profile=pc)
        heb = "שלום"
        vm.call("encode", heb)
        self.assertEqual(pc.map_seq_iterations, 4)
        self.assertGreaterEqual(pc.map_lookup_count, 4)

    def test_map_seq_counts_raising_callback_attempts(self):
        """MAP_SEQ iteration counter includes the raising third call."""
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        calls = {"n": 0}

        def raise_on_third(x):
            calls["n"] += 1
            if calls["n"] >= 3:
                raise RuntimeError("map-boom")
            return x + 1

        with self.assertRaises(RuntimeError):
            vm.call("do_map", [1, 2, 3, 4, 5], raise_on_third)
        self.assertEqual(calls["n"], 3)
        self.assertEqual(pc.map_seq_iterations, 3)

    def test_fold_counts_raising_callback_attempts(self):
        """FOLD iteration counter includes the raising third call."""
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        calls = {"n": 0}

        def raise_on_third(acc, x):
            calls["n"] += 1
            if calls["n"] >= 3:
                raise RuntimeError("fold-boom")
            return acc + x

        with self.assertRaises(RuntimeError):
            vm.call("do_fold", [10, 20, 30, 40], raise_on_third)
        self.assertEqual(calls["n"], 3)
        self.assertEqual(pc.fold_iterations, 3)

    def test_map_seq_and_fold_empty_zero_iterations(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        self.assertEqual(vm.call("do_map", [], lambda x: x), [])
        self.assertEqual(pc.map_seq_iterations, 0)
        self.assertEqual(pc.seq_lengths[0], 1)

        pc.reset()
        self.assertEqual(vm.call("do_fold", [], lambda acc, x: acc + x), 0)
        self.assertEqual(pc.fold_iterations, 0)
        self.assertEqual(pc.seq_lengths[0], 1)

    def test_lookup_executes_get_exactly_once(self):
        """Profiling must not introduce a second mapping.get() call."""

        class CountingMap(dict):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.get_calls = 0

            def get(self, key, default=None):
                self.get_calls += 1
                return super().get(key, default)

        mapping = CountingMap(a="A", b="B")
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        self.assertEqual(vm.call("do_lookup", mapping, "a"), "A")
        self.assertEqual(mapping.get_calls, 1)
        self.assertEqual(pc.map_lookup_count, 1)

        mapping_off = CountingMap(a="A", b="B")
        vm_off = VM(self.codes, profile=False)
        self.assertEqual(vm_off.call("do_lookup", mapping_off, "missing"), "?")
        self.assertEqual(mapping_off.get_calls, 1)

    def test_profiling_does_not_change_exception_behavior(self):
        def boom(x):
            raise ValueError("nope")

        vm_on = VM(self.codes, profile=True)
        vm_off = VM(self.codes, profile=False)
        with self.assertRaises(ValueError):
            vm_on.call("do_map", [1], boom)
        with self.assertRaises(ValueError):
            vm_off.call("do_map", [1], boom)

    def test_profiling_does_not_call_user_len(self):
        """Profiling must not invoke user __len__ solely for statistics."""

        class ExplosiveList(list):
            def __len__(self):
                raise RuntimeError("user __len__ must not run for profiling")

        seq = ExplosiveList([1, 2, 3])
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        self.assertEqual(vm.call("do_map", seq, lambda x: x + 1), [2, 3, 4])
        self.assertEqual(pc.map_seq_iterations, 3)
        self.assertEqual(sum(pc.seq_lengths.values()), 0)

        class ExplosiveMap(dict):
            def __len__(self):
                raise RuntimeError("user __len__ must not run for profiling")

        mapping = ExplosiveMap(a="A", b="B")
        pc.reset()
        self.assertEqual(vm.call("do_lookup", mapping, "a"), "A")
        self.assertEqual(pc.map_lookup_count, 1)
        self.assertEqual(sum(pc.map_sizes_observed.values()), 0)

    def test_profiling_safe_len_on_builtins(self):
        """Exact built-in list/dict sizes are still observed."""
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        self.assertEqual(vm.call("do_map", [10, 20], lambda x: x), [10, 20])
        self.assertEqual(pc.map_seq_iterations, 2)
        self.assertEqual(pc.seq_lengths[2], 1)

        pc.reset()
        self.assertEqual(vm.call("do_lookup", {"a": "A"}, "a"), "A")
        self.assertEqual(pc.map_lookup_count, 1)
        self.assertEqual(pc.map_sizes_observed[1], 1)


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

        self.assertEqual(run_once(), run_once())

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

    def test_merge_reports_aggregates(self):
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

    def test_merge_rejects_incompatible_schema(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        vm.call("checksum", "x")
        good = pc.to_report(workload="m")
        bad = dict(good)
        bad["schema_version"] = "0.0.0"
        with self.assertRaises(ValueError) as ctx:
            merge_reports([good, bad])
        self.assertIn("schema_version", str(ctx.exception))

    def test_merge_rejects_incompatible_vm_config(self):
        pc = ProfileCollector()
        vm = VM(self.codes, profile=pc)
        vm.call("checksum", "x")
        a = pc.to_report(workload="m", vm_config={"profiling": True, "mode": "a"})
        b = pc.to_report(workload="m", vm_config={"profiling": True, "mode": "b"})
        with self.assertRaises(ValueError) as ctx:
            merge_reports([a, b])
        self.assertIn("vm_config", str(ctx.exception))

    def test_merge_allows_input_size_label_difference(self):
        """input_size is a per-report label and may differ across sizes."""
        reports = []
        for label, text in (("short", "a"), ("long", "bb")):
            pc = ProfileCollector()
            vm = VM(self.codes, profile=pc)
            vm.call("checksum", text)
            reports.append(
                pc.to_report(
                    workload="m",
                    workload_inputs=[label],
                    vm_config={"profiling": True, "input_size": label},
                )
            )
        merged = merge_reports(reports)
        self.assertEqual(merged["dynamic"]["sha256_count"], 2)


class TestGoldenWorkloadProfiling(unittest.TestCase):
    """Characterise cipher ops + ROT13; byte-for-byte golden regression."""

    @classmethod
    def setUpClass(cls):
        cls.cipher_codes = Compiler().compile_program(build_angelic_cipher_program())
        cls.rot13_codes = Compiler().compile_program(build_rot13_program())

    def test_four_cipher_ops_profiled(self):
        pc = ProfileCollector()
        vm = VM(self.cipher_codes, profile=pc)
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
        pc = ProfileCollector()
        vm = VM(self.rot13_codes, profile=pc)
        out = vm.call("rot13", "Hello")
        self.assertEqual(out, rot13_reference("Hello"))
        d = pc.to_report(workload="rot13")["dynamic"]
        self.assertGreaterEqual(d["opcode_counts"].get("MAP_SEQ", 0), 1)
        self.assertGreaterEqual(d["opcode_counts"].get("LOOKUP", 0), 1)
        self.assertEqual(d["map_seq_iterations"], 5)

    def test_golden_files_byte_identical(self):
        """Regenerating reports must match checked-in profiles/ byte-for-byte."""
        profiles = _REPO_ROOT / "profiles"
        for label, text in _INPUTS.items():
            regenerated = _cipher_pipeline_json(self.cipher_codes, label, text)
            path = profiles / f"angelic_cipher_{label}.json"
            self.assertTrue(path.is_file(), msg=f"missing {path.name}")
            self.assertEqual(
                regenerated,
                path.read_text(encoding="utf-8"),
                msg=f"{path.name} drifted from characterize_workload.py",
            )

        reports = [
            json.loads(_cipher_pipeline_json(self.cipher_codes, label, text))
            for label, text in _INPUTS.items()
        ]
        merged = merge_reports(reports)
        merged["notes"] = "merged short+medium+long angelic_cipher pipelines"
        merged_json = (
            json.dumps(
                merged,
                sort_keys=True,
                indent=2,
                separators=(",", ": "),
                ensure_ascii=False,
            )
            + "\n"
        )
        merged_path = profiles / "angelic_cipher_merged.json"
        self.assertEqual(
            merged_json,
            merged_path.read_text(encoding="utf-8"),
            msg="merged golden drifted",
        )
        for key in (
            "total_opcodes",
            "map_seq_iterations",
            "fold_iterations",
            "sha256_count",
            "map_lookup_count",
            "call_count",
            "make_closure_count",
            "branch_taken",
            "branch_not_taken",
        ):
            expected = sum(r["dynamic"][key] for r in reports)
            self.assertEqual(
                merged["dynamic"][key], expected, msg=f"merge {key}"
            )

        rot = _rot13_json(self.rot13_codes)
        self.assertEqual(
            rot,
            (profiles / "rot13.json").read_text(encoding="utf-8"),
            msg="rot13 golden drifted",
        )

    def test_golden_schema_version(self):
        profiles = _REPO_ROOT / "profiles"
        for name in (
            "angelic_cipher_short.json",
            "angelic_cipher_medium.json",
            "angelic_cipher_long.json",
            "angelic_cipher_merged.json",
            "rot13.json",
        ):
            data = json.loads((profiles / name).read_text(encoding="utf-8"))
            self.assertEqual(data["schema_version"], PROFILE_SCHEMA_VERSION)
            self.assertGreater(data["dynamic"]["total_opcodes"], 0)


class TestReferenceStillMatches(unittest.TestCase):
    def test_vm_still_matches_reference(self):
        ref = get_default_cipher()
        codes = Compiler().compile_program(build_angelic_cipher_program())
        vm = VM(codes, profile=True)
        for src in ["", "A", "CH", "hello", "X", "A1!"]:
            heb = ref.transliterate_english_to_hebrew(src)
            self.assertEqual(vm.call("transliterate", src), heb)
            self.assertEqual(vm.call("encode", heb), ref.encode(heb))
            enc = ref.encode(heb)
            self.assertEqual(vm.call("decode", enc), ref.decode(enc))
            self.assertEqual(vm.call("checksum", heb), ref.checksum(heb))


if __name__ == "__main__":
    unittest.main()
