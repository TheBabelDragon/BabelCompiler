# -*- coding: utf-8 -*-
"""
RIBBIT — Reproducible Invariants, Behavioral Boundaries, and Independent Tests.

Explicit transformation contracts for BabelCompiler oracle operations.
A declared claim is not a verified result. Round-trip success alone does not
prove injectivity. Presence of an inverse function does not prove reversibility
under the documented preconditions.

RIBBIT is a verification/contracts capability within BabelCompiler. It is not
the compiler architecture, not the runtime, and does not replace BabelForge
execution authorization.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import FrozenSet, Optional


CONTRACT_SCHEMA_VERSION = "ribbit/0.1.0"


class Claim(str, Enum):
    YES = "yes"
    NO = "no"
    NA = "na"


class Truth(str, Enum):
    INJECTIVE = "injective"
    NOT_INJECTIVE = "not-injective"
    LOSSY = "lossy"
    BIJECTIVE_ON_DOMAIN = "bijective-on-domain"
    UNVERIFIED = "unverified"
    NA = "na"


@dataclass(frozen=True)
class OpContract:
    """Declared and known properties of one transformation."""

    op_id: str
    version: str
    claimed_reversible: Claim
    claimed_injective: Claim
    truth: Truth
    information_loss: bool
    domain_notes: str
    inverse_op: Optional[str] = None
    # Preconditions under which reversibility holds, if claimed.
    reversible_when: str = ""

    def is_claim_consistent(self) -> bool:
        """Return False when a positive claim contradicts known truth."""
        if self.claimed_injective == Claim.YES and self.truth == Truth.NOT_INJECTIVE:
            return False
        if self.claimed_reversible == Claim.YES and self.truth in (
            Truth.NOT_INJECTIVE,
            Truth.LOSSY,
        ):
            # Reversibility under preconditions may still hold for a non-injective
            # map only via side information; without that, the claim is inconsistent.
            if not self.reversible_when:
                return False
        return True


# Canonical contracts for the Ultimate Angelic Cipher oracle (reference layer).
# Derived from spec/cipher_behavior.md and GoblinMode adversarial findings
# at baseline 387d8df. Do not invent properties the oracle does not have.

ORACLE_CONTRACTS: dict[str, OpContract] = {
    "TRANSLITERATE": OpContract(
        op_id="TRANSLITERATE",
        version="1.0.0",
        claimed_reversible=Claim.NO,
        claimed_injective=Claim.NO,
        truth=Truth.NOT_INJECTIVE,
        information_loss=True,
        domain_notes=(
            "English/mixed → Hebrew form. Case-folds English letters; longest-match "
            "digraphs; X expands to two chars. Collisions include X≡QS, case pairs, "
            "and ligature/eszett paths. Not invertible to original English."
        ),
        inverse_op=None,
        reversible_when="",
    ),
    "ENCODE": OpContract(
        op_id="ENCODE",
        version="1.0.0",
        claimed_reversible=Claim.YES,
        claimed_injective=Claim.YES,
        truth=Truth.BIJECTIVE_ON_DOMAIN,
        information_loss=False,
        domain_notes=(
            "Hebrew letter → (sum, pair, translit names). Default angelic sums are "
            "unique, so sum→letter is bijective on the 22-letter domain. Unknown "
            "characters use passthrough triples. DECODE is the pure inverse on "
            "ENCODE outputs. Pairs are not authenticated by DECODE."
        ),
        inverse_op="DECODE",
        reversible_when="input is the sequence of triples produced by ENCODE with the same tables",
    ),
    "DECODE": OpContract(
        op_id="DECODE",
        version="1.0.0",
        claimed_reversible=Claim.NO,
        claimed_injective=Claim.NO,
        truth=Truth.NOT_INJECTIVE,
        information_loss=True,
        domain_notes=(
            "Restores letter from sum (or passthrough char). Ignores pair contents; "
            "forged pairs with a live sum still decode. Not injective because many "
            "triple decorations map to the same letter."
        ),
        inverse_op="ENCODE",
        reversible_when="",
    ),
    "CHECKSUM": OpContract(
        op_id="CHECKSUM",
        version="1.0.0",
        claimed_reversible=Claim.NO,
        claimed_injective=Claim.NO,
        truth=Truth.LOSSY,
        information_loss=True,
        domain_notes=(
            "SHA-256 of UTF-8 Hebrew form. A digest is not encryption and not a "
            "signature. Shared digests after TRANSLITERATE are transliteration "
            "collisions, not SHA-256 collisions."
        ),
        inverse_op=None,
        reversible_when="",
    ),
}


def pipeline_guarantees(op_ids: list[str]) -> dict:
    """
    Derive end-to-end guarantees from component contracts.
    A lossy or non-injective step invalidates end-to-end reversibility/injectivity.
    """
    contracts = [ORACLE_CONTRACTS[oid] for oid in op_ids if oid in ORACLE_CONTRACTS]
    if not contracts:
        return {
            "schema": CONTRACT_SCHEMA_VERSION,
            "ops": op_ids,
            "end_to_end_reversible": False,
            "end_to_end_injective": False,
            "information_loss": True,
            "notes": "no known contracts for pipeline",
        }
    any_loss = any(c.information_loss for c in contracts)
    all_inj = all(c.truth == Truth.BIJECTIVE_ON_DOMAIN for c in contracts)
    # End-to-end reversible only if every step is reversible under its preconditions
    # and no step is lossy.
    e2e_rev = (not any_loss) and all(
        c.claimed_reversible == Claim.YES and c.is_claim_consistent() for c in contracts
    )
    return {
        "schema": CONTRACT_SCHEMA_VERSION,
        "ops": list(op_ids),
        "end_to_end_reversible": e2e_rev,
        "end_to_end_injective": all_inj and not any_loss,
        "information_loss": any_loss,
        "component_truths": {c.op_id: c.truth.value for c in contracts},
        "notes": (
            "Pipeline guarantees are the meet of component guarantees. "
            "A lossy step cannot inherit an end-to-end reversibility claim."
        ),
    }


def get_contract(op_id: str) -> Optional[OpContract]:
    return ORACLE_CONTRACTS.get(op_id)
