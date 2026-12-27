"""Claude adaptive 2026-12-25 14:56 diagnostic tests.

Resolver registry (chaaron buckets), status vs run_attempted alag,
due + run_attempted 0 = violation, naya bucket registry baghair
violation, gap wajah codes, bad_record quarantine (retry nahi),
overlap_unverified jab exit_recorded_at/created_by_run na ho.
Qaida koi nahi badalta (80+, scout 2x, friction 0.20R barqarar).
"""
import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot.dream import (gap_reason_code,
                                   overlap_verification,
                                   resolve_pending_counterfactuals,
                                   resolver_registry_report)

PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 25, 14, 56, tzinfo=PKT)


def rec(hours_ago, **kw):
    r = {"symbol": "XLMUSDT", "price_at_scan": 0.12,
         "stop_distance_pct": 1.4,
         "recorded_at": (NOW - timedelta(hours=hours_ago)).isoformat()}
    r.update(kw)
    return r


def challenge(**kw):
    base = {name: [] for name in (
        "rejected_counterfactual_log", "capacity_blocked_log",
        "scout_volume_rejected_log", "friction_pullback_log")}
    base.update(kw)
    return base


class RegistryReport(unittest.TestCase):
    def test_due_with_zero_run_attempted_is_violation(self):
        ch = challenge(scout_volume_rejected_log=[rec(9)])
        out = resolver_registry_report(ch, NOW, {})
        self.assertFalse(out["ok"])
        self.assertTrue(any("scout_volume" in v
                            for v in out["violations"]))

    def test_due_with_attempt_is_ok(self):
        ch = challenge(scout_volume_rejected_log=[rec(9)])
        out = resolver_registry_report(
            ch, NOW, {"scout_volume_rejected_log": 1})
        self.assertTrue(out["ok"], out["violations"])
        bucket = out["buckets"]["scout_volume_rejected_log"]
        self.assertEqual(bucket["due"], 1)
        self.assertEqual(bucket["run_attempted"], 1)

    def test_unregistered_bucket_is_violation(self):
        ch = challenge(naya_counterfactual_log=[rec(9)])
        out = resolver_registry_report(ch, NOW, {})
        self.assertFalse(out["ok"])

    def test_fresh_record_not_due(self):
        ch = challenge(friction_pullback_log=[
            rec(1, limit_price=0.11, stop=0.10, target=0.13)])
        out = resolver_registry_report(ch, NOW, {})
        self.assertEqual(
            out["buckets"]["friction_pullback_log"]["due"], 0)


class GapCodes(unittest.TestCase):
    def test_bad_record(self):
        self.assertEqual(
            gap_reason_code({"symbol": "X", "price_at_scan": 0}),
            "bad_record")

    def test_http_error(self):
        self.assertEqual(
            gap_reason_code(rec(9, fetch_error="HTTPError")),
            "http_error")

    def test_empty_and_range(self):
        start = NOW - timedelta(hours=9)
        end = start + timedelta(hours=4)
        self.assertEqual(
            gap_reason_code(rec(9), [], start, end),
            "empty_response")
        candles = [{"open_time": start + timedelta(hours=2)}]
        self.assertEqual(
            gap_reason_code(rec(9), candles, start, end),
            "range_not_covered")

    def test_pullback_limit_is_not_bad_record(self):
        r = {"symbol": "X", "limit_price": 1.0,
             "data_gap_reason": "missing_bars"}
        self.assertEqual(gap_reason_code(r), "missing_bar")


class BadRecordQuarantine(unittest.TestCase):
    def test_bad_record_not_retried(self):
        bad = {"symbol": "XLMUSDT", "price_at_scan": 0,
               "recorded_at": (NOW - timedelta(hours=9)).isoformat()}
        s1 = resolve_pending_counterfactuals(
            [bad], lambda *a: [], NOW)
        self.assertEqual(s1["attempted"], 1)
        self.assertEqual(bad["gap_code"], "bad_record")
        self.assertEqual(bad["seq_status"], "quarantine_bad_record")
        s2 = resolve_pending_counterfactuals(
            [bad], lambda *a: [], NOW)
        self.assertEqual(s2["attempted"], 0)


class OverlapVerification(unittest.TestCase):
    def test_unverified_without_process_timestamps(self):
        closed = [{"symbol": "AEROUSDT",
                   "exit_at": "2026-12-25T03:58:00+00:00"}]
        open_t = {"symbol": "HYPEUSDT",
                  "opened_at": "2026-12-25T08:58:27+05:00"}
        out = overlap_verification(closed, open_t)
        self.assertEqual(out["verification"], "overlap_unverified")

    def test_verified_with_process_timestamps(self):
        closed = [{"symbol": "AEROUSDT",
                   "exit_at": "2026-12-25T03:58:00+00:00",
                   "exit_recorded_at": "2026-12-25T08:58:10+05:00"}]
        open_t = {"symbol": "HYPEUSDT",
                  "opened_at": "2026-12-25T08:58:27+05:00",
                  "created_by_run": "dream-scan-0856"}
        out = overlap_verification(closed, open_t)
        self.assertEqual(out["verification"], "verified_no_overlap")


if __name__ == "__main__":
    unittest.main()
