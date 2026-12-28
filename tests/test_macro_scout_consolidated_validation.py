import copy
import unittest

from paper_trade_bot.macro_scout_consolidated_validation import (
    macro_scout_consolidated_validation,
)
from tests.test_macro_scout_consolidated_audit import rec


def kii():
    row = rec("kii", "KIIUSDT", ts="2026-12-28T16:58:00+05:00",
              score=94.40, friction=0.25)
    row["primary_rejection_reason"] = "friction"
    row["all_rejection_reasons"] = ["friction", "macro", "scout_volume"]
    return row


class ConsolidatedValidationTests(unittest.TestCase):
    def rows(self):
        return [rec(), rec("jdon", "JDONUSDT", score=87.20,
                           friction=0.173), kii()]

    def test_all_checks_pass_mpon_jdon_kii(self):
        out = macro_scout_consolidated_validation(self.rows())
        self.assertTrue(out["all_checks_pass"], out["checks"])
        self.assertEqual(out["records"], 3)
        self.assertFalse(out["gate_change_allowed"])
        self.assertFalse(out["merged_or_production_ready"])

    def test_kii_attribution_primary_and_all(self):
        out = macro_scout_consolidated_validation(self.rows())
        self.assertEqual(out["rejection_attribution"]["friction"],
                         {"primary": 1, "all": 1})
        self.assertEqual(out["rejection_attribution"]["scout_volume"],
                         {"primary": 0, "all": 3})

    def test_horizon_status_counts_reconcile(self):
        out = macro_scout_consolidated_validation(self.rows())
        for h in ("1H", "4H", "24H"):
            self.assertEqual(sum(out["horizon_status_counts"][h].values()), 3)

    def test_completeness_and_clustering_reported(self):
        out = macro_scout_consolidated_validation(self.rows())
        self.assertIn("data_completeness", out)
        self.assertIn("clustering_accuracy", out)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_input_not_mutated(self):
        rows = self.rows()
        snapshot = copy.deepcopy(rows)
        macro_scout_consolidated_validation(rows)
        self.assertEqual(rows, snapshot)

    def test_empty_input_no_fabrication(self):
        out = macro_scout_consolidated_validation([])
        self.assertEqual(out["records"], 0)
        self.assertEqual(out["resolved_independent_events"], 0)
        self.assertFalse(out["gate_change_allowed"])


if __name__ == "__main__":
    unittest.main()
