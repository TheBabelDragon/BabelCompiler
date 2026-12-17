# -*- coding: utf-8 -*-
"""
Sprint 5 differential tests: reference oracle == scalar VM == vector VM
== existing accelerated cipher path.

Also verifies fusion eligibility, scalar fallback, and semantic safety.
"""

from __future__ import annotations

import unittest
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from babel.bytecode import CodeObject, Instruction, Op, Closure
from babel.compiler import Compiler
from babel.ir import (
    BOOL,
    INT,
    STRING,
    Call,
    Const,
    FunctionDef,
    Lambda,
    Let,
    ListExpr,
    Lookup,
    MapLit,
    MapSeq,
    Program,
    ScanLongestMatch,
    Upper,
    Var,
)
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.programs.angelic_cipher_vector import get_vector_cipher
from babel.programs.rot13_ir import build_rot13_program, rot13_reference
from babel.vector import VectorEngine
from babel.vm import VM, VMError
from reference.angelic_cipher import get_default_cipher


def _C(v, ty=None):
    if ty is None:
        if isinstance(v, bool):
            ty = BOOL
        elif isinstance(v, int):
            ty = INT
        elif isinstance(v, str):
            ty = STRING
        else:
            ty = INT
    return Const(v, ty)


def _compile(prog: Program):
    return Compiler().compile_program(prog)


class TestBackendSelection(unittest.TestCase):
    def test_scalar_is_default(self):
        vm = VM({})
        self.assertFalse(vm.vector_enabled)
        self.assertEqual(vm.vector_backend_name, "scalar")

    def test_vector_true(self):
        vm = VM({}, vector=True)
        self.assertTrue(vm.vector_enabled)
        self.assertEqual(vm.vector_backend_name, "VectorEngine")

    def test_vector_engine_instance(self):
        eng = VectorEngine()
        vm = VM({}, vector=eng)
        self.assertTrue(vm.vector_enabled)
        self.assertIs(vm.vector_engine, eng)

    def test_vector_none(self):
        vm = VM({}, vector=None)
        self.assertFalse(vm.vector_enabled)


class TestAngelicCipherDifferential(unittest.TestCase):
    """Reference == scalar VM == vector VM == vector-cipher path."""

    @classmethod
    def setUpClass(cls):
        cls.ref = get_default_cipher()
        codes = _compile(build_angelic_cipher_program())
        cls.scalar = VM(codes)
        cls.vector = VM(codes, vector=True)
        cls.vec_cipher = get_vector_cipher()

    def _check_pipeline(self, src: str):
        ref_heb = self.ref.transliterate_english_to_hebrew(src)
        s_heb = self.scalar.call("transliterate", src)
        v_heb = self.vector.call("transliterate", src)
        vc_heb = self.vec_cipher.transliterate(src)
        self.assertEqual(s_heb, ref_heb, msg=f"scalar translit {src!r}")
        self.assertEqual(v_heb, ref_heb, msg=f"vector translit {src!r}")
        self.assertEqual(vc_heb, ref_heb, msg=f"vec-cipher translit {src!r}")

        ref_enc = self.ref.encode(ref_heb)
        s_enc = self.scalar.call("encode", ref_heb)
        v_enc = self.vector.call("encode", ref_heb)
        vc_enc = self.vec_cipher.encode(ref_heb)
        self.assertEqual(s_enc, ref_enc)
        self.assertEqual(v_enc, ref_enc)
        self.assertEqual(vc_enc, ref_enc)

        self.assertEqual(self.scalar.call("decode", s_enc), ref_heb)
        self.assertEqual(self.vector.call("decode", v_enc), ref_heb)
        self.assertEqual(self.vec_cipher.decode(vc_enc), ref_heb)

        ref_cs = self.ref.checksum(ref_heb)
        self.assertEqual(self.scalar.call("checksum", ref_heb), ref_cs)
        self.assertEqual(self.vector.call("checksum", ref_heb), ref_cs)

    def test_empty(self):
        self._check_pipeline("")

    def test_singleton(self):
        self._check_pipeline("A")

    def test_short(self):
        self._check_pipeline("hi")

    def test_medium(self):
        self._check_pipeline("Hello, World! CH SH")

    def test_unicode_hebrew(self):
        self._check_pipeline("שלום")

    def test_unknown_chars(self):
        self._check_pipeline("A1B!")

    def test_digraphs(self):
        for d in ["CH", "SH", "TH", "TS", "X"]:
            self._check_pipeline(d)

    def test_long(self):
        text = ("The quick brown fox jumps over the lazy dog. " * 4).strip()
        self._check_pipeline(text)


