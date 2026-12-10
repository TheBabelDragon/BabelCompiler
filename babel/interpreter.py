# -*- coding: utf-8 -*-
"""
Reference interpreter for Babel IR (Sprint 2).

Evaluates the tree IR defined in ``babel.ir`` under a call-by-value
semantics.  Must match the Angelic Cipher golden tests when running
the lowered program in ``babel.programs.angelic_cipher_ir``.
"""

from __future__ import annotations

import hashlib
from typing import Any, Callable, Dict, List, Optional, Tuple

from .ir import (
    Add,
    And,
    Call,
    CharAt,
    Concat,
    Const,
    Expr,
    Fold,
    FunctionDef,
    Get,
    HasKey,
    If,
    IntToStr,
    IsEmpty,
    Join,
    Lambda,
    Len,
    Let,
    ListExpr,
    Lookup,
    MapLit,
    MapSeq,
    Not,
    Or,
    Program,
    SHA256,
    ScanLongestMatch,
    Slice,
    StrEq,
    StrToInt,
    TupleExpr,
    Upper,
    Var,
)


class EvalError(Exception):
    """Raised on unbound variables, type mismatches, or other eval failures."""


class Interpreter:
    def __init__(self, program: Optional[Program] = None):
        self.program = program
        self._fn_cache: Dict[str, FunctionDef] = {}
        if program is not None:
            for f in program.functions:
                self._fn_cache[f.name] = f
        # Built-in intrinsics available to every program.
        # __chars : String → List[String]  (Sprint-2 host bridge)
        self._builtins: Dict[str, Any] = {
            "__chars": lambda s: list(s),
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def eval(self, expr: Expr, env: Optional[Dict[str, Any]] = None) -> Any:
        return self._eval(expr, env or {})

    def call(self, name: str, *args: Any) -> Any:
        if name not in self._fn_cache:
            raise EvalError(f"unknown function {name!r}")
        fn = self._fn_cache[name]
        if len(args) != len(fn.params):
            raise EvalError(
                f"{name}: expected {len(fn.params)} args, got {len(args)}"
            )
        env = {pname: arg for (pname, _), arg in zip(fn.params, args)}
        # Make all top-level functions and builtins visible
        for fname, fdef in self._fn_cache.items():
            env[fname] = self._make_callable(fdef)
        env.update(self._builtins)
        return self._eval(fn.body, env)

    # ------------------------------------------------------------------
    # Core evaluator
    # ------------------------------------------------------------------

    def _eval(self, expr: Expr, env: Dict[str, Any]) -> Any:
        if isinstance(expr, Const):
            return expr.value

        if isinstance(expr, Var):
            if expr.name not in env:
                raise EvalError(f"unbound variable {expr.name!r}")
            return env[expr.name]

        if isinstance(expr, Let):
            val = self._eval(expr.value, env)
            new_env = dict(env)
            new_env[expr.name] = val
            return self._eval(expr.body, new_env)

        if isinstance(expr, TupleExpr):
            return tuple(self._eval(e, env) for e in expr.elems)

        if isinstance(expr, ListExpr):
            return [self._eval(e, env) for e in expr.elems]

        if isinstance(expr, Get):
            container = self._eval(expr.container, env)
            index = self._eval(expr.index, env)
            try:
                return container[index]
            except (IndexError, KeyError, TypeError) as e:
                raise EvalError(f"Get failed: {e}") from e

        if isinstance(expr, Len):
            return len(self._eval(expr.value, env))

        if isinstance(expr, Concat):
            parts = self._eval(expr.parts, env)
            return "".join(parts)

        if isinstance(expr, Join):
            sep = self._eval(expr.sep, env)
            parts = self._eval(expr.parts, env)
            return sep.join(parts)

        if isinstance(expr, MapLit):
            result = {}
            for k_expr, v_expr in expr.pairs:
                k = self._eval(k_expr, env)
                v = self._eval(v_expr, env)
                result[k] = v
            return result

        if isinstance(expr, Lookup):
            mapping = self._eval(expr.mapping, env)
            key = self._eval(expr.key, env)
            default = self._eval(expr.default, env)
            return mapping.get(key, default)

        if isinstance(expr, HasKey):
            mapping = self._eval(expr.mapping, env)
            key = self._eval(expr.key, env)
            return key in mapping

        if isinstance(expr, MapSeq):
            seq = self._eval(expr.seq, env)
            fn = self._eval(expr.fn, env)
            return [fn(x) for x in seq]

        if isinstance(expr, Fold):
            seq = self._eval(expr.seq, env)
            acc = self._eval(expr.init, env)
            fn = self._eval(expr.fn, env)
            for x in seq:
                acc = fn(acc, x)
            return acc

        if isinstance(expr, Upper):
            return self._eval(expr.value, env).upper()

        if isinstance(expr, Slice):
            s = self._eval(expr.value, env)
            start = self._eval(expr.start, env)
            end = self._eval(expr.end, env)
            return s[start:end]

        if isinstance(expr, CharAt):
            s = self._eval(expr.value, env)
            i = self._eval(expr.index, env)
            try:
                return s[i]
            except (IndexError, TypeError) as e:
                raise EvalError(f"CharAt failed: {e}") from e

        if isinstance(expr, StrEq):
            return self._eval(expr.left, env) == self._eval(expr.right, env)

        if isinstance(expr, IsEmpty):
            return len(self._eval(expr.value, env)) == 0

        if isinstance(expr, Add):
            return self._eval(expr.left, env) + self._eval(expr.right, env)

        if isinstance(expr, IntToStr):
            return str(self._eval(expr.value, env))

        if isinstance(expr, StrToInt):
            raw = self._eval(expr.value, env)
            try:
                return int(raw)
            except (ValueError, TypeError) as e:
                raise EvalError(f"StrToInt failed for {raw!r}: {e}") from e

        if isinstance(expr, If):
            cond = self._eval(expr.cond, env)
            if cond:
                return self._eval(expr.then_branch, env)
            return self._eval(expr.else_branch, env)

        if isinstance(expr, And):
            left = self._eval(expr.left, env)
            if not left:
                return False
            return bool(self._eval(expr.right, env))

        if isinstance(expr, Or):
            left = self._eval(expr.left, env)
            if left:
                return True
            return bool(self._eval(expr.right, env))

        if isinstance(expr, Not):
            return not self._eval(expr.value, env)

        if isinstance(expr, ScanLongestMatch):
            text = self._eval(expr.text, env)
            table = self._eval(expr.table, env)
            return self._scan_longest_match(text, table)

        if isinstance(expr, SHA256):
            s = self._eval(expr.value, env)
            return hashlib.sha256(s.encode("utf-8")).hexdigest()

        if isinstance(expr, Lambda):
            return self._make_lambda(expr, env)

        if isinstance(expr, Call):
            fn = self._eval(expr.fn, env)
            args = [self._eval(a, env) for a in expr.args]
            if not callable(fn):
                raise EvalError(f"Call target is not callable: {type(fn).__name__}")
            return fn(*args)

        raise EvalError(f"cannot evaluate expression of type {type(expr).__name__}")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _make_callable(self, fdef: FunctionDef) -> Callable:
        def wrapper(*args: Any) -> Any:
            if len(args) != len(fdef.params):
                raise EvalError(
                    f"{fdef.name}: expected {len(fdef.params)} args, got {len(args)}"
                )
            env: Dict[str, Any] = {
                pname: arg for (pname, _), arg in zip(fdef.params, args)
            }
            for fname, other in self._fn_cache.items():
                env[fname] = self._make_callable(other)
            env.update(self._builtins)
            return self._eval(fdef.body, env)

        wrapper.__name__ = fdef.name
        return wrapper

    def _make_lambda(self, lam: Lambda, env: Dict[str, Any]) -> Callable:
        def wrapper(*args: Any) -> Any:
            if len(args) != len(lam.params):
                raise EvalError(
                    f"lambda: expected {len(lam.params)} args, got {len(args)}"
                )
            new_env = dict(env)
            for name, arg in zip(lam.params, args):
                new_env[name] = arg
            return self._eval(lam.body, new_env)

        return wrapper

    @staticmethod
    def _scan_longest_match(text: str, table: Dict[str, str]) -> str:
        """
        Left-to-right longest-match scan.
        Keys in *table* are tried longest-first at each position.
        Equal-length keys are ordered lexicographically so ties are deterministic.
        Characters not covered by any key are emitted unchanged.
        """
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
