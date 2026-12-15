# -*- coding: utf-8 -*-
"""
BabelForge stack VM (Sprint 3 + Sprint 4 profiling).

Interprets ``CodeObject`` bytecode produced by ``babel.compiler``.
Must match the tree-IR interpreter (and therefore the reference oracle)
on all golden vectors.

Profiling is opt-in via ``profile=True`` or a ``ProfileCollector`` instance.
When disabled, execution paths are identical to the uninstrumented VM.
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional, Union

from .bytecode import (
    BytecodeError,
    Closure,
    CodeObject,
    Instruction,
    Op,
    verify_code,
)
from .profile import ProfileCollector


class VMError(Exception):
    pass


class Frame:
    __slots__ = ("code", "ip", "locals", "stack", "free")

    def __init__(
        self,
        code: CodeObject,
        locals_: List[Any],
        free: Optional[Dict[str, Any]] = None,
    ):
        self.code = code
        self.ip = 0
        self.locals = locals_
        self.stack: List[Any] = []
        self.free = free or {}


class VM:
    def __init__(
        self,
        functions: Optional[Dict[str, CodeObject]] = None,
        *,
        profile: Union[bool, ProfileCollector, None] = None,
    ):
        self.functions: Dict[str, CodeObject] = functions or {}
        self._builtins: Dict[str, Any] = {
            "__chars": lambda s: list(s),
        }
        if profile is True:
            self.profile: Optional[ProfileCollector] = ProfileCollector(enabled=True)
        elif isinstance(profile, ProfileCollector):
            self.profile = profile
        else:
            self.profile = None

    def register(self, name: str, code: CodeObject) -> None:
        self.functions[name] = code

    def call(self, name: str, *args: Any) -> Any:
        if name not in self.functions:
            raise VMError(f"unknown function {name!r}")
        code = self.functions[name]
        try:
            verify_code(code)
        except BytecodeError as e:
            raise VMError(f"invalid bytecode for {name!r}: {e}") from e
        if len(args) != code.param_count:
            raise VMError(
                f"{name}: expected {code.param_count} args, got {len(args)}"
            )
        locals_ = [None] * code.nlocals
        for i, a in enumerate(args):
            locals_[i] = a
        frame = Frame(code, locals_)
        if self.profile is not None and self.profile.enabled:
            self.profile.record_entry(name)
        return self._run(frame)

    def _run(self, frame: Frame) -> Any:
        code = frame.code
        prof = self.profile if (self.profile is not None and self.profile.enabled) else None
        fname = code.name
        while True:
            if frame.ip >= len(code.bytecode):
                raise VMError(f"ip out of range in {code.name}")
            instr = code.bytecode[frame.ip]
            frame.ip += 1
            op, arg = instr.op, instr.arg

            if prof is not None:
                prof.record_op(op, fname)

            if op is Op.LOAD_CONST:
                frame.stack.append(code.constants[arg])

            elif op is Op.LOAD_LOCAL:
                frame.stack.append(frame.locals[arg])

            elif op is Op.STORE_LOCAL:
                frame.locals[arg] = frame.stack.pop()

            elif op is Op.LOAD_GLOBAL:
                name = code.constants[arg]
                if name in self._builtins:
                    frame.stack.append(self._builtins[name])
                elif name in self.functions:
                    frame.stack.append(Closure(self.functions[name], {}))
                elif name in frame.free:
                    frame.stack.append(frame.free[name])
                else:
                    raise VMError(f"unbound global {name!r}")

            elif op is Op.POP:
                frame.stack.pop()

            elif op is Op.BUILD_TUPLE:
                if arg == 0:
                    frame.stack.append(())
                else:
                    items = frame.stack[-arg:]
                    del frame.stack[-arg:]
                    frame.stack.append(tuple(items))
                if prof is not None:
                    prof.record_collection_size(arg)

            elif op is Op.BUILD_LIST:
                if arg == 0:
                    frame.stack.append([])
                else:
                    items = frame.stack[-arg:]
                    del frame.stack[-arg:]
                    frame.stack.append(list(items))
                if prof is not None:
                    prof.record_collection_size(arg)

            elif op is Op.BUILD_MAP:
                n = arg
                if n == 0:
                    frame.stack.append({})
                else:
                    items = frame.stack[-2 * n :]
                    del frame.stack[-2 * n :]
                    m = {}
                    for i in range(n):
                        m[items[2 * i]] = items[2 * i + 1]
                    frame.stack.append(m)
                if prof is not None:
                    prof.record_collection_size(n)

            elif op is Op.GET:
                index = frame.stack.pop()
                container = frame.stack.pop()
                try:
                    frame.stack.append(container[index])
                except (IndexError, KeyError, TypeError) as e:
                    raise VMError(f"GET failed: {e}") from e

            elif op is Op.LEN:
                frame.stack.append(len(frame.stack.pop()))

            elif op is Op.CONCAT:
                parts = frame.stack.pop()
                frame.stack.append("".join(parts))

            elif op is Op.JOIN:
                parts = frame.stack.pop()
                sep = frame.stack.pop()
                frame.stack.append(sep.join(parts))

            elif op is Op.LOOKUP:
                default = frame.stack.pop()
                key = frame.stack.pop()
                mapping = frame.stack.pop()
                # Execute the mapping lookup exactly once. Profiling must
                # not introduce an extra get() / __getitem__ call.
                result = mapping.get(key, default)
                if prof is not None:
                    prof.record_map_lookup(mapping)
                    prof.record_type("LOOKUP:key", key)
                    prof.record_type("LOOKUP:result", result)
                frame.stack.append(result)

            elif op is Op.HAS_KEY:
                key = frame.stack.pop()
                mapping = frame.stack.pop()
                if prof is not None:
                    prof.record_map_lookup(mapping)
                    prof.record_type("HAS_KEY:key", key)
                frame.stack.append(key in mapping)

            elif op is Op.MAP_SEQ:
                fn = frame.stack.pop()
                seq = frame.stack.pop()
                # Sequence-length observation is independent of iteration
                # accounting and is best-effort (iterable may lack len()).
                if prof is not None:
                    try:
                        prof.record_seq_length(len(seq))
                    except TypeError:
                        pass
                out = []
                for x in seq:
                    # Count each *attempted* callback invocation before the
                    # call so a raising callback is still counted.
                    if prof is not None:
                        prof.record_map_seq_iteration()
                    out.append(self._call_value(fn, x))
                frame.stack.append(out)

            elif op is Op.FOLD:
                fn = frame.stack.pop()
                acc = frame.stack.pop()
                seq = frame.stack.pop()
                if prof is not None:
                    try:
                        prof.record_seq_length(len(seq))
                    except TypeError:
                        pass
                for x in seq:
                    if prof is not None:
                        prof.record_fold_iteration()
                    acc = self._call_value(fn, acc, x)
                frame.stack.append(acc)

            elif op is Op.UPPER:
                frame.stack.append(frame.stack.pop().upper())

            elif op is Op.SLICE:
                end = frame.stack.pop()
                start = frame.stack.pop()
                s = frame.stack.pop()
                frame.stack.append(s[start:end])

            elif op is Op.CHAR_AT:
                i = frame.stack.pop()
                s = frame.stack.pop()
                try:
                    frame.stack.append(s[i])
                except (IndexError, TypeError) as e:
                    raise VMError(f"CHAR_AT failed: {e}") from e

            elif op is Op.STR_EQ:
                b = frame.stack.pop()
                a = frame.stack.pop()
                frame.stack.append(a == b)

            elif op is Op.IS_EMPTY:
                frame.stack.append(len(frame.stack.pop()) == 0)

            elif op is Op.ADD:
                b = frame.stack.pop()
                a = frame.stack.pop()
                if prof is not None:
                    prof.record_type("ADD:a", a)
                    prof.record_type("ADD:b", b)
                frame.stack.append(a + b)

            elif op is Op.INT_TO_STR:
                frame.stack.append(str(frame.stack.pop()))

            elif op is Op.STR_TO_INT:
                raw = frame.stack.pop()
                try:
                    frame.stack.append(int(raw))
                except (ValueError, TypeError) as e:
                    raise VMError(f"STR_TO_INT failed for {raw!r}: {e}") from e

            elif op is Op.JUMP:
                frame.ip = arg

            elif op is Op.JUMP_IF_FALSE:
                cond = frame.stack.pop()
                taken = not cond
                if prof is not None:
                    prof.record_branch(taken)
                if taken:
                    frame.ip = arg

            elif op is Op.JUMP_IF_TRUE:
                cond = frame.stack.pop()
                taken = bool(cond)
                if prof is not None:
                    prof.record_branch(taken)
                if taken:
                    frame.ip = arg

            elif op is Op.NOT:
                frame.stack.append(not frame.stack.pop())

            elif op is Op.SCAN_LONGEST_MATCH:
                table = frame.stack.pop()
                text = frame.stack.pop()
                if prof is not None:
                    try:
                        prof.record_seq_length(len(text))
                    except TypeError:
                        pass
                    try:
                        prof.record_collection_size(len(table))
                    except TypeError:
                        pass
                frame.stack.append(self._scan_longest_match(text, table))

            elif op is Op.SHA256:
                s = frame.stack.pop()
                if prof is not None:
                    prof.record_sha256(s)
                frame.stack.append(
                    hashlib.sha256(s.encode("utf-8")).hexdigest()
                )

            elif op is Op.MAKE_CLOSURE:
                nested = code.code_pool[arg]
                free: Dict[str, Any] = {}
                for entry in nested.free_slots:
                    if not isinstance(entry, tuple) or len(entry) != 2:
                        raise VMError(
                            f"{nested.name}: free_slots entry must be "
                            f"(name, slot), got {entry!r}"
                        )
                    name, slot = entry
                    if not isinstance(name, str):
                        raise VMError(
                            f"{nested.name}: free_slots name must be str, "
                            f"got {name!r}"
                        )
                    if not isinstance(slot, int) or isinstance(slot, bool):
                        raise VMError(
                            f"{nested.name}: free_slots slot for {name!r} "
                            f"must be int, got {slot!r}"
                        )
                    if slot < 0 or slot >= len(frame.locals):
                        raise VMError(
                            f"{nested.name}: free_slots slot {slot} for "
                            f"{name!r} out of range "
                            f"(frame locals={len(frame.locals)})"
                        )
                    free[name] = frame.locals[slot]
                for name in self._free_names(nested):
                    if name not in free and name in frame.free:
                        free[name] = frame.free[name]
                if prof is not None:
                    prof.record_make_closure()
                frame.stack.append(Closure(nested, free))

            elif op is Op.CALL:
                n = arg
                if n == 0:
                    args = []
                    fn = frame.stack.pop()
                else:
                    args = frame.stack[-n:]
                    del frame.stack[-n:]
                    fn = frame.stack.pop()
                if prof is not None:
                    prof.record_call()
                result = self._call_value(fn, *args)
                frame.stack.append(result)

            elif op is Op.RETURN:
                if not frame.stack:
                    return None
                return frame.stack.pop()

            else:
                raise VMError(f"unknown opcode {op}")

    @staticmethod
    def _free_names(code: CodeObject) -> set:
        """Names loaded via LOAD_GLOBAL in *code* or any nested code_pool entry."""
        names: set = set()
        stack = [code]
        seen: set = set()
        while stack:
            c = stack.pop()
            if id(c) in seen:
                continue
            seen.add(id(c))
            for instr in c.bytecode:
                if instr.op is Op.LOAD_GLOBAL:
                    names.add(c.constants[instr.arg])
            stack.extend(c.code_pool)
        return names

    def _call_value(self, fn: Any, *args: Any) -> Any:
        if isinstance(fn, Closure):
            code = fn.code
            if len(args) != code.param_count:
                raise VMError(
                    f"{code.name}: expected {code.param_count} args, got {len(args)}"
                )
            locals_ = [None] * code.nlocals
            for i, a in enumerate(args):
                locals_[i] = a
            return self._run(Frame(code, locals_, free=fn.free))
        if callable(fn):
            return fn(*args)
        raise VMError(f"cannot call value of type {type(fn).__name__}")

    @staticmethod
    def _scan_longest_match(text: str, table: Dict[str, str]) -> str:
        keys = sorted(table.keys(), key=lambda k: (-len(k), k))
        out: List[str] = []
        i = 0
        n = len(text)
        while i < n:
            matched = False
            for k in keys:
                kl = len(k)
                if i + kl <= n and text[i : i + kl] == k:
                    out.append(table[k])
                    i += kl
                    matched = True
                    break
            if not matched:
                out.append(text[i])
                i += 1
        return "".join(out)
