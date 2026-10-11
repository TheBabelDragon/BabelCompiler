# -*- coding: utf-8 -*-
"""
Angelic Cipher lowered to Babel IR (Sprint 2).

This program is the first concrete workload expressed in the Babel
semantic model.  When executed by ``babel.interpreter.Interpreter`` it
must produce results identical to ``reference.angelic_cipher``.
"""

from __future__ import annotations

from typing import Dict, List

from babel.ir import (
    INT,
    STRING,
    ListType,
    TupleType,
    FnType,
    Const,
    Var,
    Let,
    TupleExpr,
    Get,
    ListExpr,
    Concat,
    Lookup,
    HasKey,
    MapSeq,
    Upper,
    StrEq,
    Not,
    ScanLongestMatch,
    SHA256,
    Lambda,
    Call,
    FunctionDef,
    Program,
    MapLit,
    If,
)

from reference.angelic_cipher import (
    DEFAULT_GEMATRIA,
    DEFAULT_ANGELIC_PAIRS,
    HEBREW_TRANSLITERATIONS,
    ENGLISH_TO_HEBREW,
)


def _const_str(s: str) -> Const:
    return Const(s, STRING)


def _const_int(n: int) -> Const:
    return Const(n, INT)


def _const_map_str_str(d: Dict[str, str]) -> MapLit:
    return MapLit([(_const_str(k), _const_str(v)) for k, v in d.items()])


def _const_map_str_int(d: Dict[str, int]) -> MapLit:
    return MapLit([(_const_str(k), _const_int(v)) for k, v in d.items()])


def build_angelic_cipher_program() -> Program:
    """
    Construct the Babel IR program that implements the four cipher
    operations: transliterate, encode, decode, checksum.
    """

    # ------------------------------------------------------------------
    # Compile-time constant tables (evaluated once when the program
    # is built; appear as Const / MapLit nodes in the IR).
    # ------------------------------------------------------------------
    angelic_pairs = MapLit(
        [
            (
                _const_str(letter),
                TupleExpr([_const_str(a), _const_str(b)]),
            )
            for letter, (a, b) in DEFAULT_ANGELIC_PAIRS.items()
        ]
    )

    letter_to_sum = MapLit(
        [
            (
                _const_str(letter),
                _const_str(str(DEFAULT_GEMATRIA[a] + DEFAULT_GEMATRIA[b])),
            )
            for letter, (a, b) in DEFAULT_ANGELIC_PAIRS.items()
        ]
    )

    sum_to_letter = MapLit(
        [
            (
                _const_str(str(DEFAULT_GEMATRIA[a] + DEFAULT_GEMATRIA[b])),
                _const_str(letter),
            )
            for letter, (a, b) in DEFAULT_ANGELIC_PAIRS.items()
        ]
    )

    hebrew_transliterations = MapLit(
        [
            (
                _const_str(letter),
                ListExpr([_const_str(n) for n in names]),
            )
            for letter, names in HEBREW_TRANSLITERATIONS.items()
        ]
    )

    eng_table = _const_map_str_str(ENGLISH_TO_HEBREW)

    # ------------------------------------------------------------------
    # transliterate(text: String) → String
    # ------------------------------------------------------------------
    fn_transliterate = FunctionDef(
        name="transliterate",
        params=[("text", STRING)],
        body=ScanLongestMatch(
            text=Upper(Var("text")),
            table=eng_table,
        ),
        return_type=STRING,
    )

    # ------------------------------------------------------------------
    # encode(text: String) → List[Triple]
    #
    # Triple = (sum, pair, (translit0, translit1))
    # ------------------------------------------------------------------
    encode_char = Lambda(
        params=["c"],
        body=If(
            cond=HasKey(letter_to_sum, Var("c")),
            then_branch=Let(
                "pair",
                Lookup(
                    angelic_pairs,
                    Var("c"),
                    TupleExpr([_const_str(""), _const_str("")]),
                ),
                Let(
                    "val",
                    Lookup(letter_to_sum, Var("c"), _const_str("")),
                    Let(
                        "t0",
                        Lookup(
                            hebrew_transliterations,
                            Get(Var("pair"), _const_int(0)),
                            ListExpr([Var("c")]),
                        ),
                        Let(
                            "t1",
                            Lookup(
                                hebrew_transliterations,
                                Get(Var("pair"), _const_int(1)),
                                ListExpr([Var("c")]),
                            ),
                            TupleExpr(
                                [
                                    Var("val"),
                                    Var("pair"),
                                    TupleExpr([Var("t0"), Var("t1")]),
                                ]
                            ),
                        ),
                    ),
                ),
            ),
            else_branch=TupleExpr(
                [
                    _const_str(""),
                    TupleExpr([_const_str(""), _const_str("")]),
                    TupleExpr(
                        [
                            ListExpr([Var("c")]),
                            ListExpr([Var("c")]),
                        ]
                    ),
                ]
            ),
        ),
    )

    # __chars is a Sprint-2 host intrinsic (String → List[Char])
    # injected by the interpreter.  Sprint 3 will replace it with a
    # native Chars opcode.
    encode_body = Let(
        "chars",
        Call(Var("__chars"), [Var("text")]),
        MapSeq(Var("chars"), encode_char),
    )

    TripleType = TupleType(
        (
            STRING,
            TupleType((STRING, STRING)),
            TupleType((ListType(STRING), ListType(STRING))),
        )
    )

    fn_encode = FunctionDef(
        name="encode",
        params=[("text", STRING)],
        body=encode_body,
        return_type=ListType(TripleType),
    )

    # ------------------------------------------------------------------
    # decode(encoded: List[Triple]) → String
    # ------------------------------------------------------------------
    decode_char = Lambda(
        params=["triple"],
        body=Let(
            "val",
            Get(Var("triple"), _const_int(0)),
            If(
                cond=Not(StrEq(Var("val"), _const_str(""))),
                then_branch=Lookup(
                    sum_to_letter,
                    Var("val"),
                    _const_str(""),
                ),
                else_branch=Get(
                    Get(
                        Get(Var("triple"), _const_int(2)),
                        _const_int(0),
                    ),
                    _const_int(0),
                ),
            ),
        ),
    )

    fn_decode = FunctionDef(
        name="decode",
        params=[("encoded", ListType(TripleType))],
        body=Concat(MapSeq(Var("encoded"), decode_char)),
        return_type=STRING,
    )

    # ------------------------------------------------------------------
    # checksum(text: String) → String
    # ------------------------------------------------------------------
    fn_checksum = FunctionDef(
        name="checksum",
        params=[("text", STRING)],
        body=SHA256(Var("text")),
        return_type=STRING,
    )

    return Program(
        functions=[
            fn_transliterate,
            fn_encode,
            fn_decode,
            fn_checksum,
        ],
        entry="transliterate",
    )
