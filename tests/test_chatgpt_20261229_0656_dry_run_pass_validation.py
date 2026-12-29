import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.dry_run_pass_counterfactual_validation import summarize, validate_record

BASE = {
    "signal_id": "s1", "event_id": "e1",
    "signal_timestamp": "2026-12-29T06:57:00+05:00",
    "raw_score": 89.40, "effective_score": 89.40,
    "gate_results": {"friction": True, "scout_volume": True},
    "friction_R": 0.11, "volume_ratio": 2.666,
    "RSI_value": 81.97, "RSI_timestamp": "2026-12-29T06:57:00+05:00",
    "reference_price": 1.0290, "price_source": "mexc:60m",
    "counterfactual_status": "PENDING", "hypothetical_fill_evidence": None,
    "net_R_after_costs": None, "resolver_version": "v1",
}


class DryRunPassValidationTests(unittest.TestCase):
    def test_dry_run_pass_never_executes(self):
        r = validate_record(BASE)
        self.assertEqual(r["execution"], "NONE")
        self.assertFalse(r["gate_change_allowed"])

    def test_rsi_after_signal_rejected(self):
        bad = dict(BASE, RSI_timestamp="2026-12-29T07:57:00+05:00")
        self.assertIn("rsi_timestamp_after_signal", validate_record(bad)["issues"])

    def test_original_immutable(self):
        src = copy.deepcopy(BASE)
        validate_record(src)
        self.assertEqual(src, BASE)

    def test_candle_touch_not_fill(self):
        r = validate_record(dict(BASE, counterfactual_status="RESOLVED",
                                 hypothetical_fill_evidence={"basis": "candle_touch"},
                                 net_R_after_costs=1.0))
        self.assertIn("candle_touch_not_fill", r["issues"])
        self.assertEqual(r["counterfactual_status"], "PENDING")
        self.assertIsNone(r["net_R_after_costs"])

    def test_missing_candles_data_gap(self):
        r = validate_record(dict(BASE, horizons={"1H": {"candles_missing": True, "net_R": 2}}))
        self.assertEqual(r["horizons"]["1H"]["status"], "DATA_GAP")
        self.assertIsNone(r["horizons"]["1H"]["net_R"])

    def test_incomplete_horizon_pending(self):
        r = validate_record(dict(BASE, horizons={"4H": {"complete": False, "net_R": 2}}))
        self.assertEqual(r["horizons"]["4H"]["status"], "PENDING")

    def test_duplicate_event_once(self):
        s = summarize([validate_record(BASE), validate_record(BASE)])
        self.assertEqual(s["events"], 1)
        self.assertEqual(s["verdict"], "INSUFFICIENT_DATA")

    def test_cost_double_count_flagged(self):
        r = validate_record(dict(BASE, cost_components_R={
            "fees_R": 0.07, "spread_R": 0.01, "slippage_R": 0.04, "total_R": 0.20}))
        self.assertIn("cost_double_count_or_mismatch", r["issues"])

    def test_horizons_separate(self):
        r = validate_record(dict(BASE, horizons={
            "1H": {"complete": True, "status": "RESOLVED", "net_R": 0.5}}))
        self.assertEqual(r["horizons"]["1H"]["net_R"], 0.5)
        self.assertEqual(r["horizons"]["24H"]["status"], "PENDING")


if __name__ == "__main__":
    unittest.main()
