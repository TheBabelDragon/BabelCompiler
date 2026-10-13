# -*- coding: utf-8 -*-
"""Second workload: ROT13 (Sprint 10). MapSeq + Lookup on the Babel stack."""

from __future__ import annotations

from typing import Dict

from babel.ir import (
    STRING,
    Const,
    Var,
    Let,
    Concat,
    Lookup,
    MapSeq,
    Lambda,
    Call,
    FunctionDef,
    Program,
    MapLit,
)


def _rot13_table() -> Dict[str, str]:
    t: Dict[str, str] = {}
    for base in (ord("A"), ord("a")):
        for i in range(26):
            src = chr(base + i)
            dst = chr(base + (i + 13) % 26)
            t[src] = dst
    return t


_ROT13 = _rot13_table()


def rot13_reference(text: str) -> str:
    return "".join(_ROT13.get(c, c) for c in text)


def build_rot13_program() -> Program:
    table = MapLit(
        [(Const(k, STRING), Const(v, STRING)) for k, v in sorted(_ROT13.items())]
    )
    encode_char = Lambda(("c",), Lookup(table, Var("c"), Var("c")))
    body = Let(
        "chars",
        Call(Var("__chars"), [Var("text")]),
        Concat(MapSeq(Var("chars"), encode_char)),
    )
    fn = FunctionDef(
        name="rot13",
        params=(["text", STRING] if False else (("text", STRING),)),
        body=body,
        return_type=STRING,
    )
    return Program(functions=[fn], entry="rot13")
