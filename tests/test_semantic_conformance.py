# -*- coding: utf-8 -*-
"""
Sprint 3 semantic conformance: Reference Oracle == Tree IR Interpreter == Compiled Bytecode VM.

Differential tests for boolean lowering, lexical scoping, closures, IR operations,
and bytecode verification.  Existing golden vectors are not weakened.
"""

from __future__ import annotations

import unittest
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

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
    Not,
    Or,
    Program,
    ScanLongestMatch,
    StrToInt,
    TupleExpr,
    Var,
    BOOL,
    INT,
    STRING,
)
from babel.interpreter import EvalError, Interpreter
from babel.compiler import Compiler, CompileError
from babel.vm import VM, VMError, Frame
from babel.bytecode import (
    BytecodeError,
    CodeObject,
    Instruction,
    Op,
    verify_code,
)
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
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


def _interp_eval(expr, env=None):
    return Interpreter().eval(expr, env or {})


def _vm_eval(expr, env=None):
    prog = Program(
        functions=[
            FunctionDef(name="__expr", params=[], body=expr, return_type=INT)
        ],
        entry="__expr",
    )
    codes = Compiler().compile_program(prog)
    return VM(codes).call("__expr")


def _both(expr):
    i = _interp_eval(expr)
    v = _vm_eval(expr)
    return i, v


class TestBooleanLowering(unittest.TestCase):
    def test_and_bool_true_true(self):
        i, v = _both(And(_C(True), _C(True)))
        self.assertEqual(i, True)
        self.assertEqual(v, True)
        self.assertIsInstance(v, bool)

    def test_and_bool_true_false(self):
        i, v = _both(And(_C(True), _C(False)))
        self.assertEqual(i, False)
        self.assertEqual(v, False)

    def test_and_bool_false_short_circuit(self):
        expr = And(_C(False), Var("missing"))
        self.assertEqual(_interp_eval(expr), False)
        self.assertEqual(_vm_eval(expr), False)

    def test_and_truthy_non_bool(self):
        i, v = _both(And(_C(1), _C(0)))
        self.assertEqual(i, False)
        self.assertEqual(v, False)
        self.assertIsInstance(v, bool)
        i, v = _both(And(_C("x"), _C(True)))
        self.assertEqual(i, True)
        self.assertEqual(v, True)
        i, v = _both(And(_C([1]), _C(False)))
        self.assertEqual(i, False)
        self.assertEqual(v, False)

    def test_and_falsy_non_bool(self):
        i, v = _both(And(_C(0), _C(True)))
        self.assertEqual(i, False)
        self.assertEqual(v, False)
        i, v = _both(And(_C(""), _C(True)))
        self.assertEqual(i, False)
        self.assertEqual(v, False)
        i, v = _both(And(_C(None), _C(True)))
        self.assertEqual(i, False)
        self.assertEqual(v, False)

    def test_or_bool_false_false(self):
        i, v = _both(Or(_C(False), _C(False)))
        self.assertEqual(i, False)
        self.assertEqual(v, False)

    def test_or_bool_true_short_circuit(self):
        expr = Or(_C(True), Var("missing"))
        self.assertEqual(_interp_eval(expr), True)
        self.assertEqual(_vm_eval(expr), True)

    def test_or_truthy_non_bool(self):
        i, v = _both(Or(_C(1), _C(False)))
        self.assertEqual(i, True)
        self.assertEqual(v, True)
        self.assertIsInstance(v, bool)
        i, v = _both(Or(_C("x"), _C(0)))
        self.assertEqual(i, True)
        self.assertEqual(v, True)

    def test_or_falsy_non_bool(self):
        i, v = _both(Or(_C(0), _C(1)))
        self.assertEqual(i, True)
        self.assertEqual(v, True)
        self.assertIsInstance(v, bool)
        i, v = _both(Or(_C(""), _C(False)))
        self.assertEqual(i, False)
        self.assertEqual(v, False)
        i, v = _both(Or(_C(None), _C(True)))
        self.assertEqual(i, True)
        self.assertEqual(v, True)

    def test_not_non_bool(self):
        i, v = _both(Not(_C(0)))
        self.assertEqual(i, True)
        self.assertEqual(v, True)
        i, v = _both(Not(_C(1)))
        self.assertEqual(i, False)
        self.assertEqual(v, False)


