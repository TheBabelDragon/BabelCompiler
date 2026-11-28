# Babel IR — Semantic Model (Sprint 2)

This document defines the **Babel intermediate representation** used by
BabelCompiler.  The first workload expressed in the IR is the Ultimate
Angelic Cipher; every later stage (VM, accelerator boundary, RTL) will
consume programs written in this IR or a refinement of it.

The Python package `babel/` is the reference realisation of the model.
Its interpreter must produce results identical to the golden test suite
in `tests/test_cipher.py`.

For the versioned contract view of what is implemented vs. not claimed,
see [docs/ir-contract.md](../docs/ir-contract.md).

---

## 1. Design principles

1. **Data-oriented.** Tables, sequences and maps are first-class.  The
   cipher is almost entirely table lookup + sequence transform.
2. **Explicit.** No hidden mutation of shared state inside the IR.
   The interpreter may use mutable Python objects only as an
   implementation detail of the reference runtime.
3. **Typed.** Every value carries a Babel type.  The reference
   interpreter checks types dynamically; a later static checker will
   enforce them at compile time.
4. **Extensible toward hardware.** Ops that are natural candidates for
   acceleration (`Lookup`, `MapSeq`, integer arithmetic, SHA-256) are
   named explicitly so later passes can rewrite them.
5. **Oracle fidelity.** For the Angelic Cipher workload the interpreter
   must match `reference/angelic_cipher.py` bit-for-bit on all golden
   vectors.

---

## 2. Types

| Type          | Description                                      |
|---------------|--------------------------------------------------|
| `Unit`        | The empty value (only one inhabitant).           |
| `Bool`        | Boolean.                                         |
| `Int`         | Arbitrary-precision signed integer (Python `int`).|
| `Char`        | A single Unicode code point (Python length-1 `str`). |
| `String`      | UTF-8 Unicode string.                            |
| `List[T]`     | Ordered sequence of values of type `T`.          |
| `Tuple[T…]`   | Fixed-length product.                            |
| `Map[K,V]`    | Finite map from keys of type `K` to values of type `V`. |
| `Fn[A→B]`     | Function type (used for higher-order ops).       |

`Char` is a refinement of `String` of length 1; the interpreter treats
them interchangeably where convenient, but the type system records the
distinction for later passes.

---

## 3. Core operations

Operations are pure expressions.  A program is a collection of named
functions; evaluation starts at a designated entry function.

### 3.1 Constants & variables

| Op            | Meaning                                      |
|---------------|----------------------------------------------|
| `Const(v, τ)` | Literal value `v` of type `τ`.               |
| `Var(name)`   | Reference to a bound name.                   |
| `Let(name, e, body)` | Bind `name` to the value of `e` in `body`. |

### 3.2 Structured data

| Op                | Meaning                                           |
|-------------------|---------------------------------------------------|
| `Tuple(e₁…eₙ)`    | Construct a tuple.                                |
| `Get(e, i)`       | 0-based element access on tuple or list.          |
| `List(e₁…eₙ)`     | Construct a list.                                 |
| `Len(e)`          | Length of string or list → `Int`.                 |
| `Concat(parts)`   | Concatenate a list of strings → `String`.         |
| `Join(sep, list)` | Join a list of strings with separator.            |

### 3.3 Maps & lookup

| Op                      | Meaning                                              |
|-------------------------|------------------------------------------------------|
| `MapLit([(k,v)…])`      | Construct a finite map.                              |
| `Lookup(map, key, default)` | Return `map[key]` if present, else `default`.   |
| `HasKey(map, key)`      | `Bool` — whether the key is present.                 |

### 3.4 Sequence transforms

| Op                    | Meaning                                                |
|-----------------------|--------------------------------------------------------|
| `MapSeq(seq, fn)`     | Apply `fn` (a single-argument function) to each element of `seq`. |
| `Fold(seq, init, fn)` | Left fold; `fn` takes `(acc, elem)`.                   |

