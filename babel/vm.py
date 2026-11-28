# -*- coding: utf-8 -*-
"""
BabelCompiler stack VM (Sprint 3).

Interprets ``CodeObject`` bytecode produced by ``babel.compiler``.
Must match the tree-IR interpreter (and therefore the reference oracle)
on all golden vectors.
"""

from __future__ import annotations

import hashlib
from typing import Any, Callable, Dict, List, Optional

from .bytecode import Closure, CodeObject, Instruction, Op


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
    def __init__(self, functions: Optional[Dict[str, CodeObject]] = None):
        self.functions: Dict[str, CodeObject] = functions or {}
        self._builtins: Dict[str, Any] = {
            "__chars": lambda s: list(s),
        }

    def register(self, name: str, code: CodeObject) -> None:
        self.functions[name] = code

    def call(self, name: str, *args: Any) -> Any:
        if name not in self.functions:
            raise VMError(f"unknown function {name!r}")
        code = self.functions[name]
        if len(args) != code.param_count:
            raise VMError(
                f"{name}: expected {code.param_count} args, got {len(args)}"
            )
        locals_ = [None] * code.nlocals
        for i, a in enumerate(args):
            locals_[i] = a
        frame = Frame(code, locals_)
        return self._run(frame)

    def _run(self, frame: Frame) -> Any:
        code = frame.code
        while True:
            if frame.ip >= len(code.bytecode):
                raise VMError(f"ip out of range in {code.name}")
            instr = code.bytecode[frame.ip]
            frame.ip += 1
            op, arg = instr.op, instr.arg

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

            elif op is Op.BUILD_LIST:
                if arg == 0:
                    frame.stack.append([])
                else:
                    items = frame.stack[-arg:]
                    del frame.stack[-arg:]
                    frame.stack.append(list(items))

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

            elif op is Op.GET:
                index = frame.stack.pop()
                container = frame.stack.pop()
                frame.stack.append(container[index])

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
                frame.stack.append(mapping.get(key, default))

            elif op is Op.HAS_KEY:
                key = frame.stack.pop()
                mapping = frame.stack.pop()
                frame.stack.append(key in mapping)

            elif op is Op.MAP_SEQ:
                fn = frame.stack.pop()
                seq = frame.stack.pop()
                frame.stack.append([self._call_value(fn, x) for x in seq])

            elif op is Op.FOLD:
                fn = frame.stack.pop()
                acc = frame.stack.pop()
                seq = frame.stack.pop()
                for x in seq:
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
                frame.stack.append(s[i])

            elif op is Op.STR_EQ:
                b = frame.stack.pop()
                a = frame.stack.pop()
                frame.stack.append(a == b)

            elif op is Op.IS_EMPTY:
                frame.stack.append(len(frame.stack.pop()) == 0)

            elif op is Op.ADD:
                b = frame.stack.pop()
                a = frame.stack.pop()
                frame.stack.append(a + b)

            elif op is Op.INT_TO_STR:
                frame.stack.append(str(frame.stack.pop()))

            elif op is Op.STR_TO_INT:
                frame.stack.append(int(frame.stack.pop()))

            elif op is Op.JUMP:
                frame.ip = arg

            elif op is Op.JUMP_IF_FALSE:
                cond = frame.stack.pop()
                if not cond:
                    frame.ip = arg

            elif op is Op.JUMP_IF_TRUE:
                cond = frame.stack.pop()
                if cond:
                    frame.ip = arg

            elif op is Op.NOT:
                frame.stack.append(not frame.stack.pop())

            elif op is Op.SCAN_LONGEST_MATCH:
                table = frame.stack.pop()
                text = frame.stack.pop()
                frame.stack.append(self._scan_longest_match(text, table))

            elif op is Op.SHA256:
                s = frame.stack.pop()
                frame.stack.append(
                    hashlib.sha256(s.encode("utf-8")).hexdigest()
                )

            elif op is Op.MAKE_CLOSURE:
                nested = code.code_pool[arg]
                free: Dict[str, Any] = {}
                for instr in nested.bytecode:
                    if instr.op is Op.LOAD_GLOBAL:
                        name = nested.constants[instr.arg]
                        if name in frame.free:
                            free[name] = frame.free[name]
                        if name in frame.code.local_names:
                            idx = frame.code.local_names.index(name)
                            if idx < len(frame.locals):
                                free[name] = frame.locals[idx]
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
                result = self._call_value(fn, *args)
                frame.stack.append(result)

            elif op is Op.RETURN:
                if not frame.stack:
                    return None
                return frame.stack.pop()

            else:
                raise VMError(f"unknown opcode {op}")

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
        keys = sorted(table.keys(), key=len, reverse=True)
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
