import copy
import unittest

from paper_trade_bot.multi_gate_rejection_counterfactual import (
    cohort_labels, multi_gate_rejection_counterfactual_v1)


def rec(**kw):
    base = {"signal_id": "s1", "event_id": "e1", "symbol": "KIIUSDT",
            "direction": "long", "signal_timestamp": "2026-12-28T06:57+05:00",
            "raw_score": 94.40, "effective_score": 94.40,
            "volume_ratio": 1.02, "friction_r": 0.51,
            "macro_status": "fail", "regime": "trending",
            "gate_config_hash": "h1",
            "primary_rejection_reason": "friction",
            "all_rejection_reasons": ["friction", "scout_volume", "macro"]}
    base.update(kw)
    return base


class MultiGateTest(unittest.TestCase):
    def test_overlap_all_labels_one_event(self):
        self.assertEqual(len(cohort_labels(rec())), 3)
        out = multi_gate_rejection_counterfactual_v1([rec()])
        self.assertEqual(out["independent_events"], 1)
        for c in out["cohorts"].values():
            self.assertEqual(c["independent_events"], 1)

    def test_below_80_no_label(self):
        self.assertEqual(cohort_labels(rec(effective_score=79.9)), [])

    def test_duplicate_signal_counted_once(self):
        out = multi_gate_rejection_counterfactual_v1([rec(), rec()])
        self.assertEqual(out["duplicate_observations"], 1)
        self.assertEqual(out["labelled_candidates"], 1)

    def test_no_fill_and_missing_cost_no_pnl(self):
        r = rec(horizon_results={
            "1H": {"status": "RESOLVED", "fill_status": "NO_FILL",
                   "net_r": 2.0},
            "4H": {"status": "RESOLVED", "fill_status": "FILLED",
                   "gross_r": 1.0},
            "24H": {"status": "PENDING"}})
        out = multi_gate_rejection_counterfactual_v1([r])
        h = out["cohorts"]["FRICTION_REJECTED"]["horizons"]
        self.assertIsNone(h["1H"]["net_expectancy_r"])
        self.assertIsNone(h["4H"]["net_expectancy_r"])
        self.assertEqual(h["24H"]["statuses"], {"PENDING": 1})

    def test_resolved_net_and_stats(self):
        r = rec(horizon_results={"24H": {
            "status": "RESOLVED", "fill_status": "FILLED",
            "gross_r": 1.5, "cost_r": 0.5}})
        out = multi_gate_rejection_counterfactual_v1([r])
        h = out["cohorts"]["MACRO_REJECTED"]["horizons"]["24H"]
        self.assertEqual(h["net_expectancy_r"], 1.0)
        self.assertEqual(out["resolved_independent_events"], 1)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_input_read_only(self):
        rows = [rec()]
        snapshot = copy.deepcopy(rows)
        multi_gate_rejection_counterfactual_v1(rows)
        self.assertEqual(rows, snapshot)

    def test_diagnostic_flags(self):
        out = multi_gate_rejection_counterfactual_v1([])
        self.assertTrue(out["diagnostic_only"])
        self.assertFalse(out["blocks_entry"])
        self.assertFalse(out["counts_in_win_loss"])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")


if __name__ == "__main__":
    unittest.main()
