# -*- coding: utf-8 -*-
"""
BabelForge stack VM (Sprint 3 + Sprint 4 profiling + Sprint 5 vector backend).

Interprets ``CodeObject`` bytecode produced by ``babel.compiler``.
Must match the tree-IR interpreter (and therefore the reference oracle)
on all golden vectors.

Profiling is opt-in via ``profile=True`` or a ``ProfileCollector`` instance.
When disabled, execution paths are identical to the uninstrumented VM.

Vector execution is opt-in via ``vector=True`` or a ``VectorEngine`` instance.
Scalar remains the default.  Unsupported or unsafe patterns fall back to
the scalar path so observable semantics are preserved.
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional, Tuple, Union

from .bytecode import (
    BytecodeError,
    Closure,
    CodeObject,
    Instruction,
    Op,
    verify_code,
)
from .profile import ProfileCollector
from .vector import VectorEngine, get_vector_engine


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


class _Unresolved:
    """Sentinel for unresolved pure loads during fusion analysis."""

    __slots__ = ()

    def __repr__(self) -> str:
        return "_UNRESOLVED"


_UNRESOLVED = _Unresolved()

# Key types with predictable built-in hashing / equality.  Custom classes
# and dict subclasses are rejected so fusion never claims equivalence for
# observable __hash__/__eq__/get/__contains__ overrides.
_SAFE_KEY_TYPES = (str, bytes, bytearray, int, float, bool, type(None))


def _is_safe_key_type(key: Any) -> bool:
    """True when *key* (and nested tuple elements) use built-in hash/eq."""
    t = type(key)
    if t in _SAFE_KEY_TYPES:
        return True
    if t is tuple:
        return all(_is_safe_key_type(x) for x in key)
    return False


def _keys_are_safe(keys: List[Any]) -> bool:
    return all(_is_safe_key_type(k) for k in keys)


class VM:
    def __init__(
        self,
        functions: Optional[Dict[str, CodeObject]] = None,
        *,
        profile: Union[bool, ProfileCollector, None] = None,
        vector: Union[bool, VectorEngine, None] = None,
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

        # Vector backend: opt-in.  Scalar is the default.
        if vector is True:
            self.vector_engine: Optional[VectorEngine] = get_vector_engine()
        elif isinstance(vector, VectorEngine):
            self.vector_engine = vector
        else:
            self.vector_engine = None

        # Observability counters (for tests / benchmarks).
        self._vector_fusion_hits = 0
        self._vector_fallback_count = 0

    @property
    def vector_enabled(self) -> bool:
        """True when a vector execution backend is active."""
        return self.vector_engine is not None

    @property
    def vector_backend_name(self) -> str:
        if self.vector_engine is None:
            return "scalar"
        return type(self.vector_engine).__name__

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
        prof = (
            self.profile
            if (self.profile is not None and self.profile.enabled)
            else None
        )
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
                # Sequence-length observation never calls user __len__.
                if prof is not None:
                    prof.record_seq_length_of(seq)
                out = self._map_seq(fn, seq, prof)
                frame.stack.append(out)

            elif op is Op.FOLD:
                fn = frame.stack.pop()
                acc = frame.stack.pop()
                seq = frame.stack.pop()
                if prof is not None:
                    prof.record_seq_length_of(seq)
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
                    prof.record_seq_length_of(text)
                    prof.record_collection_size_of(table)
                # Vector path only for exact dict + str; otherwise scalar.
                if (
                    self.vector_engine is not None
                    and type(table) is dict
                    and type(text) is str
                ):
                    frame.stack.append(
                        self.vector_engine.scan_longest_match(text, table)
                    )
                else:
                    if self.vector_engine is not None:
                        self._vector_fallback_count += 1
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

    # ------------------------------------------------------------------
    # MAP_SEQ + pure-lookup fusion
    # ------------------------------------------------------------------

    def _map_seq(
        self,
        fn: Any,
        seq: Any,
        prof: Optional[ProfileCollector],
    ) -> List[Any]:
        """
        Execute MAP_SEQ.  When the vector backend is enabled and *fn* is a
        proven-pure lookup closure over an exact ``dict`` with safe keys,
        and *seq* is an exact built-in sequence (list, tuple, or str), fuse
        into single-probe ``batch_lookup``.  Otherwise fall back to the
        scalar per-element path.

        Sequence-type eligibility is checked **before** materialization so
        generators, custom iterables, and list/tuple subclasses never have
        their iteration behaviour invoked ahead of the scalar path.
        """
        fused = None
        if self.vector_engine is not None and isinstance(fn, Closure):
            fused = self._try_pure_lookup_fusion(fn)

        if fused is not None:
            mapping, default, default_is_key = fused
            # Sequence type check first — no materialization of unsafe inputs.
            seq_t = type(seq)
            if seq_t not in (list, tuple, str):
                fused = None
            elif type(mapping) is not dict:
                fused = None
            else:
                # Safe to materialize: exact list/tuple/str have known iteration.
                keys: List[Any] = list(seq)
                if not _keys_are_safe(keys):
                    fused = None
                else:
                    if prof is not None:
                        for _ in keys:
                            prof.record_map_seq_iteration()
                        prof.record_map_lookup(mapping)
                    self._vector_fusion_hits += 1
                    if default_is_key:
                        # Identity default: one get(k, k) probe per key.
                        return [mapping.get(k, k) for k in keys]
                    return self.vector_engine.batch_lookup(
                        keys, mapping, default
                    )

        # Scalar path (also used when vector is disabled or fusion rejected).
        if self.vector_engine is not None:
            self._vector_fallback_count += 1
        out = []
        for x in seq:
            if prof is not None:
                prof.record_map_seq_iteration()
            out.append(self._call_value(fn, x))
        return out

    def _try_pure_lookup_fusion(
        self, fn: Closure
    ) -> Optional[Tuple[Any, Any, bool]]:
        """
        Conservative eligibility check for pure map-over-lookup fusion.

        Returns (mapping, default, default_is_key) when the closure body is
        proven equivalent to ``mapping.get(param0, default)`` with a fixed
        mapping and fixed default (or default == key).

        Requires ``type(mapping) is dict`` (not isinstance).  Returns None
        when safety cannot be proven.
        """
        code = fn.code
        if code.param_count != 1:
            return None
        bc = code.bytecode
        # Expect exactly 5 instructions: load map, load key, load def, LOOKUP, RETURN
        if len(bc) != 5:
            return None
        if bc[3].op is not Op.LOOKUP or bc[4].op is not Op.RETURN:
            return None

        mapping = self._resolve_pure_load(code, fn.free, bc[0], expect_dict=True)
        if mapping is None or mapping is _UNRESOLVED:
            return None
        # Exact dict only — subclasses with overridden get/__contains__ rejected.
        if type(mapping) is not dict:
            return None

        # Instruction 1 must load the single parameter (local 0).
        if bc[1].op is not Op.LOAD_LOCAL or bc[1].arg != 0:
            return None

        default_is_key = False
        default: Any = None
        if bc[2].op is Op.LOAD_LOCAL and bc[2].arg == 0:
            default_is_key = True
            default = None
        else:
            default = self._resolve_pure_load(
                code, fn.free, bc[2], expect_dict=False
            )
            if default is _UNRESOLVED:
                return None

        return (mapping, default, default_is_key)

    def _resolve_pure_load(
        self,
        code: CodeObject,
        free: Dict[str, Any],
        instr: Instruction,
        *,
        expect_dict: bool,
    ) -> Any:
        """Resolve a single pure load to a runtime value, or _UNRESOLVED."""
        if instr.op is Op.LOAD_CONST:
            if instr.arg < 0 or instr.arg >= len(code.constants):
                return _UNRESOLVED
            val = code.constants[instr.arg]
            if expect_dict and type(val) is not dict:
                return _UNRESOLVED
            return val
        if instr.op is Op.LOAD_GLOBAL:
            if instr.arg < 0 or instr.arg >= len(code.constants):
                return _UNRESOLVED
            name = code.constants[instr.arg]
            if not isinstance(name, str):
                return _UNRESOLVED
            if name in free:
                val = free[name]
                if expect_dict and type(val) is not dict:
                    return _UNRESOLVED
                return val
            return _UNRESOLVED
        return _UNRESOLVED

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
