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
    Lookup,
    MapLit,
    MapSeq,
    Program,
    ScanLongestMatch,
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


class TestAngelicCipherDifferential(unittest.TestCase):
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
    def _scan_vms(self, table):
        prog = Program(
            functions=[
                FunctionDef(
                    name="scan",
                    params=[("t", STRING)],
                    body=ScanLongestMatch(
                        Var("t"),
                        MapLit([(_C(k), _C(v)) for k, v in table.items()]),
                    ),
                    return_type=STRING,
                )
            ],
            entry="scan",
        )
        codes = _compile(prog)
        return VM(codes), VM(codes, vector=True)

    def test_empty_string(self):
        s, v = self._scan_vms({"A": "a"})
        self.assertEqual(s.call("scan", ""), "")
        self.assertEqual(v.call("scan", ""), "")

    def test_empty_map(self):
        s, v = self._scan_vms({})
        self.assertEqual(s.call("scan", "abc"), "abc")
        self.assertEqual(v.call("scan", "abc"), "abc")

    def test_overlapping_keys(self):
        table = {"AB": "X", "ABC": "Y", "A": "Z"}
        s, v = self._scan_vms(table)
        for text in ["A", "AB", "ABC", "ABCA", "XABC"]:
            self.assertEqual(s.call("scan", text), v.call("scan", text), msg=text)

    def test_equal_length_keys(self):
        # Lexicographic tie-break must match scalar.
        table = {"BA": "1", "AB": "2"}
        s, v = self._scan_vms(table)
        self.assertEqual(s.call("scan", "ABBA"), v.call("scan", "ABBA"))

    def test_unicode_keys(self):
        table = {"ש": "SH", "לו": "LO", "שלו": "FULL"}
        s, v = self._scan_vms(table)
        for text in ["ש", "לו", "שלו", "שלום"]:
            self.assertEqual(s.call("scan", text), v.call("scan", text), msg=text)

    def test_vector_scan_matches_scalar(self):
        table = {"CH": "χ", "C": "c", "H": "h"}
        s, v = self._scan_vms(table)
        for text in ["", "C", "CH", "CCH", "HCH", "xxx"]:
            self.assertEqual(s.call("scan", text), v.call("scan", text), msg=text)


class TestPureLookupFusion(unittest.TestCase):
    def _make_pure_lookup_vm(self, table, default, vector=True):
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
                    return_type=STRING,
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
        before_fb = vm._vector_fallback_count
        vm.call("map_lookup", "xxx")
        self.assertEqual(vm._vector_fusion_hits, before + 1)
        self.assertEqual(vm._vector_fallback_count, before_fb)

    def test_identity_default_fusion(self):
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
        before = vector._vector_fusion_hits
        vector.call("id_default", "aaz")
        self.assertGreater(vector._vector_fusion_hits, before)


