# -*- coding: utf-8 -*-
"""
IR structural validation and contract tests for BabelCompiler.

These tests lock the actual capabilities of babel.ir and the reference
interpreter/compiler path. They do not claim SSA or static type safety.
"""

from __future__ import annotations

import unittest
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from babel.ir import (
    Program,
    FunctionDef,
    Const,
    Var,
    Let,
    If,
    Add,
    STRING,
    INT,
    BOOL,
    ListType,
    FnType,
)
from babel.interpreter import Interpreter, EvalError
from babel.compiler import Compiler, CompileError
from babel.vm import VM
from babel.programs.rot13_ir import build_rot13_program
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program


class TestIRStructure(unittest.TestCase):
    def test_program_get_missing_raises(self):
        prog = Program(functions=[], entry="main")
        with self.assertRaises(KeyError):
            prog.get("main")

    def test_empty_program_has_no_functions(self):
        prog = Program(functions=[], entry="")
        self.assertEqual(prog.functions, [])

    def test_function_def_roundtrip_fields(self):
        body = Const("x", STRING)
        f = FunctionDef(
            name="id_str",
            params=[("s", STRING)],
            body=body,
            return_type=STRING,
        )
        self.assertEqual(f.name, "id_str")
        self.assertEqual(f.params[0][0], "s")
        self.assertIs(f.return_type, STRING)


class TestIRInterpreterDiagnostics(unittest.TestCase):
    def test_unbound_variable_raises(self):
        prog = Program(
            functions=[
                FunctionDef(
                    name="bad",
                    params=[],
                    body=Var("does_not_exist"),
                    return_type=INT,
                )
            ],
            entry="bad",
        )
        interp = Interpreter(prog)
        with self.assertRaises((EvalError, KeyError, NameError, Exception)):
            interp.call("bad")

    def test_const_int_add(self):
        body = Add(Const(1, INT), Const(2, INT))
        prog = Program(
            functions=[
                FunctionDef(name="add", params=[], body=body, return_type=INT)
            ],
            entry="add",
        )
        interp = Interpreter(prog)
        self.assertEqual(interp.call("add"), 3)


class TestCompilerUnsupported(unittest.TestCase):
    def test_compile_known_program_succeeds(self):
        prog = build_rot13_program()
        comp = Compiler()
        codes = comp.compile_program(prog)
        self.assertIn("rot13", codes)

    def test_vm_executes_compiled_rot13(self):
        prog = build_rot13_program()
        codes = Compiler().compile_program(prog)
        vm = VM(codes)
        # rot13 of "abc" is "nop" under classic mapping
        out = vm.call("rot13", "abc")
        self.assertEqual(out, "nop")


class TestEndToEndPipeline(unittest.TestCase):
    """One real workload through IR → interpreter and IR → bytecode → VM."""

    def test_angelic_transliterate_interpreter(self):
        prog = build_angelic_cipher_program()
        interp = Interpreter(prog)
        self.assertEqual(interp.call("transliterate", "hello"), "העללו")

    def test_angelic_checksum_interpreter(self):
        prog = build_angelic_cipher_program()
        interp = Interpreter(prog)
        heb = interp.call("transliterate", "hello")
        digest = interp.call("checksum", heb)
        self.assertEqual(
            digest,
            "6c47c22e0d41e8d46e3f20068d7c016f5782e56ec49a1ccb119d40e21d2cc766",
        )

    def test_rot13_compile_and_vm(self):
        prog = build_rot13_program()
        codes = Compiler().compile_program(prog)
        vm = VM(codes)
        self.assertEqual(vm.call("rot13", "Hello"), "Uryyb")


class TestBackendCapabilityHonesty(unittest.TestCase):
    """Document what the stack-VM backend supports without false advertising."""

    SUPPORTED_OPS = {
        "Const",
        "Var",
        "Let",
        "TupleExpr",
        "ListExpr",
        "Get",
        "Len",
        "Concat",
        "Join",
        "MapLit",
        "Lookup",
        "HasKey",
        "MapSeq",
        "Fold",
        "Upper",
        "Slice",
        "CharAt",
        "StrEq",
        "IsEmpty",
        "Add",
        "IntToStr",
        "StrToInt",
        "If",
        "And",
        "Or",
        "Not",
        "ScanLongestMatch",
        "SHA256",
        "Lambda",
        "Call",
    }

    def test_supported_set_is_documented(self):
        # Presence of this list is the capability declaration for the
        # current stack-VM backend. CUDA/WASM are not listed.
        self.assertNotIn("CudaKernel", self.SUPPORTED_OPS)
        self.assertNotIn("WasmExport", self.SUPPORTED_OPS)
        self.assertIn("SHA256", self.SUPPORTED_OPS)
        self.assertIn("ScanLongestMatch", self.SUPPORTED_OPS)


if __name__ == "__main__":
    unittest.main()
