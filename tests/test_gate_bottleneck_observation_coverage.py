"""Gate bottleneck + observation coverage audit (ChatGPT 2026-12-28 11:01)."""
import copy
import os
import sys
import unittest

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "src"))

from paper_trade_bot.gate_bottleneck_observation_coverage import (
    candidate_observation_records,
    gate_funnel_audit,
    sympathy_coverage_audit,
    validation_verdict,
)


def _candidate(**overrides):
    rec = {
        "signal_id": "MBG-1",
        "event_id": "evt-mbg",
        "symbol": "MBGUSDT",
        "direction": "long",
        "timestamp": "2026-12-28T10:57:00+05:00",
        "raw_score": 88.25,
        "effective_score": 88.25,
        "volume_ratio": 0.963,
        "friction_r": 0.221,
        "macro_status": "FAIL",
        "primary_rejection_reason": "scout_volume",
        "all_rejection_reasons": ["scout_volume", "macro", "friction"],
        "regime": "ranging",
        "gate_config_hash": "cfg-1",
        "horizon_results": {
            "1H": {"status": "PENDING"},
            "4H": {"status": "RESOLVED", "fill_status": "LIMIT_TOUCH",
                   "net_r": 1.5},
            "24H": {"status": "RESOLVED", "fill_status": "NO_FILL",
                    "net_r": 2.0},
        },
    }
    rec.update(overrides)
    return rec


class CandidateObservationTest(unittest.TestCase):
    def test_multi_gate_one_event_counterfactual_only(self):
        out = candidate_observation_records([_candidate()])
        row = out["candidates"][0]
        self.assertTrue(row["multi_gate"])
        self.assertEqual(out["independent_events"], 1)
        self.assertFalse(row["execution_assumed"])
        self.assertTrue(row["counterfactual_only"])
        self.assertFalse(row["missed_profit"])
        self.assertTrue(row["record_hash"])

    def test_duplicate_signal_counted_once(self):
        out = candidate_observation_records([_candidate(), _candidate()])
        self.assertEqual(len(out["candidates"]), 1)
        self.assertEqual(out["duplicates_skipped"], 1)

    def test_limit_touch_and_no_fill_carry_no_pnl(self):
        row = candidate_observation_records([_candidate()])["candidates"][0]
        self.assertEqual(row["horizons"]["4H"]["status"], "FILL_UNVERIFIED")
        self.assertIsNone(row["horizons"]["4H"]["net_r"])
        self.assertIsNone(row["horizons"]["24H"]["net_r"])
        self.assertEqual(row["horizons"]["1H"]["status"], "PENDING")

    def test_missing_field_is_data_gap_never_zero_and_input_untouched(self):
        rec = _candidate(volume_ratio=None)
        original = copy.deepcopy(rec)
        row = candidate_observation_records([rec])["candidates"][0]
        self.assertEqual(row["status"], "DATA_GAP")
        self.assertIn("volume_ratio", row["missing_fields"])
        self.assertIsNone(row["volume_ratio"])
        self.assertEqual(rec, original)


class GateFunnelTest(unittest.TestCase):
    def test_volume_bands_and_gate_failures(self):
        checks = [
            {"signal_id": "a", "event_id": "e1", "direction_pass": True,
             "volume_ratio": 1.634, "volume_baseline": 100.0,
             "all_rejection_reasons": ["volume>=3"]},
            {"signal_id": "b", "event_id": "e1", "direction_pass": False,
             "volume_ratio": 3.5, "volume_baseline": 100.0,
             "all_rejection_reasons": ["trend"]},
            {"signal_id": "a", "event_id": "e1", "direction_pass": True,
             "volume_ratio": 1.634, "volume_baseline": 100.0,
             "all_rejection_reasons": ["volume>=3"]},
        ]
        out = gate_funnel_audit(checks)
        self.assertEqual(out["checks"], 2)
        self.assertEqual(out["duplicates_skipped"], 1)
        self.assertEqual(out["independent_events"], 1)
        self.assertEqual(out["volume_bands"]["1.5-<2.0"], 1)
        self.assertEqual(out["volume_bands"]["3.0+"], 1)
        self.assertEqual(out["gate_failures"]["volume>=3"], 1)
        self.assertFalse(out["volume_threshold_changed"])

    def test_missing_volume_baseline_is_data_gap(self):
        out = gate_funnel_audit([{
            "signal_id": "x", "event_id": "e9", "direction_pass": True,
            "volume_ratio": 5.0, "volume_baseline": None,
            "all_rejection_reasons": [],
        }])
        self.assertEqual(out["volume_bands"]["DATA_GAP"], 1)
        self.assertEqual(out["volume_bands"]["3.0+"], 0)


class SympathyCoverageTest(unittest.TestCase):
    def test_no_leader_is_valid_observation(self):
        out = sympathy_coverage_audit([{
            "scan_id": "s1", "timestamp": "2026-12-28T10:57:00+05:00",
            "universe_size": 160, "leader_count": 0,
            "correlation_coverage": 1.0, "candidate_count": 0,
            "approved_count": 0, "rejected_count": 0,
            "finder_version": "v1", "verifier_version": "v1",
            "missing_symbols": [],
        }])
        self.assertEqual(out["scans"][0]["status"], "NO_LEADER_FOUND")
        self.assertFalse(out["scans"][0]["missed_profit"])

    def test_missing_data_is_data_gap_not_no_leader(self):
        out = sympathy_coverage_audit([{
            "scan_id": "s2", "leader_count": 0,
            "correlation_coverage": None,
            "missing_symbols": ["BTCUSDT"],
        }])
        self.assertEqual(out["scans"][0]["status"], "DATA_GAP")
        self.assertIsNone(out["mean_correlation_coverage"])


class ValidationVerdictTest(unittest.TestCase):
    def test_below_bars_insufficient_and_gate_change_never_allowed(self):
        out = validation_verdict(29, 1.0, 1.0, True)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["gate_change_allowed"])
        out = validation_verdict(150, 0.99, 0.99, True)
        self.assertEqual(out["verdict"], "ELIGIBLE_FOR_REVIEW")
        self.assertFalse(out["gate_change_allowed"])


if __name__ == "__main__":
    unittest.main()