class TestUnsafeCallbacksScalarFallback(unittest.TestCase):
    def test_maplit_in_lambda_falls_back(self):
        encode_char = Lambda(
            params=["c"],
            body=Lookup(
                MapLit([(_C("a"), _C("A"))]),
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
        before_hit = vm._vector_fusion_hits
        result = vm.call("rebuild", "ab")
        self.assertEqual(result, ["A", "b"])
        self.assertEqual(vm._vector_fallback_count, before_fb + 1)
        self.assertEqual(vm._vector_fusion_hits, before_hit)

    def test_side_effecting_callback_order_and_count(self):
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
            before_fb = vm._vector_fallback_count
            result = vm.call("map_track", ["a", "b", "c"])
            self.assertEqual(result, ["a", "b", "c"])
            self.assertEqual(order, ["a", "b", "c"])
            if vector:
                self.assertEqual(vm._vector_fallback_count, before_fb + 1)

    def test_exception_raising_callback(self):
        def boom(x):
            if x == "bad":
                raise ValueError("boom")
            return x

        code = CodeObject(name="map_boom", param_count=1, nlocals=1)
        code.local_names = ["seq"]
        idx_fn = code.add_const(boom)
        code.bytecode = [
            Instruction(Op.LOAD_LOCAL, 0),
            Instruction(Op.LOAD_CONST, idx_fn),
            Instruction(Op.MAP_SEQ),
            Instruction(Op.RETURN),
        ]
        vm = VM({"map_boom": code}, vector=True)
        before_fb = vm._vector_fallback_count
        with self.assertRaises(ValueError):
            vm.call("map_boom", ["ok", "bad", "ok"])
        self.assertEqual(vm._vector_fallback_count, before_fb + 1)

    def test_dict_subclass_overriding_get_not_fused(self):
        class WeirdDict(dict):
            def get(self, key, default=None):
                return "OVERRIDE"

        mapping = WeirdDict(a="A")
        nested = CodeObject(name="<lambda>", param_count=1, nlocals=1)
        nested.local_names = ["c"]
        idx_name = nested.add_const("table")
        idx_def = nested.add_const("?")
        nested.bytecode = [
            Instruction(Op.LOAD_GLOBAL, idx_name),
            Instruction(Op.LOAD_LOCAL, 0),
            Instruction(Op.LOAD_CONST, idx_def),
            Instruction(Op.LOOKUP),
            Instruction(Op.RETURN),
        ]
        nested.free_slots = [("table", 0)]
        fn = Closure(nested, {"table": mapping})
        vm = VM({}, vector=True)
        self.assertIsNone(vm._try_pure_lookup_fusion(fn))

    def test_dict_subclass_overriding_contains_not_fused(self):
        class ContainsDict(dict):
            def __contains__(self, key):
                return False

        mapping = ContainsDict(a="A")
        nested = CodeObject(name="<lambda>", param_count=1, nlocals=1)
        nested.local_names = ["c"]
        idx_name = nested.add_const("table")
        idx_def = nested.add_const("?")
        nested.bytecode = [
            Instruction(Op.LOAD_GLOBAL, idx_name),
            Instruction(Op.LOAD_LOCAL, 0),
            Instruction(Op.LOAD_CONST, idx_def),
            Instruction(Op.LOOKUP),
            Instruction(Op.RETURN),
        ]
        fn = Closure(nested, {"table": mapping})
        vm = VM({}, vector=True)
        self.assertIsNone(vm._try_pure_lookup_fusion(fn))

    def test_custom_key_hash_eq_rejected_at_runtime(self):
        class ObservableKey:
            def __init__(self, v):
                self.v = v
                self.hash_calls = 0
                self.eq_calls = 0

            def __hash__(self):
                self.hash_calls += 1
                return hash(self.v)

            def __eq__(self, other):
                self.eq_calls += 1
                if isinstance(other, ObservableKey):
                    return self.v == other.v
                return self.v == other

        mapping = {"a": "A"}
        nested = CodeObject(name="<lambda>", param_count=1, nlocals=1)
        nested.local_names = ["c"]
        idx_name = nested.add_const("table")
        idx_def = nested.add_const("?")
        nested.bytecode = [
            Instruction(Op.LOAD_GLOBAL, idx_name),
            Instruction(Op.LOAD_LOCAL, 0),
            Instruction(Op.LOAD_CONST, idx_def),
            Instruction(Op.LOOKUP),
            Instruction(Op.RETURN),
        ]
        fn = Closure(nested, {"table": mapping})

        outer = CodeObject(name="map_custom", param_count=1, nlocals=1)
        outer.local_names = ["seq"]
        idx_fn = outer.add_const(fn)
        outer.bytecode = [
            Instruction(Op.LOAD_LOCAL, 0),
            Instruction(Op.LOAD_CONST, idx_fn),
            Instruction(Op.MAP_SEQ),
            Instruction(Op.RETURN),
        ]
        vm = VM({"map_custom": outer}, vector=True)
        before_fb = vm._vector_fallback_count
        before_hit = vm._vector_fusion_hits
        keys = [ObservableKey("a"), ObservableKey("z")]
        result = vm.call("map_custom", keys)
        self.assertEqual(result, ["A", "?"])
        self.assertEqual(vm._vector_fallback_count, before_fb + 1)
        self.assertEqual(vm._vector_fusion_hits, before_hit)


class TestSingleProbeSemantics(unittest.TestCase):
    def test_batch_lookup_single_probe(self):
        class CountingDict(dict):
            def __init__(self, *a, **k):
                super().__init__(*a, **k)
                self.get_calls = 0
                self.contains_calls = 0

            def get(self, key, default=None):
                self.get_calls += 1
                return super().get(key, default)

            def __contains__(self, key):
                self.contains_calls += 1
                return super().__contains__(key)

        d = CountingDict(a=1, b=2)
        eng = VectorEngine()
        out = eng.batch_lookup(["a", "x", "b"], d, 0)
        self.assertEqual(out, [1, 0, 2])
        self.assertEqual(d.get_calls, 3)
        self.assertEqual(d.contains_calls, 0)


class TestSequenceTypeEligibility(unittest.TestCase):
    """Fusion only for exact list/tuple/str; unsafe sequences fall back once."""

    def _pure_lookup_closure(self, table, default="?"):
        nested = CodeObject(name="<lambda>", param_count=1, nlocals=1)
        nested.local_names = ["c"]
        idx_name = nested.add_const("table")
        idx_def = nested.add_const(default)
        nested.bytecode = [
            Instruction(Op.LOAD_GLOBAL, idx_name),
            Instruction(Op.LOAD_LOCAL, 0),
            Instruction(Op.LOAD_CONST, idx_def),
            Instruction(Op.LOOKUP),
            Instruction(Op.RETURN),
        ]
        return Closure(nested, {"table": table})

    def _map_vm(self, table, vector=True):
        fn = self._pure_lookup_closure(table)
        code = CodeObject(name="map_seq", param_count=1, nlocals=1)
        code.local_names = ["seq"]
        idx_fn = code.add_const(fn)
        code.bytecode = [
            Instruction(Op.LOAD_LOCAL, 0),
            Instruction(Op.LOAD_CONST, idx_fn),
            Instruction(Op.MAP_SEQ),
            Instruction(Op.RETURN),
        ]
        return VM({"map_seq": code}, vector=vector)

    def test_exact_list_fuses(self):
        table = {"a": "A", "b": "B"}
        vm = self._map_vm(table)
        before_hit = vm._vector_fusion_hits
        before_fb = vm._vector_fallback_count
        result = vm.call("map_seq", ["a", "x", "b"])
        self.assertEqual(result, ["A", "?", "B"])
        self.assertEqual(vm._vector_fusion_hits, before_hit + 1)
        self.assertEqual(vm._vector_fallback_count, before_fb)

    def test_exact_tuple_fuses(self):
        table = {"a": "A"}
        vm = self._map_vm(table)
        before_hit = vm._vector_fusion_hits
        before_fb = vm._vector_fallback_count
        result = vm.call("map_seq", ("a", "z"))
        self.assertEqual(result, ["A", "?"])
        self.assertEqual(vm._vector_fusion_hits, before_hit + 1)
        self.assertEqual(vm._vector_fallback_count, before_fb)

    def test_exact_str_fuses(self):
        table = {"a": "A", "b": "B"}
        vm = self._map_vm(table)
        before_hit = vm._vector_fusion_hits
        before_fb = vm._vector_fallback_count
        result = vm.call("map_seq", "abx")
        self.assertEqual(result, ["A", "B", "?"])
        self.assertEqual(vm._vector_fusion_hits, before_hit + 1)
        self.assertEqual(vm._vector_fallback_count, before_fb)

    def test_generator_falls_back_once(self):
        table = {"a": "A"}
        vm = self._map_vm(table)
        before_hit = vm._vector_fusion_hits
        before_fb = vm._vector_fallback_count
        result = vm.call("map_seq", (c for c in ["a", "z"]))
        self.assertEqual(result, ["A", "?"])
        self.assertEqual(vm._vector_fusion_hits, before_hit)
        self.assertEqual(vm._vector_fallback_count, before_fb + 1)

    def test_custom_iterable_mutating_map_falls_back(self):
        table = {"a": "A", "b": "B"}

        class MutatingIterable:
            def __init__(self, items, mapping):
                self._items = items
                self._mapping = mapping
                self.iter_calls = 0

            def __iter__(self):
                self.iter_calls += 1
                for i, x in enumerate(self._items):
                    if i == 1:
                        self._mapping.clear()
                    yield x

        it = MutatingIterable(["a", "b"], table)
        vm = self._map_vm(table)
        before_hit = vm._vector_fusion_hits
        before_fb = vm._vector_fallback_count
        result = vm.call("map_seq", it)
        self.assertEqual(result, ["A", "?"])
        self.assertEqual(it.iter_calls, 1)
        self.assertEqual(vm._vector_fusion_hits, before_hit)
        self.assertEqual(vm._vector_fallback_count, before_fb + 1)

    def test_list_subclass_falls_back(self):
        class ObservableList(list):
            def __iter__(self):
                for x in list.__iter__(self):
                    yield x

        table = {"a": "A"}
        vm = self._map_vm(table)
        before_hit = vm._vector_fusion_hits
        before_fb = vm._vector_fallback_count
        result = vm.call("map_seq", ObservableList(["a", "z"]))
        self.assertEqual(result, ["A", "?"])
        self.assertEqual(vm._vector_fusion_hits, before_hit)
        self.assertEqual(vm._vector_fallback_count, before_fb + 1)

    def test_tuple_subclass_falls_back(self):
        class ObservableTuple(tuple):
            def __iter__(self):
                for x in tuple.__iter__(self):
                    yield x

        table = {"a": "A"}
        vm = self._map_vm(table)
        before_hit = vm._vector_fusion_hits
        before_fb = vm._vector_fallback_count
        result = vm.call("map_seq", ObservableTuple(("a", "z")))
        self.assertEqual(result, ["A", "?"])
        self.assertEqual(vm._vector_fusion_hits, before_hit)
        self.assertEqual(vm._vector_fallback_count, before_fb + 1)

    def test_scalar_vector_agree_on_safe_sequences(self):
        table = {"x": "X", "y": "Y"}
        s = self._map_vm(table, vector=False)
        v = self._map_vm(table, vector=True)
        self.assertEqual(s.call("map_seq", ["x", "z", "y"]), v.call("map_seq", ["x", "z", "y"]))
        self.assertEqual(s.call("map_seq", ("x", "z")), v.call("map_seq", ("x", "z")))
        self.assertEqual(s.call("map_seq", "xy"), v.call("map_seq", "xy"))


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
