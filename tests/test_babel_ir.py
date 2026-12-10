# -*- coding: utf-8 -*-
"""
Golden tests: Babel IR interpreter must match the reference oracle.
Plus semantic unit tests for scope, arity, closures, short-circuit, and scan.
"""

from __future__ import annotations

import unittest
import hashlib
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from reference.angelic_cipher import get_default_cipher
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.interpreter import EvalError, Interpreter
BOOL = "Bool"
INT = "Int"
STRING = "String"

from babel.ir import (
    And,
    Call,
    CharAt,
    Const,
    FunctionDef,
    Get,
    If,
    IntToStr,
    Lambda,
    ListExpr,
    MapLit,
    Or,
    Program,
    ScanLongestMatch,
    StrToInt,
    Var,
)

class TestBabelIRMatchesReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = get_default_cipher()
        cls.prog = build_angelic_cipher_program()
        cls.interp = Interpreter(cls.prog)

    def test_transliterate_empty(self):
        self.assertEqual(self.interp.call("transliterate", ""), "")

    def test_transliterate_single(self):
        for eng, heb in [("A", "א"), ("B", "ב"), ("Z", "ז")]:
            self.assertEqual(self.interp.call("transliterate", eng), heb)

    def test_transliterate_case(self):
        self.assertEqual(
            self.interp.call("transliterate", "hello"),
            self.ref.transliterate_english_to_hebrew("hello"),
        )

    def test_transliterate_digraphs(self):
        self.assertEqual(
            self.interp.call("transliterate", "CH"),
            self.ref.transliterate_english_to_hebrew("CH"),
        )

    def test_transliterate_x(self):
        self.assertEqual(
            self.interp.call("transliterate", "x"),
            self.ref.transliterate_english_to_hebrew("x"),
        )

    def test_transliterate_hebrew_passthrough(self):
        self.assertEqual(self.interp.call("transliterate", "שלום"), "שלום")

    def test_transliterate_unknown(self):
        self.assertEqual(
            self.interp.call("transliterate", "@"),
            self.ref.transliterate_english_to_hebrew("@"),
        )

    def test_encode_empty(self):
        self.assertEqual(self.interp.call("encode", ""), self.ref.encode(""))

    def test_encode_single_hebrew(self):
        t = self.ref.transliterate_english_to_hebrew("a")
        self.assertEqual(self.interp.call("encode", t), self.ref.encode(t))

    def test_encode_matches_reference(self):
        for s in ["", "hello", "CH", "a", "x", "שלום"]:
            t = self.ref.transliterate_english_to_hebrew(s)
            self.assertEqual(self.interp.call("encode", t), self.ref.encode(t), s)

    def test_checksum_empty(self):
        self.assertEqual(self.interp.call("checksum", ""), self.ref.checksum(""))

    def test_checksum_hello(self):
        self.assertEqual(self.interp.call("checksum", "hello"), self.ref.checksum("hello"))

    def test_checksum_matches_reference(self):
        for s in ["", "hello", "CH", "a", "x"]:
            self.assertEqual(self.interp.call("checksum", s), self.ref.checksum(s), s)

    def test_roundtrip_hebrew(self):
        text = "שלום"
        self.assertEqual(self.interp.call("transliterate", text), text)

    def test_roundtrip_after_transliteration(self):
        for s in ["hello", "CH", "Ab"]:
            t = self.interp.call("transliterate", s)
            e = self.interp.call("encode", t)
            self.assertEqual(e, self.ref.encode(self.ref.transliterate_english_to_hebrew(s)))

    def test_mixed_known_unknown(self):
        s = "a@b"
        self.assertEqual(
            self.interp.call("transliterate", s),
            self.ref.transliterate_english_to_hebrew(s),
        )

    def test_unknown_character_passthrough(self):
        self.assertEqual(self.interp.call("transliterate", "!"), "!")


