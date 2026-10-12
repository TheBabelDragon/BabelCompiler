# -*- coding: utf-8 -*-
"""ASIC tape-in compliance checks (Sprint 9)."""

import unittest
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from babel.isa import verify_scalar_freeze, ISA_VERSION, encode_program
from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
from babel.compiler import Compiler
from babel.memory import DEFAULT_IMEM_BYTES


class TestASICChecklist(unittest.TestCase):
    def test_isa_version_frozen(self):
        self.assertEqual(ISA_VERSION, "0.1")

    def test_scalar_opcodes_frozen(self):
        verify_scalar_freeze()

    def test_cipher_blob_fits_imem(self):
        codes = Compiler().compile_program(build_angelic_cipher_program())
        blob = encode_program(codes)
        self.assertLessEqual(len(blob), DEFAULT_IMEM_BYTES)
        self.assertLess(len(blob), 8192)

    def test_rtl_sources_present(self):
        rtl = _REPO_ROOT / "rtl" / "src"
        for name in [
            "babel_pkg.sv", "babel_core.sv", "stack_core.sv", "vector_unit.sv",
            "decoder.sv", "imem.sv", "scratchpad.sv", "table_rom.sv",
            "vbuf.sv", "host_if.sv",
        ]:
            self.assertTrue((rtl / name).is_file(), msg=f"missing {name}")

    def test_asic_artifacts_present(self):
        self.assertTrue((_REPO_ROOT / "spec" / "asic_prep.md").is_file())
        self.assertTrue((_REPO_ROOT / "asic" / "constraints.sdc").is_file())
        self.assertTrue((_REPO_ROOT / "asic" / "synth.tcl").is_file())

    def test_fpga_path_present(self):
        self.assertTrue((_REPO_ROOT / "fpga" / "ice40" / "babel_fpga_top.sv").is_file())
        self.assertTrue((_REPO_ROOT / "fpga" / "host" / "loader.py").is_file())


if __name__ == "__main__":
    unittest.main()
