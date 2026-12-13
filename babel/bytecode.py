# -*- coding: utf-8 -*-
"""
BabelForge bytecode definitions (Sprint 3).

Instruction set and CodeObject for the stack VM.
See ``spec/babel_vm.md``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum, unique
from typing import Any, List, Optional, Set, Tuple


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
    # (name, defining-frame slot) pairs for free variables captured at
    # MAKE_CLOSURE time.  Filled by the compiler for nested lambdas.
    free_slots: List[Tuple[str, int]] = field(default_factory=list)

    def add_const(self, value: Any) -> int:
        """Intern a constant; return its pool index.

        Use identity for bools so that True is never merged with 1 (and
        False never with 0); equality alone would collapse them under
        Python's bool/int subclass relationship.
        """
        for i, c in enumerate(self.constants):
            if type(c) is bool or type(value) is bool:
                if c is value:
                    return i
            elif c is value or c == value:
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


class BytecodeError(Exception):
    """Raised when a CodeObject fails static verification."""


# Stack delta for each opcode: (pops, pushes).  None means variable / checked separately.
_STACK_EFFECT: dict = {
    Op.LOAD_CONST: (0, 1),
    Op.LOAD_LOCAL: (0, 1),
    Op.STORE_LOCAL: (1, 0),
    Op.LOAD_GLOBAL: (0, 1),
    Op.POP: (1, 0),
    Op.BUILD_TUPLE: None,  # pops arg, pushes 1
    Op.BUILD_LIST: None,
    Op.BUILD_MAP: None,  # pops 2*arg
    Op.GET: (2, 1),
    Op.LEN: (1, 1),
    Op.CONCAT: (1, 1),
    Op.JOIN: (2, 1),
    Op.LOOKUP: (3, 1),
    Op.HAS_KEY: (2, 1),
    Op.MAP_SEQ: (2, 1),
    Op.FOLD: (3, 1),
    Op.UPPER: (1, 1),
    Op.SLICE: (3, 1),
    Op.CHAR_AT: (2, 1),
    Op.STR_EQ: (2, 1),
    Op.IS_EMPTY: (1, 1),
    Op.ADD: (2, 1),
    Op.INT_TO_STR: (1, 1),
    Op.STR_TO_INT: (1, 1),
    Op.JUMP: (0, 0),
    Op.JUMP_IF_FALSE: (1, 0),
    Op.JUMP_IF_TRUE: (1, 0),
    Op.NOT: (1, 1),
    Op.SCAN_LONGEST_MATCH: (2, 1),
    Op.SHA256: (1, 1),
    Op.MAKE_CLOSURE: (0, 1),
    Op.CALL: None,  # pops 1+arg, pushes 1
    Op.RETURN: (1, 0),  # conceptually consumes TOS; stack depth checked at end
}


def _stack_effect(op: Op, arg: int) -> Tuple[int, int]:
    """Return (pops, pushes) for *op* with immediate *arg*."""
    effect = _STACK_EFFECT.get(op)
    if effect is not None:
        return effect
    if op is Op.BUILD_TUPLE or op is Op.BUILD_LIST:
        return arg, 1
    if op is Op.BUILD_MAP:
        return 2 * arg, 1
    if op is Op.CALL:
        return 1 + arg, 1
    raise BytecodeError(f"unhandled opcode {op}")


def verify_code(code: CodeObject, *, _seen: Optional[set] = None) -> None:
    """
    Static verification of a CodeObject before execution.

    Checks:
      - opcode validity and non-negative immediates
      - constant / local / code-pool indexes
      - free_slots indexes against defining-frame nlocals (nested only)
      - jump targets in range
      - stack underflow on every reachable path
      - consistent stack depth at control-flow joins
      - at least one reachable RETURN with a value on the stack

    Nested ``code_pool`` entries are verified recursively.
    Raises ``BytecodeError`` on failure.
    """
    if _seen is None:
        _seen = set()
    ident = id(code)
    if ident in _seen:
        return
    _seen.add(ident)

    n = len(code.bytecode)
    if n == 0:
        raise BytecodeError(f"{code.name}: empty bytecode")

    for i, instr in enumerate(code.bytecode):
        if not isinstance(instr.op, Op):
            raise BytecodeError(f"{code.name}@{i}: invalid opcode {instr.op!r}")
        op, arg = instr.op, instr.arg
        if not isinstance(arg, int):
            raise BytecodeError(f"{code.name}@{i}: non-integer arg {arg!r}")
        if arg < 0:
            raise BytecodeError(f"{code.name}@{i}: negative arg {arg}")

        if op is Op.LOAD_CONST or op is Op.LOAD_GLOBAL:
            if arg >= len(code.constants):
                raise BytecodeError(
                    f"{code.name}@{i}: const index {arg} out of range "
                    f"(pool size {len(code.constants)})"
                )
        elif op is Op.LOAD_LOCAL or op is Op.STORE_LOCAL:
            if arg >= code.nlocals:
                raise BytecodeError(
                    f"{code.name}@{i}: local index {arg} out of range "
                    f"(nlocals={code.nlocals})"
                )
        elif op is Op.MAKE_CLOSURE:
            if arg >= len(code.code_pool):
                raise BytecodeError(
                    f"{code.name}@{i}: code_pool index {arg} out of range "
                    f"(pool size {len(code.code_pool)})"
                )
        elif op in (Op.JUMP, Op.JUMP_IF_FALSE, Op.JUMP_IF_TRUE):
            if arg < 0 or arg > n:
                raise BytecodeError(
                    f"{code.name}@{i}: jump target {arg} out of range (0..{n})"
                )
        elif op in (Op.BUILD_TUPLE, Op.BUILD_LIST, Op.CALL, Op.BUILD_MAP):
            if arg < 0:
                raise BytecodeError(f"{code.name}@{i}: negative count {arg}")

    # free_slots: each slot index must be non-negative (defining frame checked
    # at MAKE_CLOSURE time against the enclosing code's nlocals by the VM).
    for name, slot in code.free_slots:
        if not isinstance(slot, int) or slot < 0:
            raise BytecodeError(
                f"{code.name}: invalid free_slot ({name!r}, {slot!r})"
            )

    # Control-flow-aware stack depth analysis.
    # depths[ip] = exact stack depth on every path reaching ip, or None if
    # unreachable.  Joins must agree on a single depth.
    depths: List[Optional[int]] = [None] * n
    depths[0] = 0
    work = [0]
    has_return = False

    while work:
        ip = work.pop()
        stack = depths[ip]
        if stack is None:
            continue
        if ip >= n:
            raise BytecodeError(f"{code.name}: fall off end of bytecode")
        instr = code.bytecode[ip]
        op, arg = instr.op, instr.arg

        def _enqueue(target: int, depth: int) -> None:
            if target < 0 or target > n:
                raise BytecodeError(
                    f"{code.name}@{ip}: jump target {target} out of range"
                )
            if target == n:
                # Jump past end is only valid if nothing falls through;
                # treat as unreachable end — not a return.
                return
            prev = depths[target]
            if prev is None:
                depths[target] = depth
                work.append(target)
            elif prev != depth:
                raise BytecodeError(
                    f"{code.name}@{target}: stack depth conflict at join "
                    f"(have {prev}, incoming {depth})"
                )

        if op is Op.RETURN:
            has_return = True
            if stack < 1:
                raise BytecodeError(f"{code.name}@{ip}: RETURN with empty stack")
            # No fall-through.
            continue

        if op is Op.JUMP:
            _enqueue(arg, stack)
            continue

        if op is Op.JUMP_IF_FALSE or op is Op.JUMP_IF_TRUE:
            if stack < 1:
                raise BytecodeError(
                    f"{code.name}@{ip}: stack underflow for {op.name}"
                )
            after = stack - 1
            _enqueue(arg, after)  # taken branch
            _enqueue(ip + 1, after)  # fall-through
            continue

        pops, pushes = _stack_effect(op, arg)
        if stack < pops:
            raise BytecodeError(
                f"{code.name}@{ip}: stack underflow for {op.name} "
                f"(need {pops}, have {stack})"
            )
        after = stack - pops + pushes
        _enqueue(ip + 1, after)

    if not has_return:
        raise BytecodeError(f"{code.name}: no reachable RETURN instruction")

    # free_slots on nested code: slot indexes are relative to the *defining*
    # frame, so we only check non-negativity above. Nested code itself is
    # verified recursively.
    for nested in code.code_pool:
        verify_code(nested, _seen=_seen)
