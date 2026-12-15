# -*- coding: utf-8 -*-
"""Sprint 5: loop-invariant MapLit hoisting correctness and differential tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from babel.compiler import Compiler
from babel.interpreter import Interpreter
from babel.ir import (
    STRING,
    Const,
    Fold,
    FunctionDef,
    Lambda,
    Let,
    Lookup,
    MapLit,
    MapSeq,
    Program,
    Var,
    ListType,
)
from babel.optimize import apply_opts, hoist_loop_invariant_maps
from babel.profile import ProfileCollector
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.programs.rot13_ir import build_rot13_program, rot13_reference
from babel.vm import VM
from reference.angelic_cipher import get_default_cipher


def _const_map(pairs):
    return MapLit([(Const(k, STRING), Const(v, STRING)) for k, v in pairs])


class TestHoistSafety(unittest.TestCase):
    def test_pure_const_map_hoisted_from_map_seq(self):
        table = _const_map([("a", "A"), ("b", "B")])
        body = MapSeq(
            Var("xs"),
            Lambda(["c"], Lookup(table, Var("c"), Var("c"))),
        )
        fn = FunctionDef(
            name="f",
            params=[("xs", ListType(STRING))],
            body=body,
            return_type=ListType(STRING),
        )
        prog = Program(functions=[fn], entry="f")
        opt = hoist_loop_invariant_maps(prog)
        new_body = opt.get("f").body
        self.assertIsInstance(new_body, Let)
        self.assertTrue(new_body.name.startswith("__hoist_map_"))
        self.assertIsInstance(new_body.value, MapLit)

    def test_reject_non_const_map(self):
        table = MapLit([(Const("a", STRING), Var("x"))])
        body = MapSeq(
            Var("xs"),
            Lambda(["c"], Lookup(table, Var("c"), Const("?", STRING))),
        )
        fn = FunctionDef(
            name="f",
            params=[("xs", ListType(STRING)), ("x", STRING)],
            body=body,
            return_type=ListType(STRING),
        )
        prog = Program(functions=[fn], entry="f")
        opt = hoist_loop_invariant_maps(prog)
        self.assertIsInstance(opt.get("f").body, MapSeq)

    def test_reject_map_depending_on_lambda_param(self):
        table = MapLit([(Var("c"), Const("X", STRING))])
        body = MapSeq(
            Var("xs"),
            Lambda(["c"], Lookup(table, Const("a", STRING), Const("?", STRING))),
        )
        fn = FunctionDef(
            name="f",
            params=[("xs", ListType(STRING))],
            body=body,
            return_type=ListType(STRING),
        )
        opt = hoist_loop_invariant_maps(Program(functions=[fn], entry="f"))
        self.assertIsInstance(opt.get("f").body, MapSeq)

    def test_optimize_disabled(self):
        prog = build_rot13_program()
        same = apply_opts(prog, optimize=False)
        self.assertIs(same, prog)


class TestDifferentialEquivalence(unittest.TestCase):
    def test_rot13_all_paths(self):
        inputs = ["", "A", "Hello", "Hello, World!", "xyzXYZ", "123!"]
        ref = {t: rot13_reference(t) for t in inputs}

        prog = build_rot13_program()
        prog_opt = hoist_loop_invariant_maps(prog)

        interp_plain = Interpreter(prog)
        interp_opt = Interpreter(prog_opt)
        vm_plain = VM(Compiler(optimize=False).compile_program(prog))
        vm_opt = VM(Compiler(optimize=True).compile_program(prog))

        for t in inputs:
            expected = ref[t]
            self.assertEqual(interp_plain.call("rot13", t), expected)
            self.assertEqual(interp_opt.call("rot13", t), expected)
            self.assertEqual(vm_plain.call("rot13", t), expected)
            self.assertEqual(vm_opt.call("rot13", t), expected)

    def test_cipher_all_paths(self):
        ref = get_default_cipher()
        samples = ["", "A", "CH", "hello", "X", "A1!", "שלום"]
        prog = build_angelic_cipher_program()
        codes_off = Compiler(optimize=False).compile_program(prog)
        codes_on = Compiler(optimize=True).compile_program(prog)
        vm_off = VM(codes_off)
        vm_on = VM(codes_on)
        interp = Interpreter(hoist_loop_invariant_maps(prog))

        for src in samples:
            heb = ref.transliterate_english_to_hebrew(src)
            for eng in (vm_off, vm_on, interp):
                self.assertEqual(eng.call("transliterate", src), heb)
                enc = eng.call("encode", heb)
                self.assertEqual(eng.call("decode", enc), heb)
                self.assertEqual(eng.call("checksum", heb), ref.checksum(heb))

    def test_repeated_calls_independent(self):
        codes = Compiler(optimize=True).compile_program(build_rot13_program())
        vm = VM(codes)
        a = vm.call("rot13", "Hello")
        b = vm.call("rot13", "Hello")
        self.assertEqual(a, b)
        self.assertEqual(a, rot13_reference("Hello"))

    def test_empty_and_nonempty_maps(self):
        empty = MapLit([])
        body = MapSeq(
            Var("xs"),
            Lambda(["c"], Lookup(empty, Var("c"), Const("-", STRING))),
        )
        fn = FunctionDef(
            name="f",
            params=[("xs", ListType(STRING))],
            body=body,
            return_type=ListType(STRING),
        )
        prog = Program(functions=[fn], entry="f")
        for optimize in (False, True):
            codes = Compiler(optimize=optimize).compile_program(prog)
            self.assertEqual(VM(codes).call("f", ["a", "b"]), ["-", "-"])


class TestOpcodeReduction(unittest.TestCase):
    def test_rot13_build_map_reduced(self):
        text = "Hello, World!"
        off = Compiler(optimize=False).compile_program(build_rot13_program())
        on = Compiler(optimize=True).compile_program(build_rot13_program())
        pc_off, pc_on = ProfileCollector(), ProfileCollector()
        VM(off, profile=pc_off).call("rot13", text)
        VM(on, profile=pc_on).call("rot13", text)
        self.assertEqual(pc_off.opcode_counts.get("BUILD_MAP", 0), len(text))
        self.assertEqual(pc_on.opcode_counts.get("BUILD_MAP", 0), 1)
        self.assertLess(
            sum(pc_on.opcode_counts.values()),
            sum(pc_off.opcode_counts.values()),
        )
        self.assertEqual(pc_on.opcode_counts.get("LOOKUP", 0), len(text))
        self.assertEqual(pc_off.opcode_counts.get("LOOKUP", 0), len(text))

    def test_fold_hoist(self):
        table = _const_map([("1", "one")])
        body = Fold(
            Var("xs"),
            Const("", STRING),
            Lambda(
                ["acc", "x"],
                Lookup(table, Var("x"), Var("acc")),
            ),
        )
        fn = FunctionDef(
            name="f",
            params=[("xs", ListType(STRING))],
            body=body,
            return_type=STRING,
        )
        prog = Program(functions=[fn], entry="f")
        off = Compiler(optimize=False).compile_program(prog)
        on = Compiler(optimize=True).compile_program(prog)
        pc_off, pc_on = ProfileCollector(), ProfileCollector()
        self.assertEqual(VM(off, profile=pc_off).call("f", ["1", "z"]), "one")
        self.assertEqual(VM(on, profile=pc_on).call("f", ["1", "z"]), "one")
        self.assertEqual(pc_off.opcode_counts.get("BUILD_MAP", 0), 2)
        self.assertEqual(pc_on.opcode_counts.get("BUILD_MAP", 0), 1)


if __name__ == "__main__":
    unittest.main()
