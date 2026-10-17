# -*- coding: utf-8 -*-
"""
RIBBIT regression suite.

Counterexamples and properties adapted from GoblinMode (pinned BabelForge
387d8df) to the BabelForge oracle semantics. GoblinMode is not vendored;
fixtures are re-expressed against reference.angelic_cipher.

A green round-trip is not a proof of injectivity.
A receipt match is not a signature.
A transliteration collision is not a SHA-256 collision.
"""

from __future__ import annotations

import hashlib
import unittest
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from reference.angelic_cipher import (
    BiblicalAngelicCipher,
    get_default_cipher,
    DEFAULT_GEMATRIA,
    DEFAULT_ANGELIC_PAIRS,
)
from babel.contracts import (
    CONTRACT_SCHEMA_VERSION,
    Claim,
    Truth,
    ORACLE_CONTRACTS,
    get_contract,
    pipeline_guarantees,
)
from babel.receipt import (
    RECEIPT_SCHEMA_VERSION,
    StepRecord,
    build_oracle_receipt,
    sha256_hex,
)


class TestContractModel(unittest.TestCase):
    def test_schema_version_stable(self):
        self.assertEqual(CONTRACT_SCHEMA_VERSION, "ribbit/0.1.0")
        self.assertEqual(RECEIPT_SCHEMA_VERSION, "ribbit-receipt/0.1.0")

    def test_transliterate_is_explicitly_lossy(self):
        c = get_contract("TRANSLITERATE")
        self.assertIsNotNone(c)
        self.assertEqual(c.claimed_reversible, Claim.NO)
        self.assertEqual(c.claimed_injective, Claim.NO)
        self.assertEqual(c.truth, Truth.NOT_INJECTIVE)
        self.assertTrue(c.information_loss)
        self.assertTrue(c.is_claim_consistent())

    def test_encode_claims_match_known_truth(self):
        c = get_contract("ENCODE")
        self.assertEqual(c.claimed_reversible, Claim.YES)
        self.assertEqual(c.truth, Truth.BIJECTIVE_ON_DOMAIN)
        self.assertTrue(c.is_claim_consistent())
        self.assertEqual(c.inverse_op, "DECODE")

    def test_pipeline_lossy_blocks_e2e_reversibility(self):
        g = pipeline_guarantees(["TRANSLITERATE", "ENCODE", "DECODE"])
        self.assertTrue(g["information_loss"])
        self.assertFalse(g["end_to_end_reversible"])
        self.assertFalse(g["end_to_end_injective"])

    def test_encode_decode_alone_can_be_reversible(self):
        g = pipeline_guarantees(["ENCODE", "DECODE"])
        # ENCODE is bijective-on-domain; DECODE is not injective as a function
        # of triples (forged pairs). Meet is not end-to-end injective.
        self.assertFalse(g["end_to_end_injective"])
        # information_loss true because DECODE is marked lossy
        self.assertTrue(g["information_loss"])


class TestXEqualsQSCollision(unittest.TestCase):
    """GoblinMode: X ≡ QS after transliterate; not a SHA-256 collision."""

    def setUp(self):
        self.cipher = get_default_cipher()

    def test_transliterate_collision(self):
        a = self.cipher.transliterate_english_to_hebrew("X")
        b = self.cipher.transliterate_english_to_hebrew("QS")
        self.assertEqual(a, "קס")
        self.assertEqual(a, b)

    def test_not_a_sha256_collision_on_raw_inputs(self):
        self.assertNotEqual(
            hashlib.sha256(b"X").hexdigest(),
            hashlib.sha256(b"QS").hexdigest(),
        )

    def test_shared_hebrew_digest_is_expected(self):
        a = self.cipher.transliterate_english_to_hebrew("X")
        b = self.cipher.transliterate_english_to_hebrew("QS")
        self.assertEqual(self.cipher.checksum(a), self.cipher.checksum(b))

    def test_contract_flags_non_injectivity(self):
        c = get_contract("TRANSLITERATE")
        self.assertEqual(c.truth, Truth.NOT_INJECTIVE)


class TestGreedyDigraphs(unittest.TestCase):
    """GoblinMode: TSH → צה, THS → תס (token-boundary ambiguity)."""

    def setUp(self):
        self.cipher = get_default_cipher()

    def test_tsh_vs_ths(self):
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("TSH"), "צה")
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("THS"), "תס")

    def test_digraphs_preferred(self):
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("CH"), "ח")
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("SH"), "ש")
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("TH"), "ת")
        self.assertEqual(self.cipher.transliterate_english_to_hebrew("TS"), "צ")


class TestFinalMemPassthrough(unittest.TestCase):
    """GoblinMode: final mem in שלום is not an angelic letter."""

    def setUp(self):
        self.cipher = get_default_cipher()

    def test_final_mem_unknown_shape(self):
        enc = self.cipher.encode("שלום")
        sums = [t[0] for t in enc]
        self.assertEqual(sums, ["290", "4", "50", ""])
        # last is passthrough of ם
        self.assertEqual(enc[3][2], (["ם"], ["ם"]))

    def test_roundtrip_via_passthrough(self):
        text = "שלום"
        self.assertEqual(self.cipher.decode(self.cipher.encode(text)), text)


class TestForgedPairs(unittest.TestCase):
    """GoblinMode: DECODE ignores pair; forged pairs with live sum still decode."""

    def setUp(self):
        self.cipher = get_default_cipher()

    def test_decode_uses_sum_not_pair(self):
        enc = self.cipher.encode("א")
        val, pair, translit = enc[0]
        self.assertEqual(val, "3")
        forged = [(val, ("ת", "ת"), (["Nope"], ["Nope"]))]
        self.assertEqual(self.cipher.decode(forged), "א")

    def test_default_sums_unique(self):
        sums = list(self.cipher.letter_to_sum.values())
        self.assertEqual(len(sums), len(set(sums)))


