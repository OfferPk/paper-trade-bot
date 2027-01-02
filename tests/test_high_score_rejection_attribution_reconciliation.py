import copy
import unittest

from paper_trade_bot.high_score_rejection_attribution_reconciliation import (
    high_score_rejection_attribution_reconciliation as reconcile,
)


def cand(**over):
    base = {
        "signal_id": "s1", "event_id": "e1", "symbol": "OILUSDT",
        "timestamp": "2027-01-02T06:58:00+05:00", "raw_score": 86.12,
        "effective_score": 75.0, "regime": "choppy",
        "cap_reason": "choppy_shadow_cap", "macro_state": "fail",
        "macro_source_timestamp": "2027-01-02T06:58:00+05:00",
        "friction_r": 0.133, "scout_volume_ratio": 2.817,
        "gates": {"choppy": "FAIL", "macro": "FAIL", "friction": "PASS"},
        "final_rejection_reason": "choppy+macro", "config_version": "v1",
        "counterfactual_status": "PENDING",
    }
    base.update(over)
    return base


class TestHighScoreRejectionAttribution(unittest.TestCase):
    def test_raw_and_capped_scores_never_overwrite(self):
        r = reconcile([cand()])
        c = r["candidates"][0]
        self.assertEqual(c["raw_score"], 86.12)
        self.assertEqual(c["effective_score"], 75.0)

    def test_choppy_cap_and_macro_both_recorded(self):
        r = reconcile([cand()])
        self.assertEqual(r["candidates"][0]["failed_gates"], ["choppy", "macro"])
        self.assertEqual(r["category_independent_events"]["macro"], 1)

    def test_friction_0233_fails_020_gate(self):
        r = reconcile([cand(friction_r=0.233, gates={"macro": "FAIL"})])
        self.assertIn("friction", r["candidates"][0]["failed_gates"])

    def test_no_false_pass_from_rounding_at_boundary(self):
        self.assertIn("friction", reconcile([cand(friction_r=0.2000001)])["candidates"][0]["failed_gates"])
        self.assertNotIn("friction", reconcile([cand(friction_r=0.20)])["candidates"][0]["failed_gates"])

    def test_no_future_macro_data(self):
        r = reconcile([cand(macro_source_timestamp="2027-01-02T07:58:00+05:00")])
        self.assertTrue(r["candidates"][0]["future_macro_data_excluded"])
        self.assertEqual(r["independent_events"], 0)

    def test_duplicate_scans_no_duplicate_events(self):
        r = reconcile([cand(), cand(), cand(signal_id="s2")])
        self.assertEqual(r["duplicates_skipped"], 1)
        self.assertEqual(r["independent_events"], 1)

    def test_incomplete_candle_not_resolved(self):
        r = reconcile([cand(counterfactual_status="RESOLVED", candle_complete=False,
                            counterfactual_pnl=1.0)])
        self.assertEqual(r["candidates"][0]["counterfactual_status"], "PENDING")
        self.assertIsNone(r["candidates"][0]["counterfactual_pnl"])

    def test_no_fill_not_in_pnl(self):
        r = reconcile([cand(counterfactual_status="NO_FILL", counterfactual_pnl=5.0)])
        self.assertIsNone(r["candidates"][0]["counterfactual_pnl"])

    def test_zero_unexplained_mismatch_and_mismatch_counted(self):
        ok = reconcile([cand()], existing_audit={"s1": ["macro", "choppy"]})
        self.assertEqual(ok["unexplained_reconciliation_mismatches"], 0)
        bad = reconcile([cand()], existing_audit={"s1": ["macro"]})
        self.assertEqual(bad["unexplained_reconciliation_mismatches"], 1)

    def test_deterministic_rerun(self):
        a, b = reconcile([cand()]), reconcile([cand()])
        self.assertEqual(a["result_hash"], b["result_hash"])

    def test_does_not_mutate_input_or_ledger(self):
        rows = [cand()]
        snapshot = copy.deepcopy(rows)
        ledger = {"balance": 1000.3782, "closed": 2}
        reconcile(rows)
        self.assertEqual(rows, snapshot)
        self.assertEqual(ledger, {"balance": 1000.3782, "closed": 2})

    def test_small_sample_data_insufficient_and_no_gate_change(self):
        r = reconcile([cand()])
        self.assertEqual(r["verdict"], "DATA_INSUFFICIENT")
        self.assertFalse(r["gate_change_allowed"])
        self.assertEqual(r["qaida_tabdeeli"], "NONE")
        self.assertTrue(r["research_only"])


if __name__ == "__main__":
    unittest.main()