class TestBabelIRSemantics(unittest.TestCase):
    Interpreter = Interpreter
    EvalError = EvalError
    Const = Const
    Var = Var
    If = If
    And = And
    Or = Or
    Get = Get
    CharAt = CharAt
    IntToStr = IntToStr
    StrToInt = StrToInt
    ListExpr = ListExpr
    ScanLongestMatch = ScanLongestMatch
    Call = Call
    Lambda = Lambda
    FunctionDef = FunctionDef
    Program = Program
    BOOL = BOOL
    INT = INT
    STRING = STRING

    def test_unbound_variable(self):
        with self.assertRaises(self.EvalError):
            self.Interpreter().eval(self.Var("nope"))

    def test_unknown_function(self):
        with self.assertRaises(self.EvalError):
            self.Interpreter().call("missing")

    def test_wrong_arity_top_level(self):
        prog = self.Program(
            functions=[
                self.FunctionDef(
                    name="id",
                    params=[("x", self.INT)],
                    body=self.Var("x"),
                    return_type=self.INT,
                )
            ],
            entry="id",
        )
        with self.assertRaises(self.EvalError):
            self.Interpreter(prog).call("id")
        with self.assertRaises(self.EvalError):
            self.Interpreter(prog).call("id", 1, 2)

    def test_lexical_scope_not_leaked(self):
        from babel.ir import Let

        interp = self.Interpreter()
        expr = Let("x", self.Const(1, self.INT), self.Var("x"))
        self.assertEqual(interp.eval(expr), 1)
        with self.assertRaises(self.EvalError):
            interp.eval(self.Var("x"))

    def test_nested_functions_and_closures(self):
        from babel.ir import Let, Add

        body = Let(
            "x",
            self.Const(10, self.INT),
            self.Call(
                self.Lambda(["y"], Add(self.Var("x"), self.Var("y"))),
                [self.Const(5, self.INT)],
            ),
        )
        self.assertEqual(self.Interpreter().eval(body), 15)

    def test_short_circuit_and(self):
        expr = self.And(self.Const(False, self.BOOL), self.Var("missing"))
        self.assertEqual(self.Interpreter().eval(expr), False)

    def test_short_circuit_or(self):
        expr = self.Or(self.Const(True, self.BOOL), self.Var("missing"))
        self.assertEqual(self.Interpreter().eval(expr), True)

    def test_if_branches(self):
        interp = self.Interpreter()
        self.assertEqual(
            interp.eval(
                self.If(
                    self.Const(True, self.BOOL),
                    self.Const(1, self.INT),
                    self.Var("missing"),
                )
            ),
            1,
        )
        self.assertEqual(
            interp.eval(
                self.If(
                    self.Const(False, self.BOOL),
                    self.Var("missing"),
                    self.Const(2, self.INT),
                )
            ),
            2,
        )

    def test_str_int_conversions(self):
        interp = self.Interpreter()
        self.assertEqual(interp.eval(self.IntToStr(self.Const(42, self.INT))), "42")
        self.assertEqual(interp.eval(self.StrToInt(self.Const("7", self.STRING))), 7)
        with self.assertRaises(self.EvalError):
            interp.eval(self.StrToInt(self.Const("not-an-int", self.STRING)))

    def test_indexing_errors(self):
        interp = self.Interpreter()
        with self.assertRaises(self.EvalError):
            interp.eval(
                self.Get(
                    self.ListExpr([self.Const(1, self.INT)]),
                    self.Const(9, self.INT),
                )
            )
        with self.assertRaises(self.EvalError):
            interp.eval(
                self.CharAt(self.Const("ab", self.STRING), self.Const(5, self.INT))
            )

    def test_scan_longest_match_equal_length_deterministic(self):
        expr = self.ScanLongestMatch(
            self.Const("ac", self.STRING),
            MapLit(
                [
                    (self.Const("ab", self.STRING), self.Const("X", self.STRING)),
                    (self.Const("ac", self.STRING), self.Const("Y", self.STRING)),
                ]
            ),
        )
        out1 = self.Interpreter().eval(expr)
        out2 = self.Interpreter().eval(expr)
        self.assertEqual(out1, out2)
        self.assertEqual(out1, "Y")

    def test_scan_prefers_longer_key(self):
        expr = self.ScanLongestMatch(
            self.Const("CH", self.STRING),
            MapLit(
                [
                    (self.Const("C", self.STRING), self.Const("c", self.STRING)),
                    (self.Const("CH", self.STRING), self.Const("χ", self.STRING)),
                ]
            ),
        )
        self.assertEqual(self.Interpreter().eval(expr), "χ")

    def test_deterministic_repeated_eval(self):
        prog = build_angelic_cipher_program()
        a = Interpreter(prog).call("transliterate", "CH")
        b = Interpreter(prog).call("transliterate", "CH")
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
