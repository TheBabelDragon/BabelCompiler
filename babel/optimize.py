# -*- coding: utf-8 -*-
"""
IR optimization passes (Sprint 5).

``hoist_loop_invariant_maps`` lifts pure constant ``MapLit`` nodes out of
``Lambda`` bodies that are the callback of ``MapSeq`` / ``Fold``, so that
``BUILD_MAP`` runs once per outer invocation instead of once per element.

Safety (all required):

* Every key and value of a candidate ``MapLit`` is a pure ``Const``.
* The map does not reference any parameter of the enclosing lambda.
* The map is only used for read-only operations (LOOKUP / HAS_KEY) after
  hoisting; we still preserve a fresh map per outer function invocation
  by binding with ``Let`` at the MapSeq/Fold site (not module-level).
* Candidates that fail any check are left unchanged.

Disable with ``optimize=False`` on ``Compiler`` / ``apply_opts``.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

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


class OptimizeError(Exception):
    pass


def apply_opts(program: Program, *, optimize: bool = True) -> Program:
    """Return a rewritten program (or the original when *optimize* is False)."""
    if not optimize:
        return program
    return hoist_loop_invariant_maps(program)


def hoist_loop_invariant_maps(program: Program) -> Program:
    """Hoist pure constant MapLit nodes out of MapSeq/Fold lambdas."""
    new_fns = [
        FunctionDef(
            name=f.name,
            params=list(f.params),
            body=_rewrite(f.body, bound=set(p[0] for p in f.params)),
            return_type=f.return_type,
        )
        for f in program.functions
    ]
    return Program(functions=new_fns, entry=program.entry)


def _is_pure_const_map(expr: Expr) -> bool:
    if not isinstance(expr, MapLit):
        return False
    for k, v in expr.pairs:
        if not isinstance(k, Const) or not isinstance(v, Const):
            return False
    return True


def _free_vars(expr: Expr) -> Set[str]:
    """Names that are referenced but not bound by Let/Lambda inside *expr*."""
    return _free_vars_bound(expr, set())


def _free_vars_bound(expr: Expr, bound: Set[str]) -> Set[str]:
    if isinstance(expr, Const):
        return set()
    if isinstance(expr, Var):
        return set() if expr.name in bound else {expr.name}
    if isinstance(expr, Let):
        fv = _free_vars_bound(expr.value, bound)
        return fv | _free_vars_bound(expr.body, bound | {expr.name})
    if isinstance(expr, Lambda):
        return _free_vars_bound(expr.body, bound | set(expr.params))
    if isinstance(expr, MapLit):
        out: Set[str] = set()
        for k, v in expr.pairs:
            out |= _free_vars_bound(k, bound)
            out |= _free_vars_bound(v, bound)
        return out
    if isinstance(expr, (ListExpr, TupleExpr)):
        out = set()
        for e in expr.elems:
            out |= _free_vars_bound(e, bound)
        return out
    if isinstance(expr, Call):
        out = _free_vars_bound(expr.fn, bound)
        for a in expr.args:
            out |= _free_vars_bound(a, bound)
        return out
    out = set()
    for child in _children(expr):
        out |= _free_vars_bound(child, bound)
    return out


def _children(expr: Expr) -> List[Expr]:
    if isinstance(expr, Const) or isinstance(expr, Var):
        return []
    if isinstance(expr, Let):
        return [expr.value, expr.body]
    if isinstance(expr, Lambda):
        return [expr.body]
    if isinstance(expr, MapLit):
        kids: List[Expr] = []
        for k, v in expr.pairs:
            kids.append(k)
            kids.append(v)
        return kids
    if isinstance(expr, (ListExpr, TupleExpr)):
        return list(expr.elems)
    if isinstance(expr, Call):
        return [expr.fn] + list(expr.args)
    if isinstance(expr, Lookup):
        return [expr.mapping, expr.key, expr.default]
    if isinstance(expr, HasKey):
        return [expr.mapping, expr.key]
    if isinstance(expr, MapSeq):
        return [expr.seq, expr.fn]
    if isinstance(expr, Fold):
        return [expr.seq, expr.init, expr.fn]
    if isinstance(expr, If):
        return [expr.cond, expr.then_branch, expr.else_branch]
    if isinstance(expr, (And, Or, Add, StrEq, Join)):
        return [expr.left, expr.right]
    if isinstance(expr, (Not, Len, Concat, Upper, IntToStr, StrToInt, IsEmpty, SHA256)):
        return [expr.value]
    if isinstance(expr, Get):
        return [expr.container, expr.index]
    if isinstance(expr, CharAt):
        return [expr.value, expr.index]
    if isinstance(expr, Slice):
        return [expr.value, expr.start, expr.end]
    if isinstance(expr, ScanLongestMatch):
        return [expr.text, expr.table]
    return []


def _maplit_independent_of(expr: MapLit, params: Set[str]) -> bool:
    return _free_vars(expr).isdisjoint(params)


_HOIST_COUNTER = 0


def _fresh_name(prefix: str = "__hoist_map") -> str:
    global _HOIST_COUNTER
    _HOIST_COUNTER += 1
    return f"{prefix}_{_HOIST_COUNTER}"


def _collect_hoistable(
    expr: Expr, lambda_params: Set[str]
) -> List[Tuple[str, MapLit]]:
    found: List[Tuple[str, MapLit]] = []

    def walk(e: Expr) -> None:
        if isinstance(e, MapLit) and _is_pure_const_map(e) and _maplit_independent_of(
            e, lambda_params
        ):
            found.append((_fresh_name(), e))
            return
        if isinstance(e, Lambda):
            return
        for c in _children(e):
            walk(c)

    walk(expr)
    return found


def _replace_maplits(
    expr: Expr, mapping: Dict[int, str], lambda_params: Set[str]
) -> Expr:
    state = {"i": 0}

    def walk(e: Expr) -> Expr:
        if isinstance(e, MapLit) and _is_pure_const_map(e) and _maplit_independent_of(
            e, lambda_params
        ):
            name = mapping[state["i"]]
            state["i"] += 1
            return Var(name)
        if isinstance(e, Lambda):
            return e
        return _rebuild(e, walk)

    return walk(expr)


def _rebuild(expr: Expr, walk) -> Expr:
    if isinstance(expr, Const) or isinstance(expr, Var):
        return expr
    if isinstance(expr, Let):
        return Let(expr.name, walk(expr.value), walk(expr.body))
    if isinstance(expr, Lambda):
        return Lambda(list(expr.params), walk(expr.body))
    if isinstance(expr, MapLit):
        return MapLit([(walk(k), walk(v)) for k, v in expr.pairs])
    if isinstance(expr, ListExpr):
        return ListExpr([walk(e) for e in expr.elems])
    if isinstance(expr, TupleExpr):
        return TupleExpr([walk(e) for e in expr.elems])
    if isinstance(expr, Call):
        return Call(walk(expr.fn), [walk(a) for a in expr.args])
    if isinstance(expr, Lookup):
        return Lookup(walk(expr.mapping), walk(expr.key), walk(expr.default))
    if isinstance(expr, HasKey):
        return HasKey(walk(expr.mapping), walk(expr.key))
    if isinstance(expr, MapSeq):
        return MapSeq(walk(expr.seq), walk(expr.fn))
    if isinstance(expr, Fold):
        return Fold(walk(expr.seq), walk(expr.init), walk(expr.fn))
    if isinstance(expr, If):
        return If(walk(expr.cond), walk(expr.then_branch), walk(expr.else_branch))
    if isinstance(expr, And):
        return And(walk(expr.left), walk(expr.right))
    if isinstance(expr, Or):
        return Or(walk(expr.left), walk(expr.right))
    if isinstance(expr, Add):
        return Add(walk(expr.left), walk(expr.right))
    if isinstance(expr, StrEq):
        return StrEq(walk(expr.left), walk(expr.right))
    if isinstance(expr, Join):
        return Join(walk(expr.sep), walk(expr.parts))
    if isinstance(expr, Not):
        return Not(walk(expr.value))
    if isinstance(expr, Len):
        return Len(walk(expr.value))
    if isinstance(expr, Concat):
        return Concat(walk(expr.parts))
    if isinstance(expr, Upper):
        return Upper(walk(expr.value))
    if isinstance(expr, IntToStr):
        return IntToStr(walk(expr.value))
    if isinstance(expr, StrToInt):
        return StrToInt(walk(expr.value))
    if isinstance(expr, IsEmpty):
        return IsEmpty(walk(expr.value))
    if isinstance(expr, SHA256):
        return SHA256(walk(expr.value))
    if isinstance(expr, Get):
        return Get(walk(expr.container), walk(expr.index))
    if isinstance(expr, CharAt):
        return CharAt(walk(expr.value), walk(expr.index))
    if isinstance(expr, Slice):
        return Slice(walk(expr.value), walk(expr.start), walk(expr.end))
    if isinstance(expr, ScanLongestMatch):
        return ScanLongestMatch(walk(expr.text), walk(expr.table))
    return expr


def _rewrite(expr: Expr, bound: Set[str]) -> Expr:
    if isinstance(expr, MapSeq):
        seq = _rewrite(expr.seq, bound)
        fn = expr.fn
        if isinstance(fn, Lambda):
            params = set(fn.params)
            hoistable = _collect_hoistable(fn.body, params)
            if hoistable:
                index_to_name = {i: name for i, (name, _) in enumerate(hoistable)}
                new_body = _replace_maplits(fn.body, index_to_name, params)
                new_fn = Lambda(list(fn.params), _rewrite(new_body, bound | params))
                result: Expr = MapSeq(seq, new_fn)
                for name, mlit in reversed(hoistable):
                    result = Let(name, mlit, result)
                return result
        return MapSeq(seq, _rewrite(fn, bound))

    if isinstance(expr, Fold):
        seq = _rewrite(expr.seq, bound)
        init = _rewrite(expr.init, bound)
        fn = expr.fn
        if isinstance(fn, Lambda):
            params = set(fn.params)
            hoistable = _collect_hoistable(fn.body, params)
            if hoistable:
                index_to_name = {i: name for i, (name, _) in enumerate(hoistable)}
                new_body = _replace_maplits(fn.body, index_to_name, params)
                new_fn = Lambda(list(fn.params), _rewrite(new_body, bound | params))
                result = Fold(seq, init, new_fn)
                for name, mlit in reversed(hoistable):
                    result = Let(name, mlit, result)
                return result
        return Fold(seq, init, _rewrite(fn, bound))

    if isinstance(expr, Let):
        return Let(
            expr.name,
            _rewrite(expr.value, bound),
            _rewrite(expr.body, bound | {expr.name}),
        )

    if isinstance(expr, Lambda):
        return Lambda(
            list(expr.params),
            _rewrite(expr.body, bound | set(expr.params)),
        )

    if isinstance(expr, Const) or isinstance(expr, Var):
        return expr

    return _rebuild(expr, lambda e: _rewrite(e, bound))
