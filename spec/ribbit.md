# RIBBIT — Transformation Contracts

**Reproducible Invariants, Behavioral Boundaries, and Independent Tests**

Schema: `ribbit/0.1.0` · Receipt: `ribbit-receipt/0.1.0`  
Baseline commit: `387d8dfbfe70ac7790e4ca73354aa1fbc6661d95`

## What this is

Explicit, testable contracts for BabelCompiler oracle operations. GoblinMode
(adversarial lab) demonstrated failures of informal reversibility claims;
RIBBIT brings those engineering principles into the core contracts **without**
vendoring GoblinMode’s application or UI.

**RIBBIT is a verification/contracts capability.** It is not BabelCompiler’s
runtime, not the compiler pipeline architecture, and does not replace
BabelForge execution authorization or event journaling.

## Guarantees and their limits

| Guarantee | Meaning | Limit |
|-----------|---------|-------|
| **Determinism** | Same input + config → same canonical output | Environment paths and clocks are excluded from canonical equality |
| **Reversibility** | Inverse restores the prior state under documented preconditions | Not implied by the mere existence of an inverse function |
| **Injectivity** | Distinct valid inputs do not collapse | Not proven by round-trip tests alone; collision tests required |
| **Information loss** | Lossy / ambiguous transforms are named | A lossy step cannot inherit end-to-end reversibility |
| **Composition** | Pipeline guarantees = meet of component guarantees | Assumed end-to-end claims are rejected |
| **Versioning** | Semantics and receipts carry stable schema versions | |

### Declared vs verified

- **Declared (claimed):** what the op advertises (`yes` / `no` / `na`).
- **Verified:** what a concrete run measured (`ok` / `fail` / …).

A successful receipt comparison shows **agreement on recorded data**, not
correctness of the algorithm, and not authorship.

### Not claimed

- SHA-256 is not encryption.
- A receipt is not a digital signature or MAC.
- A transliteration collision (e.g. `X` ≡ `QS` → `קס`) is not a cryptographic hash collision.

## Oracle contracts (reference layer)

| Op | Claimed reversible | Claimed injective | Truth | Info loss |
|----|--------------------|-------------------|-------|-----------|
| TRANSLITERATE | no | no | not-injective | yes |
| ENCODE | yes | yes | bijective-on-domain (default tables) | no |
| DECODE | no | no | not-injective (pairs ignored) | yes |
| CHECKSUM | no | no | lossy | yes |

Source: `babel/contracts.py`, aligned with `spec/cipher_behavior.md`.

## Adding a transformation

1. Add an `OpContract` to `ORACLE_CONTRACTS` (or a later layer’s registry).
2. Set claims honestly; set `truth` from known mathematics or tests.
3. If reversible, document `reversible_when` preconditions.
4. Add regression tests that would fail if the claim were wrong.
5. Do not mark reversible solely because an inverse function exists.

## Adding a counterexample

1. Prefer a minimal fixture (short input, single property).
2. Place it in `tests/test_ribbit_contracts.py` (or a focused module).
3. For intentional loss, assert the **diagnostic / contract flag**, not lossless behavior.
4. Cite the GoblinMode finding only as provenance; adapt to BabelCompiler semantics.

Known counterexamples already encoded:

- `X` ≡ `QS` after TRANSLITERATE
- Greedy digraph order: `TSH` vs `THS`
- Final mem (`ם`) passthrough in `שלום`
- Forged pairs: DECODE uses sum only
- Custom colliding gematria tables break round-trip
- TRANSLITERATE + ENCODE + DECODE does not restore original English

## Receipts

```python
from babel.receipt import build_oracle_receipt, StepRecord, sha256_hex

receipt = build_oracle_receipt(
    op_ids=["TRANSLITERATE"],
    input_text="hello",
    output_text=heb,
    steps=[...],
    fixture_id="hello-transliterate",
)
body = receipt.serialize()       # deterministic UTF-8 JSON + newline
identity = receipt.receipt_identity()
```

Fields include schema version, baseline, transformation id/version, input
identity, config, **claimed**, **verified**, per-step records, output
identity, diagnostics, optional fixture id.

Canonical serialization uses sorted keys and stable separators. No timestamps,
random IDs, or host paths in the comparison payload.

## Reproduce locally

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
PYTHONPATH=. python3 -m unittest tests.test_ribbit_contracts -v
```

## BabelCompiler × GoblinMode

| Project | Role |
|---------|------|
| **BabelCompiler** | IR, VM, contracts, receipts, golden + RIBBIT tests, hardware targets |
| **GoblinMode** | Isolated adversarial lab, BabelPipe DSL, browser bench, receipt vectors |

Evidence may be shared (fixtures, published findings). Implementation
responsibility is not shared: do not copy GoblinMode’s UI or experimental
internals into BabelCompiler.

## What receipts prove / do not prove

**Prove:** same schema, same program/ops, same input identity, same recorded
claims/checks/outputs under deterministic serialization.

**Do not prove:** who produced the receipt, that discarded information was
retained, that SHA-256 is invertible, or that an untested domain region is safe.