class TestLexicalScoping(unittest.TestCase):
    def test_nested_shadowing(self):
        expr = Let("x", _C(1), Let("x", _C(2), Var("x")))
        i, v = _both(expr)
        self.assertEqual(i, 2)
        self.assertEqual(v, 2)

    def test_sibling_expressions_outer_binding(self):
        expr = Let(
            "x",
            _C(10),
            TupleExpr([Let("x", _C(1), Var("x")), Var("x")]),
        )
        i, v = _both(expr)
        self.assertEqual(i, (1, 10))
        self.assertEqual(v, (1, 10))

    def test_nested_closure_captures_correct_binding(self):
        expr = Let(
            "x",
            _C(10),
            Call(Lambda(["y"], Add(Var("x"), Var("y"))), [_C(5)]),
        )
        i, v = _both(expr)
        self.assertEqual(i, 15)
        self.assertEqual(v, 15)

    def test_shadow_does_not_poison_outer_capture(self):
        expr = Let(
            "x",
            _C(1),
            Let(
                "f",
                Lambda(["_"], Var("x")),
                Let("x", _C(99), Call(Var("f"), [_C(0)])),
            ),
        )
        i, v = _both(expr)
        self.assertEqual(i, 1)
        self.assertEqual(v, 1)

    def test_multiple_closures_different_environments(self):
        expr = Let(
            "x",
            _C(1),
            Let(
                "f",
                Lambda(["_"], Var("x")),
                Let(
                    "x",
                    _C(2),
                    Let(
                        "g",
                        Lambda(["_"], Var("x")),
                        TupleExpr(
                            [Call(Var("f"), [_C(0)]), Call(Var("g"), [_C(0)])]
                        ),
                    ),
                ),
            ),
        )
        i, v = _both(expr)
        self.assertEqual(i, (1, 2))
        self.assertEqual(v, (1, 2))

    def test_nested_lambdas(self):
        expr = Let(
            "x",
            _C(3),
            Call(
                Call(
                    Lambda(
                        ["a"],
                        Lambda(["b"], Add(Add(Var("x"), Var("a")), Var("b"))),
                    ),
                    [_C(4)],
                ),
                [_C(5)],
            ),
        )
        i, v = _both(expr)
        self.assertEqual(i, 12)
        self.assertEqual(v, 12)

    def test_function_call_arity(self):
        prog = Program(
            functions=[
                FunctionDef(
                    name="add",
                    params=[("a", INT), ("b", INT)],
                    body=Add(Var("a"), Var("b")),
                    return_type=INT,
                )
            ],
            entry="add",
        )
        codes = Compiler().compile_program(prog)
        vm = VM(codes)
        self.assertEqual(vm.call("add", 2, 3), 5)
        with self.assertRaises(VMError):
            vm.call("add", 1)
        with self.assertRaises(VMError):
            vm.call("add", 1, 2, 3)
        interp = Interpreter(prog)
        self.assertEqual(interp.call("add", 2, 3), 5)
        with self.assertRaises(EvalError):
            interp.call("add", 1)