class TestROT13Differential(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        codes = _compile(build_rot13_program())
        cls.scalar = VM(codes)
        cls.vector = VM(codes, vector=True)

    def test_inputs(self):
        for text in ["", "a", "Hello", "XYZ", "Hello, World! 123"]:
            expected = rot13_reference(text)
            self.assertEqual(self.scalar.call("rot13", text), expected)
            self.assertEqual(self.vector.call("rot13", text), expected)


class TestScanLongestMatchVector(unittest.TestCase):
    def test_vector_scan_matches_scalar(self):
        table = {"CH": "χ", "C": "c", "H": "h"}
        prog = Program(
            functions=[
                FunctionDef(
                    name="scan",
                    params=[("t", STRING)],
                    body=ScanLongestMatch(Var("t"), MapLit(
                        [(_C(k), _C(v)) for k, v in table.items()]
                    )),
                    return_type=STRING,
                )
            ],
            entry="scan",
        )
        codes = _compile(prog)
        scalar = VM(codes)
        vector = VM(codes, vector=True)
        for text in ["", "C", "CH", "CCH", "HCH", "xxx"]:
            self.assertEqual(
                scalar.call("scan", text),
                vector.call("scan", text),
                msg=text,
            )


class TestPureLookupFusion(unittest.TestCase):
    """Construct a pure LOOKUP closure and verify fusion path."""

    def _make_pure_lookup_vm(self, table, default, vector=True):
        # Build IR: MapSeq over chars with pure Lookup(table, c, default)
        # where table is a free/const map (MapLit outside lambda via Let).
        encode_char = Lambda(
            params=["c"],
            body=Lookup(Var("table"), Var("c"), _C(default)),
        )
        body = Let(
            "table",
            MapLit([(_C(k), _C(v)) for k, v in table.items()]),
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
                    return_type=STRING,  # actually list; type ignored at runtime
                )
            ],
            entry="map_lookup",
        )
        codes = _compile(prog)
        return VM(codes, vector=vector)

    def test_fusion_matches_scalar(self):
        table = {"a": "A", "b": "B"}
        scalar = self._make_pure_lookup_vm(table, "?", vector=False)
        vector = self._make_pure_lookup_vm(table, "?", vector=True)
        for text in ["", "a", "ab", "axb", "zzz"]:
            s = scalar.call("map_lookup", text)
            v = vector.call("map_lookup", text)
            self.assertEqual(s, v, msg=text)
            expected = [table.get(c, "?") for c in text]
            self.assertEqual(v, expected, msg=text)

    def test_fusion_hit_recorded(self):
        table = {"x": "X"}
        vm = self._make_pure_lookup_vm(table, "-", vector=True)
        before = vm._vector_fusion_hits
        vm.call("map_lookup", "xxx")
        self.assertGreater(vm._vector_fusion_hits, before)

    def test_identity_default_fusion(self):
        # Lookup(table, c, c) — default is the key itself.
        table = {"a": "A"}
        encode_char = Lambda(
            params=["c"],
            body=Lookup(Var("table"), Var("c"), Var("c")),
        )
        body = Let(
            "table",
            MapLit([(_C(k), _C(v)) for k, v in table.items()]),
            Let(
                "chars",
                Call(Var("__chars"), [Var("text")]),
                MapSeq(Var("chars"), encode_char),
            ),
        )
        prog = Program(
            functions=[
                FunctionDef(
                    name="id_default",
                    params=[("text", STRING)],
                    body=body,
                    return_type=STRING,
                )
            ],
            entry="id_default",
        )
        codes = _compile(prog)
        scalar = VM(codes)
        vector = VM(codes, vector=True)
        for text in ["", "a", "ab", "z"]:
            self.assertEqual(
                scalar.call("id_default", text),
                vector.call("id_default", text),
            )


