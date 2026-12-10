# -*- coding: utf-8 -*-
"""
Golden tests: Babel IR interpreter must match the reference oracle.
Plus semantic unit tests for scope, arity, closures, short-circuit, and scan.
"""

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
from babel.ir import (
    Add,
    And,
    Call,
    CharAt,
    Const,
    FunctionDef,
    Get,
    If,
    IntToStr,
    Lambda,
    Let,
    ListExpr,
    MapLit,
    Or,
    Program,
    ScanLongestMatch,
    StrToInt,
    Var,
)

BOOL = "Bool"
INT = "Int"
STRING = "String"


class TestBabelIRMatchesReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = get_default_cipher()
        cls.prog = build_angelic_cipher_program()
        cls.interp = Interpreter(cls.prog)

    # ---- transliterate ------------------------------------------------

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
        self.assertEqual(self.interp.call("transliterate", "hello"), "העללו")

    def test_transliterate_digraphs(self):
        for d in ["CH", "SH", "TH", "TS"]:
            self.assertEqual(
                self.interp.call("transliterate", d),
                self.ref.transliterate_english_to_hebrew(d),
            )

    def test_transliterate_x(self):
        self.assertEqual(self.interp.call("transliterate", "X"), "קס")

    def test_transliterate_unknown(self):
        self.assertEqual(
            self.interp.call("transliterate", "A1B!"),
            self.ref.transliterate_english_to_hebrew("A1B!"),
        )

    def test_transliterate_hebrew_passthrough(self):
        self.assertEqual(self.interp.call("transliterate", "שלום"), "שלום")

    # ---- encode / decode ----------------------------------------------

    def test_encode_empty(self):
        self.assertEqual(self.interp.call("encode", ""), [])

    def test_encode_single_hebrew(self):
        enc = self.interp.call("encode", "א")
        self.assertEqual(len(enc), 1)
        val, pair, translit = enc[0]
        self.assertEqual(val, "3")
        self.assertEqual(pair, ("א", "ב"))
        self.assertEqual(self.interp.call("decode", enc), "א")

    def test_roundtrip_hebrew(self):
        text = "שלום"
        enc = self.interp.call("encode", text)
        self.assertEqual(self.interp.call("decode", enc), text)

    def test_roundtrip_after_transliteration(self):
        for src in ["hello", "HELLO", "CH", "X", "A1B!", "שלום", ""]:
            heb = self.interp.call("transliterate", src)
            enc = self.interp.call("encode", heb)
            self.assertEqual(
                self.interp.call("decode", enc),
                heb,
                msg=f"failed for {src!r}",
            )

    def test_encode_matches_reference(self):
        for src in ["hello", "שלום", "A1B!", "X", ""]:
            heb = self.ref.transliterate_english_to_hebrew(src)
            ref_enc = self.ref.encode(heb)
            ir_enc = self.interp.call("encode", heb)
            self.assertEqual(ir_enc, ref_enc, msg=f"encode mismatch for {src!r}")

    def test_unknown_character_passthrough(self):
        enc = self.interp.call("encode", "1")
        self.assertEqual(len(enc), 1)
        val, pair, translit = enc[0]
        self.assertEqual(val, "")
        self.assertEqual(pair, ("", ""))
        self.assertEqual(translit, (["1"], ["1"]))
        self.assertEqual(self.interp.call("decode", enc), "1")

    def test_mixed_known_unknown(self):
        # Hebrew + unknown digit + Hebrew: three positions, passthrough on '1'.
        text = "א1ב"
        enc = self.interp.call("encode", text)
        self.assertEqual(len(enc), 3)
        # Known letters encode to gematria values / pairs.
        self.assertEqual(enc[0][0], "3")   # א
        self.assertEqual(enc[1][0], "")    # '1' unknown → empty val
        self.assertEqual(enc[2][0], "7")   # ב
        # Unknown char passthrough metadata.
        self.assertEqual(enc[1][1], ("", ""))
        self.assertEqual(enc[1][2], (["1"], ["1"]))
        # Decode recovers original mixed string.
        self.assertEqual(self.interp.call("decode", enc), text)

    # ---- checksum -----------------------------------------------------

    def test_checksum_empty(self):
        expected = hashlib.sha256(b"").hexdigest()
        self.assertEqual(self.interp.call("checksum", ""), expected)

    def test_checksum_hello(self):
        heb = self.interp.call("transliterate", "hello")
        self.assertEqual(heb, "העללו")
        self.assertEqual(
            self.interp.call("checksum", heb),
            "6c47c22e0d41e8d46e3f20068d7c016f5782e56ec49a1ccb119d40e21d2cc766",
        )

    def test_checksum_matches_reference(self):
        for src in ["hello", "שלום", ""]:
            heb = self.ref.transliterate_english_to_hebrew(src)
            self.assertEqual(
                self.interp.call("checksum", heb),
                self.ref.checksum(heb),
            )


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
        interp = self.Interpreter()
        expr = Let("x", self.Const(1, self.INT), self.Var("x"))
        self.assertEqual(interp.eval(expr), 1)
        with self.assertRaises(self.EvalError):
            interp.eval(self.Var("x"))

    def test_nested_functions_and_closures(self):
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
