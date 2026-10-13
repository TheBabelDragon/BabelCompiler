# -*- coding: utf-8 -*-
"""Second workload: ROT13 via IR, VM, ISA."""

import unittest
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from babel.programs.rot13_ir import build_rot13_program, rot13_reference
from babel.interpreter import Interpreter
from babel.compiler import Compiler
from babel.vm import VM
from babel.isa import encode_program, decode_program


class TestRot13(unittest.TestCase):
    def setUp(self):
        self.prog = build_rot13_program()
        self.interp = Interpreter(self.prog)
        self.vm = VM(Compiler().compile_program(self.prog))

    def test_reference_oracle(self):
        self.assertEqual(rot13_reference("Hello"), "Uryyb")
        self.assertEqual(rot13_reference("Uryyb"), "Hello")

    def test_interpreter(self):
        for s in ["Hello", "ABC-xyz!", ""]:
            self.assertEqual(self.interp.call("rot13", s), rot13_reference(s))

    def test_vm(self):
        for s in ["Hello", "Test 123", ""]:
            self.assertEqual(self.vm.call("rot13", s), rot13_reference(s))

    def test_isa_roundtrip(self):
        blob = encode_program(Compiler().compile_program(self.prog))
        vm2 = VM(decode_program(blob))
        self.assertEqual(vm2.call("rot13", "Hello"), "Uryyb")

    def test_involution(self):
        s = "TheQuickBrownFox"
        self.assertEqual(self.vm.call("rot13", self.vm.call("rot13", s)), s)


if __name__ == "__main__":
    unittest.main()
