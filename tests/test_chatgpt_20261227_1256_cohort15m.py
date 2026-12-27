import unittest
from paper_trade_bot.cohort_15m_cost_edge_audit import (
    cohort_15m_cost_edge_audit, experiment_record)

def sig(i, tf="15m", gross=1.0, missing=False, ts="2026-01-01T00:00:00+00:00"):
    s = {"signal_id": f"s{i}", "event_id": f"e{i}", "symbol": "XUSDT",
         "timeframe": tf, "signal_ts": ts, "candle_close_ts": ts,
         "entry_price_reference": 1.0, "gross_pnl_r": gross,
         "spread_cost_r": 0.1, "slippage_cost_r": 0.1,
         "fee_cost_r": 0.2, "other_cost_r": 0.0}
    if missing:
        s["spread_cost_r"] = None
    return s

class Cohort15mTest(unittest.TestCase):
    def test_net_is_gross_minus_costs(self):
        r = experiment_record(sig(1), "exp", "v1", "snap", "cm1")
        self.assertAlmostEqual(r["net_pnl_r"], 0.6)
        self.assertTrue(r["record_hash"])
    def test_missing_cost_net_none_never_zero(self):
        r = experiment_record(sig(1, missing=True), "exp", "v1", "s", "c")
        self.assertIsNone(r["net_pnl_r"])
        self.assertEqual(r["resolver_status"], "DATA_GAP")
    def test_duplicate_signal_counted_once(self):
        a = cohort_15m_cost_edge_audit([sig(1), sig(1)])
        self.assertEqual(len(a["records"]), 1)
    def test_timeframes_separate(self):
        a = cohort_15m_cost_edge_audit([sig(1), sig(2, tf="30m"), sig(3, tf="60m")])
        d = a["cost_decomposition"]
        self.assertEqual(d["15m"]["valid_resolved"], 1)
        self.assertEqual(d["30m"]["valid_resolved"], 1)
        self.assertEqual(d["60m"]["valid_resolved"], 1)
    def test_cost_to_gross_and_expectancy(self):
        a = cohort_15m_cost_edge_audit([sig(1), sig(2)])
        d = a["cost_decomposition"]["15m"]
        self.assertAlmostEqual(d["total_cost_r"], 0.8)
        self.assertAlmostEqual(d["net_expectancy_per_event_r"], 0.6)
    def test_chronological_split_no_shuffle(self):
        a = cohort_15m_cost_edge_audit(
            [sig(1, ts="2026-01-01T00:00:00+00:00"),
             sig(2, ts="2026-02-01T00:00:00+00:00"),
             sig(3, ts="2026-03-01T00:00:00+00:00")],
            dev_end="2026-01-15T00:00:00+00:00",
            validation_end="2026-02-15T00:00:00+00:00")
        sp = a["chronological_split"]
        self.assertEqual(sp["development"]["signal_ids"], ["s1"])
        self.assertEqual(sp["validation"]["signal_ids"], ["s2"])
        self.assertEqual(sp["holdout"]["signal_ids"], ["s3"])
    def test_small_sample_insufficient_no_promotion(self):
        a = cohort_15m_cost_edge_audit([sig(i) for i in range(5)])
        self.assertEqual(a["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(a["promotion_allowed"])
        self.assertFalse(a["rule_changed"])
        self.assertFalse(a["ledger_touched"])

if __name__ == "__main__":
    unittest.main()
