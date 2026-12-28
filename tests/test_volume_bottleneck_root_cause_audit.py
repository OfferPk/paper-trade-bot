import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.volume_bottleneck_root_cause_audit import (  # noqa: E402
    audit_records, summarise)


def rec(**kw):
    base = {"signal_id": "s1", "event_id": "e1", "symbol": "KIIUSDT",
            "metric": "scout_volume_2x", "signal_timestamp": 100,
            "source_timestamp": 100, "candle_interval": "1h",
            "signal_volume": 94.2, "baseline_volume": 100.0,
            "regime": "trending"}
    base.update(kw)
    return base


class VolumeBottleneckAuditTest(unittest.TestCase):
    def test_metrics_kept_separate(self):
        out = summarise([rec(), rec(signal_id="s2", event_id="e2",
                                     metric="cohort_volume_ge_3",
                                     signal_volume=250.0)])
        self.assertEqual(out["per_metric"]["scout_volume_2x"]["rejected"], 1)
        self.assertEqual(
            out["per_metric"]["cohort_volume_ge_3"]["rejected"], 1)
        self.assertFalse(out["gate_relaxation_evidence"])
        self.assertIsNone(out["threshold_recommendation"])

    def test_zero_baseline_is_data_gap_not_zero_ratio(self):
        row = audit_records([rec(baseline_volume=0)])["records"][0]
        self.assertIsNone(row["volume_ratio"])
        self.assertIn("ZERO_BASELINE_VOLUME", row["data_quality_errors"])
        self.assertEqual(row["status"], "DATA_GAP")

    def test_missing_and_incomplete_candle_flagged(self):
        row = audit_records([rec(baseline_volume=None, candle_complete=False,
                                 missing_candles=2)])["records"][0]
        self.assertIn("MISSING_FIELD", row["data_quality_errors"])
        self.assertIn("INCOMPLETE_CANDLE", row["data_quality_errors"])
        self.assertIn("MISSING_CANDLES", row["data_quality_errors"])

    def test_duplicate_signal_counted_once(self):
        out = audit_records([rec(), rec()])
        self.assertEqual(len(out["records"]), 1)
        self.assertEqual(out["duplicate_signal_ids"], 1)

    def test_future_source_timestamp_and_baseline_mismatch(self):
        row = audit_records([rec(source_timestamp=200,
                                 volume_ratio=9.9)])["records"][0]
        self.assertIn("TIMESTAMP_MISMATCH_FUTURE_SOURCE",
                      row["data_quality_errors"])
        self.assertIn("BASELINE_CALCULATION_MISMATCH",
                      row["data_quality_errors"])

    def test_input_immutable_and_hash_stable(self):
        rows = [rec()]
        snapshot = copy.deepcopy(rows)
        first = audit_records(rows)["records"][0]
        self.assertEqual(rows, snapshot)
        self.assertEqual(first["record_hash"],
                         audit_records(rows)["records"][0]["record_hash"])

    def test_insufficient_data_verdict_below_95(self):
        out = summarise([rec(), rec(signal_id="s2", event_id=None,
                                     baseline_volume=None)])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(out["independent_events"], 1)


if __name__ == "__main__":
    unittest.main()
