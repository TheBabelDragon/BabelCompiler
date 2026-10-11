# -*- coding: utf-8 -*-
"""
Babel IR node definitions (Sprint 2).

Tree-shaped, expression-oriented intermediate representation.
See ``spec/babel_ir.md`` for the semantic model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional, Sequence, Tuple, Union


# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------

class Type:
    """Base class for Babel types.  Equality is structural."""

    def __repr__(self) -> str:
        return self.__class__.__name__


@dataclass(frozen=True)
class Unit(Type):
    pass


@dataclass(frozen=True)
class Bool(Type):
    pass


@dataclass(frozen=True)
class Int(Type):
    pass


@dataclass(frozen=True)
class Char(Type):
    pass


@dataclass(frozen=True)
class String(Type):
    pass


@dataclass(frozen=True)
class ListType(Type):
    elem: Type

    def __repr__(self) -> str:
        return f"List[{self.elem!r}]"


@dataclass(frozen=True)
class TupleType(Type):
    elems: Tuple[Type, ...]

    def __repr__(self) -> str:
        inner = ", ".join(repr(e) for e in self.elems)
        return f"Tuple[{inner}]"


@dataclass(frozen=True)
class MapType(Type):
    key: Type
    value: Type

    def __repr__(self) -> str:
        return f"Map[{self.key!r}, {self.value!r}]"


@dataclass(frozen=True)
class FnType(Type):
    params: Tuple[Type, ...]
    result: Type

    def __repr__(self) -> str:
        args = ", ".join(repr(p) for p in self.params)
        return f"Fn[({args}) → {self.result!r}]"


# Convenience singletons
UNIT = Unit()
BOOL = Bool()
INT = Int()
CHAR = Char()
STRING = String()


# ---------------------------------------------------------------------------
# Expressions
# ---------------------------------------------------------------------------

class Expr:
    """Base class for IR expressions."""

    pass


@dataclass
class Const(Expr):
    value: Any
    ty: Type


@dataclass
class Var(Expr):
    name: str


@dataclass
class Let(Expr):
    name: str
    value: Expr
    body: Expr


@dataclass
class TupleExpr(Expr):
    elems: List[Expr]


@dataclass
class Get(Expr):
    container: Expr
    index: Expr  # must evaluate to Int


@dataclass
class ListExpr(Expr):
    elems: List[Expr]


@dataclass
class Len(Expr):
    value: Expr


@dataclass
class Concat(Expr):
    parts: Expr  # List[String]


@dataclass
class Join(Expr):
    sep: Expr
    parts: Expr  # List[String]


@dataclass
class MapLit(Expr):
    pairs: List[Tuple[Expr, Expr]]  # list of (key, value) expressions


@dataclass
class Lookup(Expr):
    mapping: Expr
    key: Expr
    default: Expr


@dataclass
class HasKey(Expr):
    mapping: Expr
    key: Expr


@dataclass
class MapSeq(Expr):
    seq: Expr
    fn: Expr  # Fn of one argument


@dataclass
class Fold(Expr):
    seq: Expr
    init: Expr
    fn: Expr  # Fn of (acc, elem)


@dataclass
class Upper(Expr):
    value: Expr


@dataclass
class Slice(Expr):
    value: Expr
    start: Expr
    end: Expr


@dataclass
class CharAt(Expr):
    value: Expr
    index: Expr


@dataclass
class StrEq(Expr):
    left: Expr
    right: Expr


@dataclass
class IsEmpty(Expr):
    value: Expr


@dataclass
class Add(Expr):
    left: Expr
    right: Expr


@dataclass
class IntToStr(Expr):
    value: Expr


@dataclass
class StrToInt(Expr):
    value: Expr


@dataclass
class If(Expr):
    cond: Expr
    then_branch: Expr
    else_branch: Expr


@dataclass
class And(Expr):
    left: Expr
    right: Expr


@dataclass
class Or(Expr):
    left: Expr
    right: Expr


@dataclass
class Not(Expr):
    value: Expr


@dataclass
class ScanLongestMatch(Expr):
    """Left-to-right longest-match table scan (transliteration primitive)."""
    text: Expr
    table: Expr  # Map[String, String]


@dataclass
class SHA256(Expr):
    value: Expr


@dataclass
class Lambda(Expr):
    """Anonymous function (used for MapSeq / Fold bodies)."""
    params: List[str]
    body: Expr


@dataclass
class Call(Expr):
    """Apply a function value to a list of argument expressions."""
    fn: Expr
    args: List[Expr]


# ---------------------------------------------------------------------------
# Top-level program structure
# ---------------------------------------------------------------------------

@dataclass
class FunctionDef:
    name: str
    params: List[Tuple[str, Type]]  # (name, type)
    body: Expr
    return_type: Type


@dataclass
class Program:
    functions: List[FunctionDef]
    entry: str  # name of the entry function (optional convenience)

    def get(self, name: str) -> FunctionDef:
        for f in self.functions:
            if f.name == name:
                return f
        raise KeyError(f"function {name!r} not found in program")
