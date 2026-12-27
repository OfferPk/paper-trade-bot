"""Claude adaptive 2026-12-25 22:56 diagnostic tests.

Gap code resolved par nahi ginna, resolved_by breakdown
(status horizon alag, seq alag, pullback_sim alag), bucket
invariants, independent exit replay (stop pehle, gap-open,
time-stop). Qaida koi nahi badalta.
"""
import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot.diagnostics import (
    bucket_state_invariants, independent_exit_replay)
from paper_trade_bot.dream import (
    resolver_health, resolver_registry_report)

NOW = datetime(2026, 12, 25, 18, 0, tzinfo=timezone.utc)


def challenge():
    return {
        "rejected_counterfactual_log": [
            {"status": "resolved", "seq_status": "data_gap_retry",
             "gap_code": "empty_response",
             "recorded_at": "2026-12-24T00:00:00+00:00"},
            {"status": "tracking", "seq_status": "resolved",
             "recorded_at": "2026-12-24T00:00:00+00:00"},
            {"status": "tracking", "seq_status": "data_gap_retry",
             "gap_code": "missing_bar",
             "recorded_at": "2026-12-24T00:00:00+00:00"},
        ],
        "capacity_blocked_log": [],
        "scout_volume_rejected_log": [],
        "friction_pullback_log": [
            {"status": "closed",
             "recorded_at": "2026-12-24T00:00:00+00:00"},
            {"status": "expired_no_fill",
             "recorded_at": "2026-12-24T00:00:00+00:00"},
            {"status": "tracking",
             "recorded_at": "2026-12-24T00:00:00+00:00"},
        ],
        "eligible_skip_log": [],
    }


class ResolvedByTest(unittest.TestCase):
    def test_health_resolved_by_breakdown(self):
        health = resolver_health(challenge())
        rej = health["rejected_counterfactual_log"]
        self.assertEqual(rej["resolved"], 2)
        self.assertEqual(rej["resolved_by"],
                         {"status_horizon": 1, "seq": 1,
                          "pullback_sim": 0, "unknown": 0})
        self.assertEqual(rej["horizon_only_resolved"], 1)
        self.assertEqual(rej["sequential_resolved"], 1)
        pull = health["friction_pullback_log"]
        self.assertEqual(pull["resolved"], 2)
        self.assertEqual(pull["resolved_by"]["pullback_sim"], 2)
        self.assertEqual(
            sum(pull["resolved_by"].values()), pull["resolved"])

    def test_registry_gap_sirf_ghair_resolved_par(self):
        registry = resolver_registry_report(
            challenge(), NOW,
            {"rejected_counterfactual_log": 3,
             "capacity_blocked_log": 0,
             "scout_volume_rejected_log": 0,
             "friction_pullback_log": 3,
             "eligible_skip_log": 0})
        bucket = registry["buckets"]["rejected_counterfactual_log"]
        self.assertEqual(bucket["gap_reason_counts"],
                         {"missing_bar": 1})
        self.assertEqual(bucket["gap_on_resolved"], 1)

    def test_bucket_invariants_gap_on_resolved_violation(self):
        out = bucket_state_invariants(
            challenge()["rejected_counterfactual_log"],
            health_resolved=2, registry_resolved=2)
        self.assertEqual(out["total"], 3)
        self.assertEqual(out["resolved"], 2)
        self.assertEqual(out["data_gap"], 1)
        self.assertEqual(out["open"], 0)
        self.assertFalse(out["ok"])  # gap code resolved par hai
        clean = bucket_state_invariants(
            [{"status": "tracking", "seq_status": "resolved"}])
        self.assertTrue(clean["ok"])


class IndependentReplayTest(unittest.TestCase):
    def candle(self, o, h, low, c, minutes=5):
        return {"open": o, "high": h, "low": low, "close": c,
                "close_time": NOW + timedelta(minutes=minutes)}

    def test_stop_target_dono_hon_to_stop_pehle(self):
        out = independent_exit_replay(
            [self.candle(100, 110, 90, 105)], entry=100, stop=95,
            target=108, quantity=1, actual_risk=5, entry_at=NOW)
        self.assertEqual(out["exit_reason"], "stop-loss")
        self.assertLess(out["pnl"], 0)

    def test_gap_open_stop_se_neechay_open_fill(self):
        out = independent_exit_replay(
            [self.candle(90, 92, 89, 91)], entry=100, stop=95,
            target=108, quantity=1, actual_risk=5, entry_at=NOW)
        self.assertEqual(out["exit_reason"], "stop-loss-gap-open")
        self.assertEqual(out["exit"], 90)

    def test_time_stop_deadline_ke_baad_pehli_band_candle(self):
        out = independent_exit_replay(
            [self.candle(100, 101, 99, 100.5, minutes=60),
             self.candle(101, 102, 100, 101.5, minutes=300)],
            entry=100, stop=95, target=108, quantity=1,
            actual_risk=5, entry_at=NOW, time_stop_hours=4)
        self.assertTrue(out["exit_reason"].startswith("time-stop"))
        self.assertEqual(out["exit"], 101.5)

    def test_exit_na_mile_to_data_gap(self):
        out = independent_exit_replay(
            [self.candle(100, 101, 99, 100.5)], entry=100,
            stop=95, target=108, quantity=1, actual_risk=5,
            entry_at=NOW)
        self.assertEqual(out["state"], "data_gap")
        self.assertIsNone(out["pnl"])


if __name__ == "__main__":
    unittest.main()
