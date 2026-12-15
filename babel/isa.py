# -*- coding: utf-8 -*-
"""
Babel ISA v0.1 — frozen encodings and binary codec (Sprint 5).

See ``spec/babel_isa.md``.
"""

from __future__ import annotations

import json
import struct
from enum import IntEnum, unique
from typing import Any, Dict, List, Optional, Tuple

from .bytecode import CodeObject, Instruction, Op


_FROZEN_SCALAR = {
    "LOAD_CONST": 1,
    "LOAD_LOCAL": 2,
    "STORE_LOCAL": 3,
    "LOAD_GLOBAL": 4,
    "POP": 5,
    "BUILD_TUPLE": 10,
    "BUILD_LIST": 11,
    "BUILD_MAP": 12,
    "GET": 13,
    "LEN": 14,
    "CONCAT": 15,
    "JOIN": 16,
    "LOOKUP": 20,
    "HAS_KEY": 21,
    "MAP_SEQ": 30,
    "FOLD": 31,
    "UPPER": 40,
    "SLICE": 41,
    "CHAR_AT": 42,
    "STR_EQ": 43,
    "IS_EMPTY": 44,
    "ADD": 50,
    "INT_TO_STR": 51,
    "STR_TO_INT": 52,
    "JUMP": 60,
    "JUMP_IF_FALSE": 61,
    "JUMP_IF_TRUE": 62,
    "NOT": 63,
    "SCAN_LONGEST_MATCH": 70,
    "SHA256": 71,
    "MAKE_CLOSURE": 80,
    "CALL": 81,
    "RETURN": 82,
}


def verify_scalar_freeze() -> None:
    """Raise if babel.bytecode.Op drifts from the frozen ISA table."""
    for name, num in _FROZEN_SCALAR.items():
        op = Op[name]
        if int(op) != num:
            raise RuntimeError(
                f"ISA freeze violation: {name} is {int(op)}, expected {num}"
            )


verify_scalar_freeze()


@unique
class VecOp(IntEnum):
    VLK = 100
    VHK = 101
    VMAP = 102
    VADD = 103
    VSEL = 104
    VSCAN = 105


MAGIC_FUNC = b"BBL0"
MAGIC_PROG = b"BBLP"
ISA_VERSION = "0.1"

TAG_INT = 0
TAG_STR = 1
TAG_BOOL = 2
TAG_NONE = 3
TAG_JSON = 4


class ISAError(Exception):
    pass


def encode_instruction(instr: Instruction) -> bytes:
    return struct.pack("<BI", int(instr.op), instr.arg & 0xFFFFFFFF)


def decode_instruction(data: bytes, offset: int = 0) -> Tuple[Instruction, int]:
    if offset + 5 > len(data):
        raise ISAError("truncated instruction")
    opcode, arg = struct.unpack_from("<BI", data, offset)
    try:
        op = Op(opcode)
    except ValueError as e:
        raise ISAError(f"unknown opcode {opcode}") from e
    return Instruction(op, arg), offset + 5


def encode_constant(value: Any) -> bytes:
    if value is None:
        return bytes([TAG_NONE])
    if isinstance(value, bool):
        return bytes([TAG_BOOL, 1 if value else 0])
    if isinstance(value, int) and not isinstance(value, bool):
        return bytes([TAG_INT]) + struct.pack("<q", value)
    if isinstance(value, str):
        raw = value.encode("utf-8")
        return bytes([TAG_STR]) + struct.pack("<I", len(raw)) + raw
    raw = json.dumps(value, ensure_ascii=False, default=str).encode("utf-8")
    return bytes([TAG_JSON]) + struct.pack("<I", len(raw)) + raw


def decode_constant(data: bytes, offset: int = 0) -> Tuple[Any, int]:
    if offset >= len(data):
        raise ISAError("truncated constant")
    tag = data[offset]
    offset += 1
    if tag == TAG_NONE:
        return None, offset
    if tag == TAG_BOOL:
        return bool(data[offset]), offset + 1
    if tag == TAG_INT:
        (val,) = struct.unpack_from("<q", data, offset)
        return val, offset + 8
    if tag == TAG_STR:
        (n,) = struct.unpack_from("<I", data, offset)
        offset += 4
        s = data[offset : offset + n].decode("utf-8")
        return s, offset + n
    if tag == TAG_JSON:
        (n,) = struct.unpack_from("<I", data, offset)
        offset += 4
        raw = data[offset : offset + n].decode("utf-8")
        return json.loads(raw), offset + n
    raise ISAError(f"unknown constant tag {tag}")


