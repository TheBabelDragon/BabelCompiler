# -*- coding: utf-8 -*-
"""
RIBBIT canonical receipts.

A receipt records declared claims and observed verification results.
Successful comparison of two receipts demonstrates agreement on the recorded
data, not that the underlying computation is correct, and not authorship.

Not a MAC. Not a digital signature. SHA-256 is a hash, not encryption.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Optional

from .contracts import CONTRACT_SCHEMA_VERSION, OpContract, pipeline_guarantees

RECEIPT_SCHEMA_VERSION = "ribbit-receipt/0.1.0"
BASELINE_REF = "387d8dfbfe70ac7790e4ca73354aa1fbc6661d95"


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _stable_json(obj: Any) -> str:
    """Deterministic JSON: sorted keys, no whitespace variance, UTF-8 safe."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


@dataclass
class StepRecord:
    op_id: str
    claimed_reversible: str
    claimed_injective: str
    truth: str
    verified: str  # observed result: "ok" | "fail" | "info" | "unverified"
    check: str  # what was measured this run
    diagnostic: str = ""
    out_identity: str = ""  # sha256 of canonical output for this step


@dataclass
class Receipt:
    schema_version: str
    baseline: str
    transformation_id: str
    transformation_version: str
    input_identity: str
    config: dict
    claimed: dict
    verified: dict
    steps: list[StepRecord]
    output_identity: str
    diagnostics: list[str] = field(default_factory=list)
    fixture_id: Optional[str] = None

    def to_canonical_dict(self) -> dict:
        """Payload used for equality and hashing. No timestamps or paths."""
        return {
            "schema_version": self.schema_version,
            "baseline": self.baseline,
            "transformation_id": self.transformation_id,
            "transformation_version": self.transformation_version,
            "input_identity": self.input_identity,
            "config": self.config,
            "claimed": self.claimed,
            "verified": self.verified,
            "steps": [
                {
                    "op_id": s.op_id,
                    "claimed_reversible": s.claimed_reversible,
                    "claimed_injective": s.claimed_injective,
                    "truth": s.truth,
                    "verified": s.verified,
                    "check": s.check,
                    "diagnostic": s.diagnostic,
                    "out_identity": s.out_identity,
                }
                for s in self.steps
            ],
            "output_identity": self.output_identity,
            "diagnostics": list(self.diagnostics),
            "fixture_id": self.fixture_id,
        }

    def serialize(self) -> str:
        """Canonical UTF-8 body with trailing newline."""
        return _stable_json(self.to_canonical_dict()) + "\n"

    def receipt_identity(self) -> str:
        return sha256_hex(self.serialize())


def build_oracle_receipt(
    *,
    op_ids: list[str],
    input_text: str,
    output_text: str,
    steps: list[StepRecord],
    fixture_id: Optional[str] = None,
    extra_diagnostics: Optional[list[str]] = None,
) -> Receipt:
    """
    Build a versioned receipt for an oracle (reference) pipeline run.

    claimed vs verified are kept separate. Pipeline-level claims are derived
    from component contracts, not assumed.
    """
    guarantees = pipeline_guarantees(op_ids)
    claimed = {
        "reversible": guarantees["end_to_end_reversible"],
        "injective": guarantees["end_to_end_injective"],
        "information_loss": guarantees["information_loss"],
        "component_truths": guarantees.get("component_truths", {}),
    }
    # Observed verification is independent of the declaration.
    all_ok = all(s.verified == "ok" for s in steps) if steps else False
    verified = {
        "all_steps_ok": all_ok,
        "output_identity": sha256_hex(output_text),
        "step_count": len(steps),
    }
    return Receipt(
        schema_version=RECEIPT_SCHEMA_VERSION,
        baseline=BASELINE_REF,
        transformation_id="+".join(op_ids) if op_ids else "empty",
        transformation_version=CONTRACT_SCHEMA_VERSION,
        input_identity=sha256_hex(input_text),
        config={"ops": list(op_ids)},
        claimed=claimed,
        verified=verified,
        steps=steps,
        output_identity=sha256_hex(output_text),
        diagnostics=list(extra_diagnostics or []),
        fixture_id=fixture_id,
    )