class TestIROperationsDifferential(unittest.TestCase):
    def test_list_get_len(self):
        expr = Get(ListExpr([_C(10), _C(20), _C(30)]), _C(1))
        i, v = _both(expr)
        self.assertEqual(i, 20)
        self.assertEqual(v, 20)

    def test_tuple(self):
        expr = TupleExpr([_C(1), _C("a"), _C(True)])
        i, v = _both(expr)
        self.assertEqual(i, (1, "a", True))
        self.assertEqual(v, (1, "a", True))

    def test_map_lookup(self):
        from babel.ir import Lookup

        expr = Lookup(MapLit([(_C("k"), _C(42))]), _C("k"), _C(0))
        i, v = _both(expr)
        self.assertEqual(i, 42)
        self.assertEqual(v, 42)
        expr2 = Lookup(MapLit([(_C("k"), _C(42))]), _C("missing"), _C(-1))
        i, v = _both(expr2)
        self.assertEqual(i, -1)
        self.assertEqual(v, -1)

    def test_if(self):
        expr = If(_C(True), _C(1), _C(2))
        i, v = _both(expr)
        self.assertEqual(i, 1)
        self.assertEqual(v, 1)
        expr = If(_C(False), _C(1), _C(2))
        i, v = _both(expr)
        self.assertEqual(i, 2)
        self.assertEqual(v, 2)

    def test_conversions(self):
        i, v = _both(IntToStr(_C(42)))
        self.assertEqual(i, "42")
        self.assertEqual(v, "42")
        i, v = _both(StrToInt(_C("7")))
        self.assertEqual(i, 7)
        self.assertEqual(v, 7)

    def test_indexing_failure_vm_error(self):
        expr = Get(ListExpr([_C(1)]), _C(9))
        with self.assertRaises(EvalError):
            _interp_eval(expr)
        with self.assertRaises(VMError):
            _vm_eval(expr)
        expr = CharAt(_C("ab"), _C(5))
        with self.assertRaises(EvalError):
            _interp_eval(expr)
        with self.assertRaises(VMError):
            _vm_eval(expr)

    def test_str_to_int_failure(self):
        expr = StrToInt(_C("not-an-int"))
        with self.assertRaises(EvalError):
            _interp_eval(expr)
        with self.assertRaises(VMError):
            _vm_eval(expr)

    def test_scan_longest_match_deterministic(self):
        expr = ScanLongestMatch(
            _C("ac"),
            MapLit([(_C("ab"), _C("X")), (_C("ac"), _C("Y"))]),
        )
        i, v = _both(expr)
        self.assertEqual(i, "Y")
        self.assertEqual(v, "Y")

    def test_scan_prefers_longer(self):
        expr = ScanLongestMatch(
            _C("CH"),
            MapLit([(_C("C"), _C("c")), (_C("CH"), _C("χ"))]),
        )
        i, v = _both(expr)
        self.assertEqual(i, "χ")
        self.assertEqual(v, "χ")

    def test_angelic_cipher_vm_matches_oracle(self):
        ref = get_default_cipher()
        prog = build_angelic_cipher_program()
        codes = Compiler().compile_program(prog)
        vm = VM(codes)
        for src in ["hello", "HELLO", "CH", "X", "A1B!", "שלום", ""]:
            heb = ref.transliterate_english_to_hebrew(src)
            self.assertEqual(vm.call("transliterate", src), heb)
            self.assertEqual(vm.call("encode", heb), ref.encode(heb))
            self.assertEqual(vm.call("checksum", heb), ref.checksum(heb))


