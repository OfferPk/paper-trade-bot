import copy
import unittest

from paper_trade_bot.macro_scout_consolidated_validation import (
    macro_scout_consolidated_validation,
)
from tests.test_macro_scout_consolidated_audit import rec


def with_reasons(cid, symbol, reasons, ts="2026-12-29T02:58:00+05:00"):
    row = rec(cid, symbol, ts=ts)
    row["primary_rejection_reason"] = reasons[0] if reasons else None
    row["all_rejection_reasons"] = reasons
    return row


class MacroVolumeValidationTests(unittest.TestCase):
    def rows(self):
        return [
            with_reasons("a", "AAAUSDT", ["macro"]),
            with_reasons("b", "BBBUSDT", ["scout_volume"]),
            with_reasons("c", "CCCUSDT", ["macro", "scout_volume"]),
            with_reasons("d", "DDDUSDT", ["friction"]),
        ]

    def test_cohorts_split_and_reconcile(self):
        out = macro_scout_consolidated_validation(self.rows())
        cohorts = out["macro_volume_cohorts"]
        self.assertEqual(cohorts["macro_only"]["records"], 1)
        self.assertEqual(cohorts["scout_volume_only"]["records"], 1)
        self.assertEqual(cohorts["both"]["records"], 1)
        self.assertEqual(cohorts["other"]["records"], 1)
        self.assertTrue(out["checks"]["cohorts_reconcile"])
        self.assertTrue(out["all_checks_pass"], out["checks"])

    def test_data_freeze_hash_stable_and_versions_kept(self):
        rows = self.rows()
        out = macro_scout_consolidated_validation(rows)
        freeze = out["data_freeze"]
        self.assertEqual(len(freeze["snapshot_hash"]), 64)
        self.assertEqual(freeze["gate_config_hashes"], ["abc"])
        self.assertEqual(freeze["strategy_versions"], ["v1"])
        self.assertEqual(len(freeze["signal_timestamps"]), 4)
        again = macro_scout_consolidated_validation(copy.deepcopy(rows))
        self.assertEqual(again["data_freeze"]["snapshot_hash"],
                         freeze["snapshot_hash"])

    def test_freeze_hash_changes_with_data(self):
        rows = self.rows()
        changed = copy.deepcopy(rows)
        changed[0]["raw_score"] = 1.0
        self.assertNotEqual(
            macro_scout_consolidated_validation(rows)["data_freeze"]
            ["snapshot_hash"],
            macro_scout_consolidated_validation(changed)["data_freeze"]
            ["snapshot_hash"])

    def test_acceptance_thresholds_and_metrics_none(self):
        out = macro_scout_consolidated_validation(self.rows())
        acc = out["acceptance_report"]
        self.assertEqual(acc["min_data_completeness"], 0.95)
        self.assertEqual(acc["min_clustering_accuracy"], 0.95)
        self.assertEqual(acc["min_independent_resolved_per_cohort"], 100)
        self.assertEqual(acc["stronger_validation_per_cohort"], "200-300")
        self.assertIsNone(acc["performance_metrics"])
        self.assertEqual(acc["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["gate_change_allowed"])

    def test_empty_input_no_fabrication(self):
        out = macro_scout_consolidated_validation([])
        self.assertEqual(out["data_freeze"]["records"], 0)
        self.assertTrue(all(v["records"] == 0
                            for v in out["macro_volume_cohorts"].values()))
        self.assertIsNone(out["acceptance_report"]["performance_metrics"])


if __name__ == "__main__":
    unittest.main()
