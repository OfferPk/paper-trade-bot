import copy, sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.multi_gate_rejection_counterfactual import (
    multi_gate_counterfactual_integrity_reconciliation_v2 as v2)

def gold(**kw):
    r = {"signal_id": "g1", "event_id": "e1", "symbol": "GOLD(XAUT)USDT",
         "direction": "long", "signal_timestamp": "2027-01-01T00:57:00+05:00",
         "raw_score": 86.47, "effective_score": 75.0, "volume_ratio": 2.789,
         "friction_r": 0.498, "macro_status": "FAIL",
         "all_rejection_reasons": ["choppy", "friction", "macro"],
         "primary_rejection_reason": "choppy", "regime": "choppy",
         "gate_config_hash": "h",
         "gate_results": {"score": "PASS", "choppy": "FAIL",
                          "friction": "FAIL", "macro": "FAIL"}}
    r.update(kw); return r

class IntegrityV2(unittest.TestCase):
    def test_gold_one_event_counterfactual_only(self):
        out = v2([gold()], open_positions=[{"symbol": "XRPUSDT"}])
        self.assertEqual((out["labelled_candidates"],
                          out["independent_events"]), (1, 1))
        self.assertEqual(out["primary_rejection_reasons"]["g1"], "choppy")
        self.assertEqual(out["gate_results"]["g1"]["friction"], "FAIL")
        self.assertFalse(out["counts_in_win_loss"])
        self.assertEqual(out["open_positions_excluded_from_closed_stats"],
                         ["XRPUSDT"])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
    def test_duplicate_signal_counts_once(self):
        out = v2([gold(), gold()])
        self.assertEqual(out["duplicate_observations"], 1)
        self.assertEqual(out["independent_events"], 1)
    def test_incomplete_and_pre_signal_candle_invalid_no_pnl(self):
        hr = {"1H": {"status": "RESOLVED", "fill_status": "FILLED",
                     "net_r": 2.0, "candle_complete": False},
              "4H": {"status": "RESOLVED", "fill_status": "FILLED",
                     "net_r": 2.0,
                     "outcome_start": "2027-01-01T00:00:00+05:00"}}
        out = v2([gold(horizon_results=hr)])
        self.assertEqual(out["horizons"]["1H"]["statuses"], {"INVALID": 1})
        self.assertEqual(out["horizons"]["4H"]["statuses"], {"INVALID": 1})
        self.assertIsNone(out["horizons"]["1H"]["net_expectancy_r"])
    def test_no_fill_pending_data_gap_separate_horizons(self):
        hr = {"1H": {"status": "RESOLVED", "fill_status": "NO_FILL",
                     "net_r": 5.0},
              "24H": {"status": "DATA_GAP"}}
        out = v2([gold(horizon_results=hr)])
        self.assertIsNone(out["horizons"]["1H"]["net_expectancy_r"])
        self.assertEqual(out["horizons"]["4H"]["statuses"], {"PENDING": 1})
        self.assertEqual(out["horizons"]["24H"]["statuses"], {"DATA_GAP": 1})
    def test_cost_mismatch_flagged_not_double_counted(self):
        hr = {"1H": {"status": "RESOLVED", "fill_status": "FILLED",
                     "gross_r": 2.0, "cost_r": 0.9,
                     "cost_components": {"fees": 0.3, "slippage": 0.1}}}
        out = v2([gold(horizon_results=hr)])
        self.assertEqual(len(out["integrity_flags"]), 1)
        self.assertIsNone(out["horizons"]["1H"]["net_expectancy_r"])
    def test_valid_resolved_net_and_input_immutable(self):
        rows = [gold(horizon_results={"1H": {
            "status": "RESOLVED", "fill_status": "FILLED",
            "gross_r": 2.0, "cost_r": 0.4,
            "cost_components": {"fees": 0.3, "slippage": 0.1},
            "candle_complete": True,
            "outcome_start": "2027-01-01T01:00:00+05:00"}})]
        before = copy.deepcopy(rows)
        out = v2(rows)
        self.assertAlmostEqual(out["horizons"]["1H"]["net_expectancy_r"], 1.6)
        self.assertEqual(rows, before)
        self.assertTrue(out["diagnostic_only"])
        self.assertFalse(out["blocks_entry"])
        self.assertEqual(out["qaida_tabdeeli"], "NONE")

if __name__ == "__main__":
    unittest.main()
