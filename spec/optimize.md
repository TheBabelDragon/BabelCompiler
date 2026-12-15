# Sprint 5 — Loop-invariant MapLit hoisting

## Motivation

Sprint 4 profiling of the ROT13 workload showed that a pure constant
`MapLit` embedded inside a `MapSeq` callback was rebuilt on every element
(`BUILD_MAP` count equaled the character count).  That work is
loop-invariant: the map does not depend on the callback parameter.

## Transformation

When the compiler sees:

```text
MapSeq(seq, Lambda([p, ...], body))
```

or the analogous `Fold` form, and `body` contains one or more `MapLit`
nodes that are **safe** (see below), the pass rewrites to:

```text
Let(__hoist_map_k, MapLit(...),
  MapSeq(seq, Lambda([p, ...], body')))
```

where `body'` replaces each hoisted `MapLit` with `Var(__hoist_map_k)`.

The same rule applies to `Fold`.

## Eligibility (all required)

1. Every key and value of the candidate `MapLit` is a `Const`.
2. The map's free-variable set is disjoint from the enclosing lambda's
   parameter names.
3. The candidate appears in the lambda body of a `MapSeq` / `Fold`
   callback (not merely somewhere else in the function).

## Rejection conditions

* Any non-`Const` key or value expression.
* Dependence on a lambda parameter (directly or via nested expressions).
* Nested lambdas that are not themselves `MapSeq`/`Fold` callbacks — their
  maps are left for a nested rewrite when applicable, otherwise untouched.

Unsafe candidates are left unchanged.  The pass never invents behavior.

## Semantic guarantees

* **Evaluation result**: identical for reference interpreter, optimized IR
  interpreter, unoptimized compiler path, and optimized compiler path.
* **Freshness across outer calls**: maps are bound with `Let` at the
  `MapSeq`/`Fold` site, so each outer function invocation builds a new map.
  Only *per-element* rebuilds are eliminated.
* **Object identity within one MapSeq**: a single map object is shared
  across callback invocations for that `MapSeq`.  Babel IR exposes no
  mutation primitives on maps; observational equivalence holds for all
  supported operations (`LOOKUP`, `HAS_KEY`).
* **Exceptions**: construction still happens before iteration; a raising
  constructor would still raise before any callback (constant maps do not
  raise).

## Disable flag

```python
Compiler(optimize=False).compile_program(prog)
apply_opts(prog, optimize=False)  # identity
```

## Measured impact (ROT13, `"Hello, World!"`)

| Mode         | BUILD_MAP | LOAD_CONST | total opcodes |
|--------------|-----------|------------|---------------|
| unoptimized  | 13        | 1352       | 1426          |
| optimized    | 1         | 104        | 180           |

Regenerate deterministic profiles with:

```bash
PYTHONPATH=. python3 tools/characterize_workload.py
```

Wall-clock timing (not for golden files):

```bash
PYTHONPATH=. python3 tools/bench_hoist.py
```

## Limitations

* Only pure constant maps are considered; maps built from runtime values
  are never hoisted.
* Does not yet CSE identical maps across independent `MapSeq` nodes.
* Does not rewrite interpreter-only evaluation paths automatically —
  callers that evaluate IR trees directly should run `apply_opts` first
  when they want the optimized tree.
* Vector / hardware backends are out of scope for Sprint 5.
* ISA binary codec now serializes `free_slots` so optimized closures survive
  encode/decode (required by this pass).
