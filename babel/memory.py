# -*- coding: utf-8 -*-
"""
Memory hierarchy reference model (Sprint 6).

Logical address spaces for Babel ISA v0.1, sized for the Angelic Cipher.
See ``spec/memory_hierarchy.md``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .isa import decode_program, MAGIC_PROG


DEFAULT_IMEM_BYTES = 8 * 1024
DEFAULT_SCRATCH_WORDS = 256
DEFAULT_VECTOR_ELEMS = 1024


@dataclass
class FrameRecord:
    return_pc: int
    stack_top: int
    locals_snapshot: List[Any]


@dataclass
class MemorySystem:
    """
    Five-space memory model: I (imem), C (const/tables), S (scratch),
    V (vector regions), H (host in/out).
    """

    imem: bytearray = field(
        default_factory=lambda: bytearray(DEFAULT_IMEM_BYTES)
    )
    const: Dict[str, Any] = field(default_factory=dict)
    scratch: List[Any] = field(
        default_factory=lambda: [None] * DEFAULT_SCRATCH_WORDS
    )
    vector: Dict[str, List[Any]] = field(default_factory=dict)
    host_in: bytes = b""
    host_out: Any = None
    frame_stack: List[FrameRecord] = field(default_factory=list)

    imem_used: int = 0
    stack_top: int = 0
    nlocals: int = 0
    program: Dict[str, Any] = field(default_factory=dict)

    def reset(self) -> None:
        self.scratch = [None] * len(self.scratch)
        self.vector = {}
        self.host_in = b""
        self.host_out = None
        self.frame_stack.clear()
        self.stack_top = 0
        self.nlocals = 0

    def load_program(self, blob: bytes) -> None:
        if not blob.startswith(MAGIC_PROG):
            raise ValueError("not a BBLP program blob")
        if len(blob) > len(self.imem):
            raise ValueError(
                f"program {len(blob)} bytes exceeds IMEM {len(self.imem)}"
            )
        self.imem[:] = b"\x00" * len(self.imem)
        self.imem[: len(blob)] = blob
        self.imem_used = len(blob)
        self.program = decode_program(blob)

    def load_tables(self, tables: Dict[str, Any]) -> None:
        self.const.update(tables)

    def alloc_frame(self, nlocals: int) -> None:
        self.nlocals = nlocals
        self.stack_top = nlocals

    def local_read(self, idx: int) -> Any:
        if idx < 0 or idx >= self.nlocals:
            raise IndexError(f"local {idx} out of range")
        return self.scratch[idx]

    def local_write(self, idx: int, value: Any) -> None:
        if idx < 0 or idx >= self.nlocals:
            raise IndexError(f"local {idx} out of range")
        self.scratch[idx] = value

    def push(self, value: Any) -> None:
        if self.stack_top >= len(self.scratch):
            raise OverflowError("scalar scratchpad overflow")
        self.scratch[self.stack_top] = value
        self.stack_top += 1

    def pop(self) -> Any:
        if self.stack_top <= self.nlocals:
            raise IndexError("scalar stack underflow")
        self.stack_top -= 1
        val = self.scratch[self.stack_top]
        self.scratch[self.stack_top] = None
        return val

    def push_frame(self, return_pc: int) -> None:
        self.frame_stack.append(
            FrameRecord(
                return_pc=return_pc,
                stack_top=self.stack_top,
                locals_snapshot=list(self.scratch[: self.nlocals]),
            )
        )

    def pop_frame(self) -> FrameRecord:
        if not self.frame_stack:
            raise IndexError("frame stack underflow")
        rec = self.frame_stack.pop()
        for i, v in enumerate(rec.locals_snapshot):
            self.scratch[i] = v
        self.stack_top = rec.stack_top
        return rec

    def v_alloc(self, name: str, length: int, fill: Any = None) -> None:
        if length > DEFAULT_VECTOR_ELEMS:
            raise ValueError(
                f"vector region {name} length {length} exceeds capacity"
            )
        self.vector[name] = [fill] * length

    def v_write(self, name: str, data: List[Any]) -> None:
        if len(data) > DEFAULT_VECTOR_ELEMS:
            raise ValueError(f"vector region {name} too large")
        self.vector[name] = list(data)

    def v_read(self, name: str) -> List[Any]:
        if name not in self.vector:
            raise KeyError(f"vector region {name!r} not allocated")
        return self.vector[name]

    def host_write_in(self, data) -> None:
        if isinstance(data, str):
            data = data.encode("utf-8")
        self.host_in = data

    def host_read_in_text(self) -> str:
        return self.host_in.decode("utf-8")

    def host_write_out(self, value: Any) -> None:
        self.host_out = value

    def host_read_out(self) -> Any:
        return self.host_out

    def footprint(self) -> Dict[str, int]:
        v_elems = sum(len(r) for r in self.vector.values())
        return {
            "imem_bytes": self.imem_used,
            "imem_capacity": len(self.imem),
            "scratch_words_used": self.stack_top,
            "scratch_capacity": len(self.scratch),
            "vector_elements": v_elems,
            "vector_capacity": DEFAULT_VECTOR_ELEMS,
            "tables": len(self.const),
            "frames": len(self.frame_stack),
        }
