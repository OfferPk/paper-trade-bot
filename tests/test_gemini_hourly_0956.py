import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot.dream import resolve_pending_counterfactuals

START = datetime(2026, 12, 25, 0, 0, tzinfo=timezone.utc)


def rec(minutes=0, **kw):
    base = {"symbol": "XLMUSDT", "status": "tracking",
            "recorded_at": (START + timedelta(minutes=minutes)).isoformat(),
            "price_at_scan": 100.0,
            "friction_breakdown": {"stop_distance_pct": 2.0,
                                   "friction_r": 0.19}}
    base.update(kw)
    return base


def candles(n, high=101.0, low=99.0, close=100.5):
    return [{"open_time": START + timedelta(minutes=i),
             "high": high, "low": low, "close": close}
            for i in range(n)]


class Resolver0956(unittest.TestCase):
    def test_incomplete_candle_ignored(self):
        # now horizon se pehle, aakhri candle chalti hui (stop wick)
        cs = candles(60) + [{"open_time": START + timedelta(minutes=60),
                             "high": 101.0, "low": 90.0, "close": 91.0}]
        r = rec()
        now = START + timedelta(minutes=60, seconds=30)
        s = resolve_pending_counterfactuals([r], lambda *a: cs, now)
        self.assertEqual(s["still_tracking"], 1)
        self.assertNotEqual(r.get("seq_status"), "resolved")

    def test_missing_minutes_data_gap_not_time_stop(self):
        r = rec()
        now = START + timedelta(hours=5)
        s = resolve_pending_counterfactuals(
            [r], lambda *a: candles(60), now)
        self.assertEqual(s["data_gap"], 1)
        self.assertEqual(r["seq_status"], "data_gap_retry")
        self.assertNotIn("outcome", r)

    def test_sl_first_and_derived_levels(self):
        cs = candles(240)
        cs[10] = {"open_time": START + timedelta(minutes=10),
                  "high": 110.0, "low": 90.0, "close": 100.0}
        r = rec()
        now = START + timedelta(hours=5)
        s = resolve_pending_counterfactuals([r], lambda *a: cs, now)
        self.assertEqual(s["resolved"], 1)
        self.assertEqual(r["outcome"], "stop")
        self.assertTrue(r["levels_derived"])
        self.assertAlmostEqual(r["net_r"], -1.19, places=4)

    def test_batch_limit_and_idempotent(self):
        recs = [rec(minutes=i) for i in range(20)]
        now = START + timedelta(hours=6)
        fetch = lambda *a: candles(400)
        s = resolve_pending_counterfactuals(recs, fetch, now)
        self.assertEqual(s["attempted"], 15)
        first = [dict(r) for r in recs[:15]]
        resolve_pending_counterfactuals(recs, fetch, now)
        for a, b in zip(first, recs[:15]):
            self.assertEqual(a.get("net_r"), b.get("net_r"))
            self.assertEqual(a.get("resolved_at"), b.get("resolved_at"))


if __name__ == "__main__":
    unittest.main()
