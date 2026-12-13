# -*- coding: utf-8 -*-
"""
Babel IR → bytecode compiler (Sprint 3).

Lowers the tree IR defined in ``babel.ir`` into ``CodeObject``s for the
stack VM.  See ``spec/babel_vm.md``.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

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
from .bytecode import CodeObject, Op


class CompileError(Exception):
    pass


class Compiler:
    def compile_program(self, program: Program) -> Dict[str, CodeObject]:
        """Compile every top-level function; return name → CodeObject."""
        result: Dict[str, CodeObject] = {}
        for fdef in program.functions:
            result[fdef.name] = self.compile_function(fdef)
        return result

    def compile_function(self, fdef: FunctionDef) -> CodeObject:
        code = CodeObject(
            name=fdef.name,
            param_count=len(fdef.params),
        )
        env: Dict[str, int] = {}
        for i, (pname, _) in enumerate(fdef.params):
            env[pname] = i
            code.local_names.append(pname)
        code.nlocals = len(fdef.params)

        self._compile_expr(fdef.body, code, env)
        code.emit(Op.RETURN)
        return code

    def _compile_expr(
        self, expr: Expr, code: CodeObject, env: Dict[str, int]
    ) -> None:
        if isinstance(expr, Const):
            idx = code.add_const(expr.value)
            code.emit(Op.LOAD_CONST, idx)
            return

        if isinstance(expr, Var):
            if expr.name in env:
                code.emit(Op.LOAD_LOCAL, env[expr.name])
            else:
                idx = code.add_const(expr.name)
                code.emit(Op.LOAD_GLOBAL, idx)
            return

        if isinstance(expr, Let):
            # Always allocate a fresh local slot so outer bindings remain
            # intact for sibling expressions and for closures that capture
            # the outer environment.  Body sees a copied env with the
            # shadow binding.
            self._compile_expr(expr.value, code, env)
            slot = code.nlocals
            code.local_names.append(expr.name)
            code.nlocals += 1
            code.emit(Op.STORE_LOCAL, slot)
            body_env = dict(env)
            body_env[expr.name] = slot
            self._compile_expr(expr.body, code, body_env)
            return

        if isinstance(expr, TupleExpr):
            for e in expr.elems:
                self._compile_expr(e, code, env)
            code.emit(Op.BUILD_TUPLE, len(expr.elems))
            return

        if isinstance(expr, ListExpr):
            for e in expr.elems:
                self._compile_expr(e, code, env)
            code.emit(Op.BUILD_LIST, len(expr.elems))
            return

        if isinstance(expr, MapLit):
            for k, v in expr.pairs:
                self._compile_expr(k, code, env)
                self._compile_expr(v, code, env)
            code.emit(Op.BUILD_MAP, len(expr.pairs))
            return

        if isinstance(expr, Get):
            self._compile_expr(expr.container, code, env)
            self._compile_expr(expr.index, code, env)
            code.emit(Op.GET)
            return

        if isinstance(expr, Len):
            self._compile_expr(expr.value, code, env)
            code.emit(Op.LEN)
            return

        if isinstance(expr, Concat):
            self._compile_expr(expr.parts, code, env)
            code.emit(Op.CONCAT)
            return

        if isinstance(expr, Join):
            self._compile_expr(expr.sep, code, env)
            self._compile_expr(expr.parts, code, env)
            code.emit(Op.JOIN)
            return

        if isinstance(expr, Lookup):
            self._compile_expr(expr.mapping, code, env)
            self._compile_expr(expr.key, code, env)
            self._compile_expr(expr.default, code, env)
            code.emit(Op.LOOKUP)
            return

        if isinstance(expr, HasKey):
            self._compile_expr(expr.mapping, code, env)
            self._compile_expr(expr.key, code, env)
            code.emit(Op.HAS_KEY)
            return

        if isinstance(expr, MapSeq):
            self._compile_expr(expr.seq, code, env)
            self._compile_expr(expr.fn, code, env)
            code.emit(Op.MAP_SEQ)
            return

        if isinstance(expr, Fold):
            self._compile_expr(expr.seq, code, env)
            self._compile_expr(expr.init, code, env)
            self._compile_expr(expr.fn, code, env)
            code.emit(Op.FOLD)
            return

        if isinstance(expr, Upper):
            self._compile_expr(expr.value, code, env)
            code.emit(Op.UPPER)
            return

        if isinstance(expr, Slice):
            self._compile_expr(expr.value, code, env)
            self._compile_expr(expr.start, code, env)
            self._compile_expr(expr.end, code, env)
            code.emit(Op.SLICE)
            return

        if isinstance(expr, CharAt):
            self._compile_expr(expr.value, code, env)
            self._compile_expr(expr.index, code, env)
            code.emit(Op.CHAR_AT)
            return

        if isinstance(expr, StrEq):
            self._compile_expr(expr.left, code, env)
            self._compile_expr(expr.right, code, env)
            code.emit(Op.STR_EQ)
            return

        if isinstance(expr, IsEmpty):
            self._compile_expr(expr.value, code, env)
            code.emit(Op.IS_EMPTY)
            return

        if isinstance(expr, Add):
            self._compile_expr(expr.left, code, env)
            self._compile_expr(expr.right, code, env)
            code.emit(Op.ADD)
            return

        if isinstance(expr, IntToStr):
            self._compile_expr(expr.value, code, env)
            code.emit(Op.INT_TO_STR)
            return

        if isinstance(expr, StrToInt):
            self._compile_expr(expr.value, code, env)
            code.emit(Op.STR_TO_INT)
            return

        if isinstance(expr, Not):
            self._compile_expr(expr.value, code, env)
            code.emit(Op.NOT)
            return

        if isinstance(expr, If):
            self._compile_expr(expr.cond, code, env)
            jfalse = code.emit(Op.JUMP_IF_FALSE, 0)
            self._compile_expr(expr.then_branch, code, env)
            jend = code.emit(Op.JUMP, 0)
            else_ip = len(code.bytecode)
            code.patch(jfalse, else_ip)
            self._compile_expr(expr.else_branch, code, env)
            end_ip = len(code.bytecode)
            code.patch(jend, end_ip)
            return

        if isinstance(expr, And):
            # Match interpreter: if not left → False; else bool(right).
            # JUMP_IF_FALSE pops left.  Coerce the taken right path to bool
            # with NOT/NOT so non-boolean truthy/falsy operands agree.
            self._compile_expr(expr.left, code, env)
            jfalse = code.emit(Op.JUMP_IF_FALSE, 0)
            self._compile_expr(expr.right, code, env)
            code.emit(Op.NOT)
            code.emit(Op.NOT)
            jend = code.emit(Op.JUMP, 0)
            false_ip = len(code.bytecode)
            code.patch(jfalse, false_ip)
            idx = code.add_const(False)
            code.emit(Op.LOAD_CONST, idx)
            end_ip = len(code.bytecode)
            code.patch(jend, end_ip)
            return

        if isinstance(expr, Or):
            # Match interpreter: if left → True; else bool(right).
            self._compile_expr(expr.left, code, env)
            jtrue = code.emit(Op.JUMP_IF_TRUE, 0)
            self._compile_expr(expr.right, code, env)
            code.emit(Op.NOT)
            code.emit(Op.NOT)
            jend = code.emit(Op.JUMP, 0)
            true_ip = len(code.bytecode)
            code.patch(jtrue, true_ip)
            idx = code.add_const(True)
            code.emit(Op.LOAD_CONST, idx)
            end_ip = len(code.bytecode)
            code.patch(jend, end_ip)
            return

        if isinstance(expr, ScanLongestMatch):
            self._compile_expr(expr.text, code, env)
            self._compile_expr(expr.table, code, env)
            code.emit(Op.SCAN_LONGEST_MATCH)
            return

        if isinstance(expr, SHA256):
            self._compile_expr(expr.value, code, env)
            code.emit(Op.SHA256)
            return

        if isinstance(expr, Lambda):
            nested = CodeObject(
                name="<lambda>",
                param_count=len(expr.params),
            )
            nested_env: Dict[str, int] = {}
            for i, pname in enumerate(expr.params):
                nested_env[pname] = i
                nested.local_names.append(pname)
            nested.nlocals = len(expr.params)
            self._compile_expr(expr.body, nested, nested_env)
            nested.emit(Op.RETURN)
            # Record free-variable slots from the *defining* environment so
            # MAKE_CLOSURE can capture the correct binding even after later
            # shadowing allocates additional slots with the same name.
            free_names = self._collect_load_globals(nested)
            for fname in sorted(free_names):
                if fname in env:
                    nested.free_slots.append((fname, env[fname]))
            pool_idx = len(code.code_pool)
            code.code_pool.append(nested)
            code.emit(Op.MAKE_CLOSURE, pool_idx)
            return

        if isinstance(expr, Call):
            self._compile_expr(expr.fn, code, env)
            for a in expr.args:
                self._compile_expr(a, code, env)
            code.emit(Op.CALL, len(expr.args))
            return

        raise CompileError(f"cannot compile expression of type {type(expr).__name__}")

    @staticmethod
    def _collect_load_globals(code: CodeObject) -> set:
        """Names referenced via LOAD_GLOBAL in *code* or nested code_pool entries."""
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