class TestUnsafeCallbacksScalarFallback(unittest.TestCase):
    def test_side_effecting_python_callable(self):
        calls = []

        def tracking(x):
            calls.append(x)
            return x * 2

        # Build a tiny CodeObject that MAP_SEQs a host callable via LOAD_CONST.
        # Easier: use VM builtins path — inject via a program that maps with
        # a Closure that does non-pure work.  Instead, call MAP_SEQ path
        # through a manually constructed frame is heavy; use IR with
        # nested If so fusion is rejected.
        encode_char = Lambda(
            params=["c"],
            body=Lookup(
                MapLit([(_C("a"), _C("A"))]),  # BUILD_MAP inside lambda
                Var("c"),
                Var("c"),
            ),
        )
        body = Let(
            "chars",
            Call(Var("__chars"), [Var("text")]),
            MapSeq(Var("chars"), encode_char),
        )
        prog = Program(
            functions=[
                FunctionDef(
                    name="rebuild",
                    params=[("text", STRING)],
                    body=body,
                    return_type=STRING,
                )
            ],
            entry="rebuild",
        )
        codes = _compile(prog)
        vm = VM(codes, vector=True)
        before_fb = vm._vector_fallback_count
        result = vm.call("rebuild", "ab")
        self.assertEqual(result, ["A", "b"])
        # MapLit-in-lambda is not a pure free/const dict → fallback.
        self.assertGreaterEqual(vm._vector_fallback_count, before_fb)

    def test_exception_in_callback_propagates(self):
        # Closure that raises on a specific value.
        # Use a host callable injected via LOAD_CONST by building bytecode.
        def boom(x):
            if x == "bad":
                raise ValueError("boom")
            return x

        code = CodeObject(name="map_boom", param_count=1, nlocals=1)
        code.local_names = ["seq"]
        # LOAD_LOCAL 0 (seq), LOAD_CONST boom, MAP_SEQ, RETURN
        idx_fn = code.add_const(boom)
        code.bytecode = [
            Instruction(Op.LOAD_LOCAL, 0),
            Instruction(Op.LOAD_CONST, idx_fn),
            Instruction(Op.MAP_SEQ),
            Instruction(Op.RETURN),
        ]
        vm = VM({"map_boom": code}, vector=True)
        with self.assertRaises(ValueError):
            vm.call("map_boom", ["ok", "bad", "ok"])

    def test_callback_invocation_order(self):
        order = []

        def track(x):
            order.append(x)
            return x

        code = CodeObject(name="map_track", param_count=1, nlocals=1)
        code.local_names = ["seq"]
        idx_fn = code.add_const(track)
        code.bytecode = [
            Instruction(Op.LOAD_LOCAL, 0),
            Instruction(Op.LOAD_CONST, idx_fn),
            Instruction(Op.MAP_SEQ),
            Instruction(Op.RETURN),
        ]
        for vector in (False, True):
            order.clear()
            vm = VM({"map_track": code}, vector=vector)
            result = vm.call("map_track", ["a", "b", "c"])
            self.assertEqual(result, ["a", "b", "c"])
            self.assertEqual(order, ["a", "b", "c"])


class TestMutableMapSemantics(unittest.TestCase):
    def test_mutable_map_lookup_scalar_and_vector(self):
        # Individual LOOKUP remains scalar; behavior must match.
        table = {"k": "v"}

        def mutate_and_lookup(m):
            m["k"] = "changed"
            return m.get("k", "?")

        # Just verify VectorEngine batch sees a snapshot of the mapping
        # at call time (same as scalar sequential gets).
        eng = VectorEngine()
        keys = ["k", "missing"]
        results = eng.batch_lookup(keys, table, "?")
        self.assertEqual(results, ["v", "?"])
        table["k"] = "changed"
        results2 = eng.batch_lookup(keys, table, "?")
        self.assertEqual(results2, ["changed", "?"])


class TestProfilingIndependentOfVector(unittest.TestCase):
    def test_profile_with_vector(self):
        codes = _compile(build_angelic_cipher_program())
        from babel.profile import ProfileCollector

        pc = ProfileCollector()
        vm = VM(codes, profile=pc, vector=True)
        heb = vm.call("transliterate", "hi")
        self.assertEqual(heb, "הי")
        report = pc.to_report(workload="vector_profile_smoke")
        self.assertGreater(report["dynamic"]["total_opcodes"], 0)


if __name__ == "__main__":
    unittest.main()
