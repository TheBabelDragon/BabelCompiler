# -*- coding: utf-8 -*-
"""
BabelForge bytecode definitions (Sprint 3).

Instruction set and CodeObject for the stack VM.
See ``spec/babel_vm.md``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum, unique
from typing import Any, List, Optional, Tuple


@unique
class Op(IntEnum):
    # Constants & locals
    LOAD_CONST = 1
    LOAD_LOCAL = 2
    STORE_LOCAL = 3
    LOAD_GLOBAL = 4
    POP = 5

    # Structured data
    BUILD_TUPLE = 10
    BUILD_LIST = 11
    BUILD_MAP = 12
    GET = 13
    LEN = 14
    CONCAT = 15
    JOIN = 16

    # Maps
    LOOKUP = 20
    HAS_KEY = 21

    # Sequence
    MAP_SEQ = 30
    FOLD = 31

    # Strings
    UPPER = 40
    SLICE = 41
    CHAR_AT = 42
    STR_EQ = 43
    IS_EMPTY = 44

    # Arithmetic / conversion
    ADD = 50
    INT_TO_STR = 51
    STR_TO_INT = 52

    # Control
    JUMP = 60
    JUMP_IF_FALSE = 61
    JUMP_IF_TRUE = 62
    NOT = 63

    # Domain
    SCAN_LONGEST_MATCH = 70
    SHA256 = 71

    # Calls
    MAKE_CLOSURE = 80
    CALL = 81
    RETURN = 82


@dataclass(frozen=True)
class Instruction:
    op: Op
    arg: int = 0  # immediate: const index, local index, arity, jump offset, …

    def __repr__(self) -> str:
        return f"{self.op.name}({self.arg})" if self.arg else self.op.name


@dataclass
class CodeObject:
    name: str
    bytecode: List[Instruction] = field(default_factory=list)
    constants: List[Any] = field(default_factory=list)
    code_pool: List["CodeObject"] = field(default_factory=list)
    nlocals: int = 0
    param_count: int = 0
    local_names: List[str] = field(default_factory=list)

    def add_const(self, value: Any) -> int:
        """Intern a constant; return its pool index."""
        for i, c in enumerate(self.constants):
            if c is value or c == value:
                return i
        self.constants.append(value)
        return len(self.constants) - 1

    def emit(self, op: Op, arg: int = 0) -> int:
        """Append an instruction; return its index (for jump patching)."""
        self.bytecode.append(Instruction(op, arg))
        return len(self.bytecode) - 1

    def patch(self, index: int, arg: int) -> None:
        old = self.bytecode[index]
        self.bytecode[index] = Instruction(old.op, arg)


@dataclass
class Closure:
    """Runtime function value: code + captured free variables."""
    code: CodeObject
    free: dict  # name → value

    def __repr__(self) -> str:
        return f"<Closure {self.code.name}>"
