"""Claude adaptive 2026-12-25 12:56 diagnostic tests.

Resolver paanch counts, 6 ghantay purana record pending nahi,
episode_id dedupe (100 resolved = 100 primary episodes), aur
HYPE/AERO overlap timestamps ki tasdeeq. Qaida koi nahi badalta.
"""
import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot.dream import (assign_episode_ids,
                                   classify_resolver_record,
                                   resolver_five_counts,
                                   validate_no_position_overlap)

PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 25, 12, 56, tzinfo=PKT)


def rec(hours_ago, **kw):
    r = {"symbol": "XLMUSDT",
         "recorded_at": (NOW - timedelta(hours=hours_ago)).isoformat()}
    r.update(kw)
    return r


class ResolverFiveCounts(unittest.TestCase):
    def test_six_hour_old_never_pending(self):
        self.assertEqual(classify_resolver_record(rec(6), NOW),
                         "retryable_gap")

    def test_fresh_is_pending(self):
        self.assertEqual(classify_resolver_record(rec(1), NOW),
                         "pending")

    def test_resolved_and_permanent(self):
        self.assertEqual(
            classify_resolver_record(rec(9, seq_status="resolved"), NOW),
            "resolved")
        self.assertEqual(
            classify_resolver_record(
                rec(9, data_gap_reason="source_no_data"), NOW),
            "permanent_gap")

    def test_five_counts_sum_to_total(self):
        records = [rec(1), rec(6), rec(9, seq_status="resolved"),
                   rec(9, data_gap_reason="missing_bars"),
                   rec(9, permanent_gap=True)]
        out = resolver_five_counts(records, NOW)
        self.assertEqual(out["total"], 5)
        self.assertEqual(out["pending"], 1)
        self.assertEqual(out["resolved"], 1)
        self.assertEqual(out["permanent_gap"], 1)
        self.assertEqual(out["retryable_gap"], 2)
        self.assertEqual(
            out["resolved"] + out["pending"] + out["retryable_gap"]
            + out["permanent_gap"], out["total"])


class EpisodeIds(unittest.TestCase):
    def test_same_coin_window_one_primary(self):
        records = [rec(3), rec(2), rec(1)]
        assign_episode_ids(records, "scout_volume")
        primaries = [r for r in records if r["is_primary_episode"]]
        self.assertEqual(len(primaries), 1)
        self.assertEqual(len({r["episode_id"] for r in records}), 1)

    def test_after_window_new_episode(self):
        records = [rec(9), rec(1)]
        assign_episode_ids(records, "scout_volume")
        self.assertTrue(all(r["is_primary_episode"] for r in records))
        self.assertEqual(len({r["episode_id"] for r in records}), 2)


class HypeOverlapTimestamps(unittest.TestCase):
    def test_aero_exit_before_hype_entry_no_overlap(self):
        closed = [{"symbol": "AEROUSDT",
                   "exit_at": "2026-12-25T03:58:00+00:00"}]
        open_t = {"symbol": "HYPEUSDT",
                  "opened_at": "2026-12-25T08:58:27.869715+05:00"}
        out = validate_no_position_overlap(closed, open_t)
        self.assertFalse(out["overlap"])
        self.assertNotIn("invalid_backdated", open_t)


if __name__ == "__main__":
    unittest.main()