class TestBytecodeValidation(unittest.TestCase):
    def test_valid_compiled_code(self):
        prog = Program(
            functions=[
                FunctionDef(
                    name="id", params=[("x", INT)], body=Var("x"), return_type=INT
                )
            ],
            entry="id",
        )
        codes = Compiler().compile_program(prog)
        verify_code(codes["id"])

    def test_bad_const_index(self):
        code = CodeObject(name="bad", param_count=0, nlocals=0)
        code.bytecode = [Instruction(Op.LOAD_CONST, 99), Instruction(Op.RETURN)]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_bad_local_index(self):
        code = CodeObject(name="bad", param_count=0, nlocals=0)
        code.bytecode = [Instruction(Op.LOAD_LOCAL, 0), Instruction(Op.RETURN)]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_bad_jump(self):
        code = CodeObject(name="bad", param_count=0, nlocals=0)
        code.constants = [True]
        code.bytecode = [
            Instruction(Op.LOAD_CONST, 0),
            Instruction(Op.JUMP_IF_FALSE, 99),
            Instruction(Op.RETURN),
        ]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_stack_underflow(self):
        code = CodeObject(name="bad", param_count=0, nlocals=0)
        code.bytecode = [Instruction(Op.ADD), Instruction(Op.RETURN)]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_no_return(self):
        code = CodeObject(name="bad", param_count=0, nlocals=0)
        code.constants = [1]
        code.bytecode = [Instruction(Op.LOAD_CONST, 0)]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_vm_rejects_malformed(self):
        code = CodeObject(name="bad", param_count=0, nlocals=0)
        code.bytecode = [Instruction(Op.LOAD_CONST, 99), Instruction(Op.RETURN)]
        vm = VM({"bad": code})
        with self.assertRaises(VMError):
            vm.call("bad")

    def test_bad_code_pool_index(self):
        code = CodeObject(name="bad", param_count=0, nlocals=0)
        code.bytecode = [Instruction(Op.MAKE_CLOSURE, 5), Instruction(Op.RETURN)]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_stack_depth_conflict_at_join(self):
        code = CodeObject(name="bad", param_count=0, nlocals=0)
        code.constants = [True, 1, 2]
        code.bytecode = [
            Instruction(Op.LOAD_CONST, 0),
            Instruction(Op.JUMP_IF_FALSE, 5),
            Instruction(Op.LOAD_CONST, 1),
            Instruction(Op.LOAD_CONST, 2),
            Instruction(Op.JUMP, 6),
            Instruction(Op.LOAD_CONST, 1),
            Instruction(Op.RETURN),
        ]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_jump_to_end_rejected(self):
        code = CodeObject(name="bad", param_count=0, nlocals=0)
        code.constants = [1]
        code.bytecode = [
            Instruction(Op.LOAD_CONST, 0),
            Instruction(Op.JUMP, 3),
            Instruction(Op.RETURN),
        ]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_conditional_jump_to_end_rejected(self):
        code = CodeObject(name="bad", param_count=0, nlocals=0)
        code.constants = [True, 1]
        code.bytecode = [
            Instruction(Op.LOAD_CONST, 0),
            Instruction(Op.JUMP_IF_TRUE, 4),
            Instruction(Op.LOAD_CONST, 1),
            Instruction(Op.RETURN),
        ]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_valid_conditional_both_paths_return(self):
        code = CodeObject(name="ok", param_count=0, nlocals=0)
        code.constants = [True, 1, 2]
        code.bytecode = [
            Instruction(Op.LOAD_CONST, 0),
            Instruction(Op.JUMP_IF_FALSE, 4),
            Instruction(Op.LOAD_CONST, 1),
            Instruction(Op.JUMP, 5),
            Instruction(Op.LOAD_CONST, 2),
            Instruction(Op.RETURN),
        ]
        verify_code(code)

    def test_unreachable_after_return_ok(self):
        code = CodeObject(name="ok", param_count=0, nlocals=0)
        code.constants = [1]
        code.bytecode = [
            Instruction(Op.LOAD_CONST, 0),
            Instruction(Op.RETURN),
            Instruction(Op.JUMP, 0),
        ]
        verify_code(code)

    def test_valid_closure_capture(self):
        nested = CodeObject(name="<lambda>", param_count=0, nlocals=0)
        nested.constants = ["x"]
        nested.bytecode = [Instruction(Op.LOAD_GLOBAL, 0), Instruction(Op.RETURN)]
        nested.free_slots = [("x", 0)]
        code = CodeObject(name="ok", param_count=0, nlocals=1)
        code.local_names = ["x"]
        code.constants = [10]
        code.code_pool = [nested]
        code.bytecode = [
            Instruction(Op.LOAD_CONST, 0),
            Instruction(Op.STORE_LOCAL, 0),
            Instruction(Op.MAKE_CLOSURE, 0),
            Instruction(Op.RETURN),
        ]
        verify_code(code)

    def test_negative_capture_slot_rejected(self):
        nested = CodeObject(name="<lambda>", param_count=0, nlocals=0)
        nested.constants = [0]
        nested.bytecode = [Instruction(Op.LOAD_CONST, 0), Instruction(Op.RETURN)]
        nested.free_slots = [("x", -1)]
        code = CodeObject(name="bad", param_count=0, nlocals=1)
        code.code_pool = [nested]
        code.constants = [1]
        code.bytecode = [Instruction(Op.MAKE_CLOSURE, 0), Instruction(Op.RETURN)]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_outofrange_capture_slot_rejected(self):
        nested = CodeObject(name="<lambda>", param_count=0, nlocals=0)
        nested.constants = [0]
        nested.bytecode = [Instruction(Op.LOAD_CONST, 0), Instruction(Op.RETURN)]
        nested.free_slots = [("x", 5)]
        code = CodeObject(name="bad", param_count=0, nlocals=1)
        code.code_pool = [nested]
        code.constants = [1]
        code.bytecode = [Instruction(Op.MAKE_CLOSURE, 0), Instruction(Op.RETURN)]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_malformed_free_slot_tuple_rejected(self):
        nested = CodeObject(name="<lambda>", param_count=0, nlocals=0)
        nested.constants = [0]
        nested.bytecode = [Instruction(Op.LOAD_CONST, 0), Instruction(Op.RETURN)]
        nested.free_slots = ["not-a-tuple"]  # type: ignore
        code = CodeObject(name="bad", param_count=0, nlocals=1)
        code.code_pool = [nested]
        code.constants = [1]
        code.bytecode = [Instruction(Op.MAKE_CLOSURE, 0), Instruction(Op.RETURN)]
        with self.assertRaises(BytecodeError):
            verify_code(code)

    def test_vm_rejects_bad_capture_with_vmerror(self):
        nested = CodeObject(name="<lambda>", param_count=0, nlocals=0)
        nested.constants = [0]
        nested.bytecode = [Instruction(Op.LOAD_CONST, 0), Instruction(Op.RETURN)]
        nested.free_slots = [("x", 99)]
        code = CodeObject(name="bad", param_count=0, nlocals=1)
        code.code_pool = [nested]
        code.constants = [1]
        code.bytecode = [Instruction(Op.MAKE_CLOSURE, 0), Instruction(Op.RETURN)]
        vm = VM({"bad": code})
        with self.assertRaises(VMError):
            vm.call("bad")


