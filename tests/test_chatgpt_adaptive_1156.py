"""ChatGPT 2026-12-25 11:56 diagnostic: gap taxonomy + bands.
Koi gate/risk qaida nahi badalta."""
import unittest
from datetime import datetime, timezone

from paper_trade_bot.dream import (
    build_resolver_attempt_log, classify_gap_failure,
    cohort_release_gate, friction_band_1156, gap_code_status,
    gap_metrics, scout_volume_band_1156)

NOW = datetime(2026, 12, 25, 11, 56, tzinfo=timezone.utc)
REC = {"symbol": "HYPEUSDT", "recorded_at": NOW.isoformat(),
       "signal_id": "sig1", "event_id": "ev1"}


class ChatGpt1156Tests(unittest.TestCase):
    def test_gap_taxonomy(self):
        self.assertEqual(classify_gap_failure(
            {"data_gap_reason": "missing_bars"}),
            "GAP_NO_CANDLE_DATA")
        self.assertEqual(classify_gap_failure(
            {"fetch_error": "Timeout"}), "GAP_API_FAILURE")
        self.assertEqual(classify_gap_failure(
            {"data_gap_reason": "schema_missing_price"}),
            "GAP_INSUFFICIENT_HISTORY")
        self.assertIsNone(classify_gap_failure({}))
        self.assertEqual(gap_code_status(
            "GAP_HORIZON_NOT_COMPLETE"), "PENDING")
        self.assertEqual(gap_code_status("GAP_API_FAILURE"),
                         "RETRYABLE")
        self.assertEqual(gap_code_status("GAP_INVALID_OHLCV"),
                         "QUARANTINE")

    def test_attempt_log_and_metrics(self):
        log = build_resolver_attempt_log(
            {**REC, "data_gap_reason": "missing_bars"}, 4,
            NOW.isoformat(), expected_candles=240,
            returned_candles=0)
        self.assertEqual(log["missing_candles"], 240)
        self.assertEqual(log["counterfactual_id"], "sig1")
        self.assertFalse(log["gate_change_allowed"])
        metrics = gap_metrics([log, build_resolver_attempt_log(
            REC, 1, NOW.isoformat())])
        # unclassified maujood hai: permanent verdict nahi
        self.assertEqual(metrics["unclassified"], 1)
        self.assertFalse(metrics["permanent_verdict_allowed"])

    def test_frozen_bands(self):
        self.assertEqual(scout_volume_band_1156(0.349),
                         "S1_below_0.50")
        self.assertEqual(scout_volume_band_1156(1.646),
                         "S4_1.50_below_2.00")
        self.assertEqual(scout_volume_band_1156(2.0),
                         "control_2.00_plus")
        self.assertEqual(friction_band_1156(0.211), "F1_0.20_0.22")
        self.assertEqual(friction_band_1156(0.20),
                         "control_0.20_or_below")
        self.assertEqual(friction_band_1156(0.31), "F4_above_0.30")

    def test_release_gate(self):
        held = cohort_release_gate([REC], completeness_pct=80,
                                   clustering_pct=99)
        self.assertFalse(held["publish_cohort_performance"])
        self.assertEqual(held["verdict"], "INSUFFICIENT_DATA")
        ok = cohort_release_gate([REC], completeness_pct=95,
                                 clustering_pct=95)
        self.assertTrue(ok["publish_cohort_performance"])
        self.assertFalse(ok["gate_change_allowed"])


if __name__ == "__main__":
    unittest.main()
