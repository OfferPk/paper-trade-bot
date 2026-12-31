import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.stop_near_loss_root_cause_attribution import (  # noqa: E402
    audit_records, summarise)


def trade(**over):
    base = {
        "trade_id": "t1", "event_id": "e1", "ledger_id": "50x",
        "symbol": "AEROUSDT", "entry_timestamp": 1000,
        "exit_timestamp": 2000, "feature_timestamp": 1000,
        "entry_price": 1.0, "planned_stop_price": 0.997,
        "planned_stop_distance_pct": 0.30, "realized_exit_price": 0.997,
        "exit_reason": "stop", "gross_pnl": -1.0, "net_pnl": -1.3,
        "entry_fee": 0.1, "exit_fee": 0.1, "slippage_cost": 0.08,
        "funding_cost": 0.02, "total_costs": 0.3,
        "momentum": 0.4, "volume_ratio": 2.5, "regime": "trending",
        "candle_complete": True,
    }
    base.update(over)
    return base


class StopNearAttributionTest(unittest.TestCase):
    def test_clean_record_observed_and_immutable(self):
        src = [trade()]
        snapshot = copy.deepcopy(src)
        out = audit_records(src)
        self.assertEqual(src, snapshot)
        rec = out["records"][0]
        self.assertEqual(rec["status"], "OBSERVED")
        self.assertEqual(rec["stop_distance_band"], "0.20-<0.35%")
        self.assertAlmostEqual(rec["total_costs"], 0.3)
        self.assertTrue(rec["record_hash"])

    def test_duplicate_trade_counted_once(self):
        out = audit_records([trade(), trade()])
        self.assertEqual(len(out["records"]), 1)
        self.assertEqual(out["duplicate_trade_ids"], 1)

    def test_missing_exit_is_data_gap_not_zero(self):
        rec = audit_records([trade(realized_exit_price=None)])["records"][0]
        self.assertEqual(rec["status"], "DATA_GAP")
        self.assertIn("MISSING_EXIT", rec["data_quality_errors"])
        self.assertIsNone(rec["realized_exit_price"])

    def test_missing_cost_component_total_none(self):
        rec = audit_records([trade(slippage_cost=None)])["records"][0]
        self.assertIsNone(rec["total_costs"])
        self.assertIn("MISSING_COST_COMPONENT", rec["data_quality_errors"])

    def test_cost_double_count_flagged(self):
        rec = audit_records([trade(total_costs=0.6)])["records"][0]
        self.assertIn("COST_DOUBLE_COUNT_OR_MISMATCH",
                      rec["data_quality_errors"])

    def test_future_feature_leakage_flagged(self):
        rec = audit_records([trade(feature_timestamp=1500)])["records"][0]
        self.assertIn("FUTURE_DATA_LEAKAGE", rec["data_quality_errors"])

    def test_incomplete_candle_flagged(self):
        rec = audit_records([trade(candle_complete=False)])["records"][0]
        self.assertIn("INCOMPLETE_CANDLE", rec["data_quality_errors"])

    def test_ledgers_separate_and_verdict(self):
        rows = [trade(trade_id=f"t{i}", event_id=f"e{i}",
                      ledger_id="50x" if i % 2 else "100x")
                for i in range(20)]
        out = summarise(rows)
        self.assertEqual(out["verdict"], "OBSERVED")
        self.assertEqual(set(out["per_ledger"]), {"50x", "100x"})
        self.assertEqual(out["independent_events"], 20)
        self.assertFalse(out["stop_widening_evidence"])
        self.assertIsNone(out["threshold_recommendation"])

    def test_sparse_data_insufficient(self):
        out = summarise([trade(event_id=None, regime=None)])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")


if __name__ == "__main__":
    unittest.main()
