#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BabelForge FPGA host loader (Sprint 8). See spec/fpga_bringup.md."""

from __future__ import annotations

import argparse
import struct
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

try:
    import serial
except ImportError:
    serial = None


def encode_imem_cmd(blob: bytes) -> bytes:
    return bytes([0x01]) + struct.pack("<H", len(blob)) + blob


def encode_table_cmd(idx: int, key: int, value: int) -> bytes:
    return bytes([0x02, idx & 0xFF, key & 0xFF]) + struct.pack("<I", value & 0xFFFFFFFF)


def encode_const_cmd(idx: int, value: int) -> bytes:
    return bytes([0x03, idx & 0x1F]) + struct.pack("<I", value & 0xFFFFFFFF)


def encode_start() -> bytes:
    return bytes([0x04])


def encode_status() -> bytes:
    return bytes([0x05])


def encode_vbuf_cmd(addr: int, value: int) -> bytes:
    return bytes([0x06]) + struct.pack("<H", addr & 0xFFFF) + struct.pack("<I", value & 0xFFFFFFFF)


class FPGAHost:
    def __init__(self, port: str, baud: int = 115200, timeout: float = 2.0):
        if serial is None:
            raise RuntimeError("pyserial not installed (pip install pyserial)")
        self.ser = serial.Serial(port, baud, timeout=timeout)

    def close(self) -> None:
        self.ser.close()

    def write(self, data: bytes) -> None:
        self.ser.write(data)
        self.ser.flush()

    def read_exact(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self.ser.read(n - len(buf))
            if not chunk:
                raise TimeoutError(f"UART timeout, got {len(buf)}/{n} bytes")
            buf += chunk
        return buf

    def load_imem(self, blob: bytes) -> None:
        self.write(encode_imem_cmd(blob))

    def load_table(self, idx: int, key: int, value: int) -> None:
        self.write(encode_table_cmd(idx, key, value))

    def load_const(self, idx: int, value: int) -> None:
        self.write(encode_const_cmd(idx, value))

    def start(self) -> None:
        self.write(encode_start())

    def status(self):
        self.write(encode_status())
        resp = self.read_exact(5)
        st = resp[0]
        result = struct.unpack_from("<I", resp, 1)[0]
        return bool(st & 1), bool(st & 2), result

    def smoke_add(self) -> int:
        self.load_const(0, 3)
        self.load_const(1, 4)
        self.start()
        time.sleep(0.05)
        done, err, result = self.status()
        print(f"smoke: done={done} error={err} result={result}")
        return result


def build_cipher_blob() -> bytes:
    from babel.programs.angelic_cipher_ir import build_angelic_cipher_program
    from babel.compiler import Compiler
    from babel.isa import encode_program

    codes = Compiler().compile_program(build_angelic_cipher_program())
    return encode_program(codes)


def load_english_tables(host: FPGAHost) -> None:
    samples = [("A", 1), ("B", 2), ("C", 3), ("H", 8)]
    for i, (ch, val) in enumerate(samples):
        host.load_table(i, ord(ch), val)
    print(f"loaded {len(samples)} table entries")


def main() -> None:
    ap = argparse.ArgumentParser(description="BabelForge FPGA loader")
    ap.add_argument("port", help="Serial port, e.g. /dev/ttyUSB1")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--program", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--baud", type=int, default=115200)
    args = ap.parse_args()

    host = FPGAHost(args.port, args.baud)
    try:
        if args.program:
            blob = build_cipher_blob()
            print(f"BBLP size: {len(blob)} bytes")
            host.load_imem(blob)
            print("IMEM loaded")
        if args.tables:
            load_english_tables(host)
        if args.smoke:
            host.smoke_add()
        if args.run:
            host.start()
            time.sleep(0.1)
            done, err, result = host.status()
            print(f"run: done={done} error={err} result=0x{result:08x}")
    finally:
        host.close()


if __name__ == "__main__":
    main()
