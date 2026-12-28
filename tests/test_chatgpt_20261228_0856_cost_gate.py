"""ChatGPT 2026-12-28 09:00 diagnostic: cost + gate attribution audit."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.cost_gate_attribution_audit import (  # noqa: E402
    cost_decomposition_audit, gate_attribution_audit,
    horizon_resolver_audit, validation_verdict)

CANDS = [
    {"signal_id": "s1", "event_id": "e1", "symbol": "BANKUSDT",
     "effective_score": 83.40, "friction_r": 0.124, "volume_ratio": 7.285,
     "all_rejection_reasons": ["rsi_zone", "structure", "macro"]},
    {"signal_id": "s2", "event_id": "e2", "symbol": "MPONUSDT",
     "effective_score": 89.20, "friction_r": 0.162, "volume_ratio": 1.588,
     "all_rejection_reasons": ["scout_volume", "macro"]},
    {"signal_id": "s1", "event_id": "e1", "symbol": "BANKUSDT",
     "effective_score": 83.40, "friction_r": 0.124, "volume_ratio": 7.285,
     "all_rejection_reasons": ["macro"]},
]


class CostGateAuditTest(unittest.TestCase):
    def test_attribution_counterfactual_only_no_execution(self):
        out = gate_attribution_audit(CANDS)
        self.assertEqual(out["duplicates_skipped"], 1)
        self.assertEqual(out["independent_events"], 2)
        for row in out["candidates"]:
            self.assertFalse(row["execution_assumed"])
            self.assertTrue(row["counterfactual_only"])
            self.assertTrue(row["multi_gate"])

    def test_input_not_mutated(self):
        before = copy.deepcopy(CANDS)
        gate_attribution_audit(CANDS)
        self.assertEqual(CANDS, before)

    def test_missing_cost_component_is_data_gap_not_zero(self):
        out = cost_decomposition_audit({"15m": {
            "gross": 45.5982, "net": -39.9330,
            "costs": {"fees": 50.0, "slippage": 35.5314}}})
        row = out["15m"]
        self.assertEqual(row["status"], "DATA_GAP")
        self.assertIsNone(row["total_cost"])
        self.assertIsNone(row["net"])
        self.assertIn("spread", row["missing_components"])

    def test_cost_reconciliation_and_double_count_flag(self):
        costs = {"spread": 1.0, "slippage": 2.0, "fees": 3.0,
                 "funding": 0.5, "other": 0.5}
        ok = cost_decomposition_audit(
            {"15m": {"gross": 10.0, "net": 3.0, "costs": costs}})["15m"]
        self.assertEqual(ok["status"], "RECONCILED")
        self.assertEqual(ok["net"], 3.0)
        self.assertFalse(ok["double_count_suspected"])
        bad = cost_decomposition_audit(
            {"15m": {"gross": 10.0, "net": -4.0, "costs": costs}})["15m"]
        self.assertTrue(bad["double_count_suspected"])

    def test_horizons_separate_event_counted_once(self):
        rec = {"event_id": "e1", "horizon_results": {
            "1H": {"status": "RESOLVED", "fill_status": "FILLED",
                   "net_r": 0.5},
            "4H": {"status": "PENDING"},
            "24H": {"status": "DATA_GAP"}}}
        out = horizon_resolver_audit([rec, dict(rec)])
        self.assertEqual(out["1H"]["independent_resolved"], 1)
        self.assertEqual(out["1H"]["net_expectancy_r"], 0.5)
        self.assertEqual(out["4H"]["statuses"], {"PENDING": 2})
        self.assertEqual(out["24H"]["statuses"], {"DATA_GAP": 2})

    def test_limit_touch_is_fill_unverified_no_pnl(self):
        rec = {"event_id": "e9", "horizon_results": {"1H": {
            "status": "RESOLVED", "fill_status": "LIMIT_TOUCH",
            "net_r": 2.0}}}
        out = horizon_resolver_audit([rec])
        self.assertEqual(out["1H"]["statuses"], {"FILL_UNVERIFIED": 1})
        self.assertEqual(out["1H"]["independent_resolved"], 0)
        self.assertIsNone(out["1H"]["net_expectancy_r"])

    def test_validation_standard_blocks_gate_change(self):
        weak = validation_verdict(6, 0.99, 0.99, True)
        self.assertEqual(weak["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(weak["gate_change_allowed"])
        strong = validation_verdict(120, 0.96, 0.97, True)
        self.assertEqual(strong["verdict"], "ELIGIBLE_FOR_REVIEW")
        self.assertFalse(strong["gate_change_allowed"])


if __name__ == "__main__":
    unittest.main()