class TestCustomTablesBreakRoundtrip(unittest.TestCase):
    """GoblinMode: constructor last-wins on colliding sums; not enforced bijective."""

    def test_colliding_sums_corrupt_decode(self):
        cipher = BiblicalAngelicCipher(
            gematria={"א": 1, "ב": 1},
            angelic_pairs={"א": ("א", "ב"), "ב": ("א", "ב")},
        )
        # Both letters share the same sum; last-wins in sum_to_letter
        decoded = cipher.decode(cipher.encode("א"))
        self.assertNotEqual(decoded, "א")


class TestCompositionDoesNotInheritReversibility(unittest.TestCase):
    """Lossy TRANSLITERATE cannot grant end-to-end reversibility of English."""

    def setUp(self):
        self.cipher = get_default_cipher()

    def test_english_not_restored(self):
        src = "X"
        heb = self.cipher.transliterate_english_to_hebrew(src)
        back = self.cipher.decode(self.cipher.encode(heb))
        self.assertEqual(back, heb)
        self.assertNotEqual(back, src)

    def test_pipeline_contract_reflects_loss(self):
        g = pipeline_guarantees(["TRANSLITERATE", "ENCODE", "DECODE"])
        self.assertFalse(g["end_to_end_reversible"])
        self.assertTrue(g["information_loss"])


class TestReceiptDeterminism(unittest.TestCase):
    def test_identical_runs_byte_identical(self):
        cipher = get_default_cipher()
        heb = cipher.transliterate_english_to_hebrew("hello")
        step = StepRecord(
            op_id="TRANSLITERATE",
            claimed_reversible="no",
            claimed_injective="no",
            truth="not-injective",
            verified="ok",
            check="applied",
            diagnostic="",
            out_identity=sha256_hex(heb),
        )
        r1 = build_oracle_receipt(
            op_ids=["TRANSLITERATE"],
            input_text="hello",
            output_text=heb,
            steps=[step],
            fixture_id="hello-transliterate",
        )
        r2 = build_oracle_receipt(
            op_ids=["TRANSLITERATE"],
            input_text="hello",
            output_text=heb,
            steps=[step],
            fixture_id="hello-transliterate",
        )
        self.assertEqual(r1.serialize(), r2.serialize())
        self.assertEqual(r1.receipt_identity(), r2.receipt_identity())

    def test_claimed_vs_verified_separated(self):
        cipher = get_default_cipher()
        a = cipher.transliterate_english_to_hebrew("X")
        b = cipher.transliterate_english_to_hebrew("QS")
        self.assertEqual(a, b)
        step = StepRecord(
            op_id="TRANSLITERATE",
            claimed_reversible="no",
            claimed_injective="no",
            truth="not-injective",
            verified="ok",
            check="collision:X,QS",
            diagnostic="shared Hebrew form קס",
            out_identity=sha256_hex(a),
        )
        r = build_oracle_receipt(
            op_ids=["TRANSLITERATE"],
            input_text="X",
            output_text=a,
            steps=[step],
            fixture_id="x-qs-collision",
            extra_diagnostics=["transliteration collision is not a hash collision"],
        )
        body = r.to_canonical_dict()
        self.assertIn("claimed", body)
        self.assertIn("verified", body)
        self.assertNotEqual(body["claimed"], body["verified"])
        self.assertFalse(body["claimed"]["injective"])
        self.assertTrue(body["verified"]["all_steps_ok"])
        # No timestamps
        ser = r.serialize()
        self.assertNotIn("T00:", ser)
        self.assertNotIn("timestamp", ser.lower())


class TestEncodeDecodeVerifiedReversibility(unittest.TestCase):
    """Do not label reversible merely because inverse exists — test restore."""

    def setUp(self):
        self.cipher = get_default_cipher()

    def test_encode_decode_restores_hebrew(self):
        for src in ["שלום", "א", "העללו", ""]:
            enc = self.cipher.encode(src)
            restored = self.cipher.decode(enc)
            self.assertEqual(restored, src)

    def test_receipt_records_verified_ok_for_roundtrip(self):
        src = "א"
        enc = self.cipher.encode(src)
        restored = self.cipher.decode(enc)
        steps = [
            StepRecord(
                op_id="ENCODE",
                claimed_reversible="yes",
                claimed_injective="yes",
                truth="bijective-on-domain",
                verified="ok",
                check="applied",
                out_identity=sha256_hex(str(enc)),
            ),
            StepRecord(
                op_id="DECODE",
                claimed_reversible="no",
                claimed_injective="no",
                truth="not-injective",
                verified="ok" if restored == src else "fail",
                check="pure-inverse",
                out_identity=sha256_hex(restored),
            ),
        ]
        r = build_oracle_receipt(
            op_ids=["ENCODE", "DECODE"],
            input_text=src,
            output_text=restored,
            steps=steps,
            fixture_id="encode-decode-aleph",
        )
        self.assertTrue(r.verified["all_steps_ok"])
        self.assertEqual(r.serialize(), build_oracle_receipt(
            op_ids=["ENCODE", "DECODE"],
            input_text=src,
            output_text=restored,
            steps=steps,
            fixture_id="encode-decode-aleph",
        ).serialize())


if __name__ == "__main__":
    unittest.main()