### 3.5 Strings & characters

| Op                     | Meaning                                              |
|------------------------|------------------------------------------------------|
| `Upper(s)`             | Unicode upper-case of a string.                      |
| `Slice(s, start, end)` | Substring `[start:end]` (Python semantics).          |
| `CharAt(s, i)`         | Character at index `i` (raises on OOB in strict mode).|
| `StrEq(a, b)`          | String equality → `Bool`.                            |
| `IsEmpty(s)`           | `Len(s) == 0`.                                       |

### 3.6 Arithmetic & conversion

| Op              | Meaning                                |
|-----------------|----------------------------------------|
| `Add(a, b)`     | Integer addition.                      |
| `IntToStr(n)`   | Decimal representation of an integer.  |
| `StrToInt(s)`   | Parse decimal integer (used rarely).   |

### 3.7 Control

| Op                 | Meaning                                      |
|--------------------|----------------------------------------------|
| `If(cond, t, f)`   | Conditional expression.                      |
| `And(a, b)` / `Or` / `Not` | Boolean connectives.                   |

### 3.8 Domain primitives (cipher-specific, still pure)

These are kept as named ops so that a later pass can replace them with
expanded IR or with accelerator calls.

| Op                         | Meaning                                              |
|----------------------------|------------------------------------------------------|
| `ScanLongestMatch(s, table)` | Left-to-right longest-match scan.  `table` is a `Map[String,String]` whose keys are the digraphs/letters.  Prefer longer keys.  Characters not in the table are emitted unchanged. |
| `SHA256(s)`                | SHA-256 of the UTF-8 encoding of `s`, returned as a 64-char lowercase hex `String`. |

### 3.9 Functions

```
FunctionDef(
  name: String,
  params: [(name, Type)],
  body: Expr,
  return_type: Type
)
```

Higher-order values are first-class: a `Fn` can be passed to `MapSeq`
or `Fold`.  In the reference interpreter a `Fn` is a Python callable
closed over the current environment.

---

## 4. Evaluation model

- Call-by-value.
- No side effects visible to the program (the interpreter may allocate).
- Unbound variables and type mismatches are hard errors.
- Integer overflow does not occur (arbitrary precision).
- String indexing uses Python semantics (raises `IndexError` on OOB in
  the reference interpreter; a later bounds-checked dialect may trap).

---

## 5. Angelic Cipher as a Babel program

The cipher is expressed as four top-level functions that mirror the
behavioral specification:

```
transliterate : String → String
encode        : String → List[Triple]
decode        : List[Triple] → String
checksum      : String → String
```

where

```
Triple = Tuple[String, Tuple[String,String], Tuple[List[String],List[String]]]
```

Tables (`GEMATRIA`, `ANGELIC_PAIRS`, `ENGLISH_TO_HEBREW`,
`HEBREW_TRANSLITERATIONS`) are compile-time constants of type `Map`.

The lowered program lives in `babel/programs/angelic_cipher_ir.py` and is
executed by `babel.interpreter`.  The golden tests in
`tests/test_babel_ir.py` assert that the IR interpreter agrees with the
reference implementation on every vector from Sprint 1.

---

## 6. Out of scope for Sprint 2

- Static type checker / inference.
- SSA form, control-flow graphs, or basic blocks.
- Memory model, pointers, or mutation.
- Parallelism, vectorisation, or accelerator scheduling.
- Concrete syntax (the IR is constructed as Python data structures).

Those belong to later sprints (VM, accelerator boundary, ISA).

---

## 7. Evolution

Sprint 3 introduced a stack-based VM that interprets a linearised form of
this IR.  Ops that survive into the VM keep the same names and semantics so
that the golden tests remain the single source of truth.

See also [docs/ir-contract.md](../docs/ir-contract.md) for the formalized
contract view of capabilities and non-claims.
