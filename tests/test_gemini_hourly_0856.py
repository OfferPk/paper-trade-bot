"""Gemini Agent 1 hourly 2026-12-25 08:56 diagnostic tests.

Counterfactual resolver + daily-cap record + post-exit continuation.
Koi qaida nahi badalta; 100x retire sirf QAIDA-TABDEELI note hai.
"""
import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot.dream import (
    DAILY_CAP_COUNTERFACTUAL_REVIEW, LEVERAGE_RETIRE_NOTE_0856,
    build_daily_cap_blocked_scalp_record, post_exit_continuation_record,
    resolve_counterfactual_sequential)

NOW = datetime(2026, 12, 25, 8, 56, tzinfo=timezone.utc)


def candle(minutes, high, low, close):
    return {"open_time": NOW + timedelta(minutes=minutes),
            "high": high, "low": low, "close": close}


def record():
    return {"symbol": "HYPEUSDT", "recorded_at": NOW.isoformat(),
            "entry_price": 100.0, "stop_price": 98.0,
            "target_price": 103.0, "status": "tracking"}


class ResolverTest(unittest.TestCase):
    def test_sl_first_tie_breaker(self):
        rec = resolve_counterfactual_sequential(
            record(), [candle(1, 103.5, 97.5, 102.0)],
            NOW + timedelta(hours=1), round_trip_cost_r=0.1)
        self.assertEqual(rec["outcome"], "stop")
        self.assertEqual(rec["net_r"], -1.1)
        self.assertEqual(rec["status"], "resolved")

    def test_target_and_costs(self):
        rec = resolve_counterfactual_sequential(
            record(), [candle(1, 101.0, 99.0, 100.5),
                       candle(2, 103.2, 100.0, 103.0)],
            NOW + timedelta(hours=1), round_trip_cost_r=0.2)
        self.assertEqual(rec["outcome"], "target")
        self.assertAlmostEqual(rec["net_r"], 1.3)
        self.assertAlmostEqual(rec["mfe_r"], 1.6)

    def test_time_stop_after_horizon(self):
        rec = resolve_counterfactual_sequential(
            record(), [candle(1, 101.0, 99.5, 100.8)],
            NOW + timedelta(hours=5))
        self.assertEqual(rec["outcome"], "time_stop")
        self.assertAlmostEqual(rec["gross_r"], 0.4)

    def test_still_tracking_before_horizon(self):
        rec = resolve_counterfactual_sequential(
            record(), [candle(1, 101.0, 99.5, 100.8)],
            NOW + timedelta(hours=1))
        self.assertEqual(rec["status"], "tracking")

    def test_idempotent(self):
        rec = resolve_counterfactual_sequential(
            record(), [candle(1, 103.5, 99.0, 103.0)],
            NOW + timedelta(hours=1))
        again = resolve_counterfactual_sequential(
            rec, [candle(2, 90.0, 80.0, 85.0)],
            NOW + timedelta(hours=2))
        self.assertEqual(again["outcome"], "target")

    def test_data_gap_not_faked(self):
        rec = resolve_counterfactual_sequential(
            record(), [], NOW + timedelta(hours=5))
        self.assertEqual(rec["status"], "tracking")
        self.assertIn("data_gap", rec)


class DailyCapRecordTest(unittest.TestCase):
    def test_horizons_5_15_30_and_review_bar(self):
        rec = build_daily_cap_blocked_scalp_record(
            "SOLUSDT", "50x", "daily_exit_cap", 61.51, 61.36, 61.74,
            0.14, 60.29, NOW)
        self.assertEqual(sorted(rec["horizons_minutes"]),
                         ["15", "30", "5"])
        self.assertEqual(
            DAILY_CAP_COUNTERFACTUAL_REVIEW[
                "decision_min_resolved_independent"], 50)

    def test_bad_block_reason_rejected(self):
        with self.assertRaises(ValueError):
            build_daily_cap_blocked_scalp_record(
                "SOLUSDT", "50x", "mood", 1, 0.9, 1.1, 0.1, 0.8, NOW)


class NoteTest(unittest.TestCase):
    def test_100x_retire_is_note_only(self):
        self.assertIn("QAIDA-TABDEELI",
                      LEVERAGE_RETIRE_NOTE_0856["label"])
        self.assertEqual(LEVERAGE_RETIRE_NOTE_0856["100x_kill_switch"]
                         ["balance_floor_usdt"], 8.00)

    def test_post_exit_fields(self):
        rec = post_exit_continuation_record(
            {"entry": 0.401, "entry_fill": 0.4012005,
             "stop": 0.391082, "mfe_r_v2": 0.9882},
            0.4075, 0.4761)
        self.assertIsNone(rec["post_timestop_4h_r"])
        self.assertAlmostEqual(rec["giveback_r"], 0.3656, places=3)


if __name__ == "__main__":
    unittest.main()
