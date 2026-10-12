# -*- coding: utf-8 -*-
"""
ISA v0.1 compliance: freeze checks, binary round-trip, execute-after-decode.
"""

import unittest
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from reference.angelic_cipher import get_default_cipher
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.compiler import Compiler
from babel.vm import VM
from babel.bytecode import Op, Instruction, CodeObject
from babel.isa import (
    verify_scalar_freeze,
    encode_instruction,
    decode_instruction,
    encode_code,
    decode_code,
    encode_program,
    decode_program,
    VecOp,
    instruction_size,
    ISA_VERSION,
    MAGIC_FUNC,
    MAGIC_PROG,
)


class TestISAFreeze(unittest.TestCase):
    def test_scalar_opcodes_match_frozen_table(self):
        verify_scalar_freeze()

    def test_vector_opcodes_in_reserved_range(self):
        for op in VecOp:
            self.assertGreaterEqual(int(op), 100)
            self.assertLessEqual(int(op), 105)

    def test_instruction_width(self):
        self.assertEqual(instruction_size(), 5)

    def test_version(self):
        self.assertEqual(ISA_VERSION, "0.1")


class TestInstructionCodec(unittest.TestCase):
    def test_roundtrip_simple(self):
        for op in Op:
            instr = Instruction(op, 42)
            blob = encode_instruction(instr)
            self.assertEqual(len(blob), 5)
            decoded, next_off = decode_instruction(blob, 0)
            self.assertEqual(next_off, 5)
            self.assertEqual(decoded.op, op)
            self.assertEqual(decoded.arg, 42)

    def test_arg_zero(self):
        instr = Instruction(Op.RETURN, 0)
        blob = encode_instruction(instr)
        decoded, _ = decode_instruction(blob)
        self.assertEqual(decoded.op, Op.RETURN)
        self.assertEqual(decoded.arg, 0)


class TestCodeObjectCodec(unittest.TestCase):
    def test_roundtrip_minimal(self):
        code = CodeObject(
            name="nop",
            bytecode=[Instruction(Op.LOAD_CONST, 0), Instruction(Op.RETURN, 0)],
            constants=["hello"],
            nlocals=0,
            param_count=0,
        )
        blob = encode_code(code)
        self.assertTrue(blob.startswith(MAGIC_FUNC))
        decoded, end = decode_code(blob, 0)
        self.assertEqual(end, len(blob))
        self.assertEqual(decoded.name, "nop")
        self.assertEqual(decoded.constants, ["hello"])
        self.assertEqual(len(decoded.bytecode), 2)
        self.assertEqual(decoded.bytecode[0].op, Op.LOAD_CONST)
        self.assertEqual(decoded.bytecode[1].op, Op.RETURN)

    def test_roundtrip_with_nested(self):
        nested = CodeObject(
            name="<lambda>",
            bytecode=[Instruction(Op.LOAD_LOCAL, 0), Instruction(Op.RETURN, 0)],
            constants=[],
            nlocals=1,
            param_count=1,
        )
        outer = CodeObject(
            name="outer",
            bytecode=[
                Instruction(Op.MAKE_CLOSURE, 0),
                Instruction(Op.RETURN, 0),
            ],
            constants=[],
            code_pool=[nested],
            nlocals=0,
            param_count=0,
        )
        blob = encode_code(outer)
        decoded, _ = decode_code(blob, 0)
        self.assertEqual(len(decoded.code_pool), 1)
        self.assertEqual(decoded.code_pool[0].name, "<lambda>")
        self.assertEqual(decoded.code_pool[0].param_count, 1)


class TestProgramCodecAndExecute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = get_default_cipher()
        prog = build_angelic_cipher_program()
        cls.original = Compiler().compile_program(prog)
        cls.blob = encode_program(cls.original)
        cls.restored = decode_program(cls.blob)

    def test_program_magic(self):
        self.assertTrue(self.blob.startswith(MAGIC_PROG))

    def test_all_functions_restored(self):
        self.assertEqual(
            set(self.restored.keys()),
            set(self.original.keys()),
        )

    def test_execute_restored_transliterate(self):
        vm = VM(self.restored)
        for src in ["hello", "CH", "X", "שלום", ""]:
            heb = vm.call("transliterate", src)
            self.assertEqual(
                heb,
                self.ref.transliterate_english_to_hebrew(src),
                msg=f"transliterate mismatch for {src!r}",
            )

    def test_execute_restored_encode_decode(self):
        vm = VM(self.restored)
        for src in ["hello", "שלום", "A1B!", ""]:
            heb = self.ref.transliterate_english_to_hebrew(src)
            enc = vm.call("encode", heb)
            self.assertEqual(enc, self.ref.encode(heb))
            self.assertEqual(vm.call("decode", enc), heb)

    def test_execute_restored_checksum(self):
        vm = VM(self.restored)
        for src in ["hello", ""]:
            heb = self.ref.transliterate_english_to_hebrew(src)
            self.assertEqual(
                vm.call("checksum", heb),
                self.ref.checksum(heb),
            )

    def test_binary_stable_size_positive(self):
        self.assertGreater(len(self.blob), 100)


if __name__ == "__main__":
    unittest.main()