class TestMakeClosureRuntimeSafety(unittest.TestCase):
    """Defensive MAKE_CLOSURE checks (bypass verify via _run)."""

    def _run_make_closure(self, nested_free_slots, nlocals=1, local_values=None):
        nested = CodeObject(name="<lambda>", param_count=0, nlocals=0)
        nested.constants = [0]
        nested.bytecode = [Instruction(Op.LOAD_CONST, 0), Instruction(Op.RETURN)]
        nested.free_slots = nested_free_slots
        code = CodeObject(name="outer", param_count=0, nlocals=nlocals)
        code.local_names = [f"v{i}" for i in range(nlocals)]
        code.constants = [1]
        code.code_pool = [nested]
        code.bytecode = [Instruction(Op.MAKE_CLOSURE, 0), Instruction(Op.RETURN)]
        locals_ = list(local_values) if local_values is not None else [10] * nlocals
        while len(locals_) < nlocals:
            locals_.append(None)
        return VM()._run(Frame(code, locals_))

    def test_valid_capture_via_run(self):
        clo = self._run_make_closure([("x", 0)], nlocals=1, local_values=[42])
        self.assertEqual(clo.free.get("x"), 42)

    def test_negative_slot_raises_vmerror(self):
        with self.assertRaises(VMError) as ctx:
            self._run_make_closure([("x", -1)], nlocals=1)
        self.assertIn("x", str(ctx.exception))
        self.assertIn("-1", str(ctx.exception))

    def test_outofrange_slot_raises_vmerror(self):
        with self.assertRaises(VMError) as ctx:
            self._run_make_closure([("x", 5)], nlocals=1)
        self.assertIn("x", str(ctx.exception))
        self.assertIn("5", str(ctx.exception))

    def test_boolean_slot_raises_vmerror(self):
        with self.assertRaises(VMError) as ctx:
            self._run_make_closure([("x", True)], nlocals=2)
        msg = str(ctx.exception).lower()
        self.assertTrue("x" in msg or "bool" in msg or "int" in msg)

    def test_non_integer_slot_raises_vmerror(self):
        with self.assertRaises(VMError):
            self._run_make_closure([("x", "0")], nlocals=1)

    def test_nested_inherited_free_via_compiler(self):
        expr = Let(
            "x",
            _C(3),
            Call(
                Call(
                    Lambda(
                        ["a"],
                        Lambda(["b"], Add(Add(Var("x"), Var("a")), Var("b"))),
                    ),
                    [_C(4)],
                ),
                [_C(5)],
            ),
        )
        i, v = _both(expr)
        self.assertEqual(i, 12)
        self.assertEqual(v, 12)


if __name__ == "__main__":
    unittest.main()