def _encode_free_slots(slots: List[Tuple[str, int]]) -> bytes:
    """Serialize free_slots as count + repeated (name_len, name_utf8, slot)."""
    parts = [struct.pack("<I", len(slots))]
    for name, slot in slots:
        nb = name.encode("utf-8")
        parts.append(struct.pack("<I", len(nb)))
        parts.append(nb)
        parts.append(struct.pack("<i", slot))
    return b"".join(parts)


def _decode_free_slots(
    data: bytes, offset: int
) -> Tuple[List[Tuple[str, int]], int]:
    if offset + 4 > len(data):
        raise ISAError("truncated free_slots count")
    (n,) = struct.unpack_from("<I", data, offset)
    offset += 4
    slots: List[Tuple[str, int]] = []
    for _ in range(n):
        if offset + 4 > len(data):
            raise ISAError("truncated free_slots name length")
        (name_len,) = struct.unpack_from("<I", data, offset)
        offset += 4
        name = data[offset : offset + name_len].decode("utf-8")
        offset += name_len
        if offset + 4 > len(data):
            raise ISAError("truncated free_slots slot")
        (slot,) = struct.unpack_from("<i", data, offset)
        offset += 4
        slots.append((name, slot))
    return slots, offset


def encode_code(code: CodeObject) -> bytes:
    name_bytes = code.name.encode("utf-8")
    const_blob = b"".join(encode_constant(c) for c in code.constants)
    nested_blob = b"".join(encode_code(n) for n in code.code_pool)
    instr_blob = b"".join(encode_instruction(i) for i in code.bytecode)
    free_blob = _encode_free_slots(list(code.free_slots))
    header = (
        MAGIC_FUNC
        + struct.pack("<I", len(name_bytes))
        + name_bytes
        + struct.pack(
            "<IIIII",
            code.nlocals,
            code.param_count,
            len(code.constants),
            len(code.code_pool),
            len(code.bytecode),
        )
    )
    # free_slots trail the bytecode so nested CodeObjects keep their captures
    # after ISA round-trip (required once MapLit hoisting introduces frees).
    return header + const_blob + nested_blob + instr_blob + free_blob


def decode_code(data: bytes, offset: int = 0) -> Tuple[CodeObject, int]:
    if data[offset : offset + 4] != MAGIC_FUNC:
        raise ISAError(
            f"bad function magic at {offset}: {data[offset:offset+4]!r}"
        )
    offset += 4
    (name_len,) = struct.unpack_from("<I", data, offset)
    offset += 4
    name = data[offset : offset + name_len].decode("utf-8")
    offset += name_len
    nlocals, param_count, nconst, ncode, ninstr = struct.unpack_from(
        "<IIIII", data, offset
    )
    offset += 20

    constants: List[Any] = []
    for _ in range(nconst):
        val, offset = decode_constant(data, offset)
        constants.append(val)

    code_pool: List[CodeObject] = []
    for _ in range(ncode):
        nested, offset = decode_code(data, offset)
        code_pool.append(nested)

    bytecode: List[Instruction] = []
    for _ in range(ninstr):
        instr, offset = decode_instruction(data, offset)
        bytecode.append(instr)

    free_slots, offset = _decode_free_slots(data, offset)

    code = CodeObject(
        name=name,
        bytecode=bytecode,
        constants=constants,
        code_pool=code_pool,
        nlocals=nlocals,
        param_count=param_count,
        free_slots=free_slots,
    )
    return code, offset


def encode_program(functions: Dict[str, CodeObject]) -> bytes:
    blobs = [encode_code(functions[name]) for name in sorted(functions)]
    return MAGIC_PROG + struct.pack("<I", len(blobs)) + b"".join(blobs)


def decode_program(data: bytes) -> Dict[str, CodeObject]:
    if data[:4] != MAGIC_PROG:
        raise ISAError(f"bad program magic: {data[:4]!r}")
    (nfuncs,) = struct.unpack_from("<I", data, 4)
    offset = 8
    result: Dict[str, CodeObject] = {}
    for _ in range(nfuncs):
        code, offset = decode_code(data, offset)
        result[code.name] = code
    return result


def instruction_size() -> int:
    return 5
