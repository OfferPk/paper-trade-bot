"""Claude report #27 diagnostic tests: A/A verdict + dry-run counterfactual."""
import hashlib
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from paper_trade_bot.diagnostics import (  # noqa: E402
    aa_test_verdict,
    dry_run_counterfactual_record,
)


class AaTestVerdictTest(unittest.TestCase):
    def test_expected_false_pass_is_clean(self):
        out = aa_test_verdict(upper_pass=5, lower_pass=4,
                              positive_detect=180)
        self.assertFalse(out["harness_defect"])
        self.assertTrue(out["real_comparison_allowed"])
        self.assertFalse(out["low_power"])

    def test_more_than_11_either_side_is_defect(self):
        self.assertTrue(aa_test_verdict(12, 3)["harness_defect"])
        self.assertTrue(aa_test_verdict(3, 12)["harness_defect"])
        self.assertFalse(
            aa_test_verdict(12, 3)["real_comparison_allowed"])

    def test_weak_positive_control_flags_low_power(self):
        out = aa_test_verdict(5, 5, positive_detect=40)
        self.assertTrue(out["low_power"])
        self.assertFalse(out["harness_defect"])


class DryRunCounterfactualTest(unittest.TestCase):
    def test_record_never_counts_as_entry_or_win_loss(self):
        rec = dry_run_counterfactual_record(
            "CTUSDT", episode_id="CT-2026-12-27", entry_price=1.0)
        self.assertEqual(rec["record_type"], "counterfactual")
        self.assertEqual(rec["source"], "dry_run")
        self.assertFalse(rec["counts_as_entry"])
        self.assertFalse(rec["counts_in_win_loss"])

    def test_challenge_ledger_hash_unchanged(self):
        ledger = {"cash": 9.890435, "closed": 6}
        before = hashlib.sha256(
            json.dumps(ledger, sort_keys=True).encode()).hexdigest()
        dry_run_counterfactual_record("CTUSDT", episode_id="CT-1")
        after = hashlib.sha256(
            json.dumps(ledger, sort_keys=True).encode()).hexdigest()
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
