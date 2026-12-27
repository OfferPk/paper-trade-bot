"""Gemini Agent 1 hourly 2026-12-25 12:56 diagnostics.

1) Resolver queue: data_gap_retry sar par jam kar batch na rokay.
2) Slot audit: ghayb 5-min slot exact ginna.
3) Time-stop boundary: band 5m candle ka band waqt 4h se pehle
   ho to trade khuli, 4h poora honay wali candle par band.
"""
import json, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from paper_trade_bot.data import Candle
from paper_trade_bot.diagnostics import slot_audit
from paper_trade_bot.dream import (DreamScore,
    check_challenge_exit_sequential, new_challenge,
    open_challenge_trade, resolve_pending_counterfactuals)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))
START = datetime(2026, 12, 25, 0, 0, tzinfo=timezone.utc)


def rec(minutes=0, **kw):
    base = {"symbol": "XLMUSDT", "status": "tracking",
            "recorded_at": (START + timedelta(minutes=minutes)).isoformat(),
            "price_at_scan": 100.0,
            "friction_breakdown": {"stop_distance_pct": 2.0,
                                   "friction_r": 0.19}}
    base.update(kw)
    return base


def candles(n):
    return [{"open_time": START + timedelta(minutes=i),
             "high": 101.0, "low": 99.0, "close": 100.5}
            for i in range(n)]


class Test1256(unittest.TestCase):
    def test_data_gap_retry_queue_na_rokay(self):
        # 15 puranay data_gap_retry + 1 naya resolvable: batch 15
        # mein naya pehle aana chahiye, warna resolved hamesha 0.
        old = [rec(minutes=-1000 + i, seq_status="data_gap_retry")
               for i in range(15)]
        fresh = rec(minutes=0)
        now = START + timedelta(hours=5)
        s = resolve_pending_counterfactuals(
            old + [fresh], lambda *a: candles(400), now)
        self.assertEqual(s["attempted"], 15)
        self.assertEqual(fresh.get("seq_status"), "resolved")
        self.assertGreaterEqual(s["resolved"], 1)
        self.assertIn("reasons", s)
        self.assertEqual(fresh["last_attempt_reason"], "resolved")

    def test_slot_audit_missing(self):
        expected = ["11:59", "12:04", "12:09", "12:14", "12:19",
                    "12:24", "12:29", "12:34", "12:39", "12:44",
                    "12:49", "12:54"]
        executed = [s for s in expected if s != "12:34"]
        a = slot_audit(expected, executed)
        self.assertEqual(a["expected_slots"], 12)
        self.assertEqual(a["executed"], 11)
        self.assertEqual(a["missing_slots"], ["12:34"])

    def test_time_stop_boundary_band_candle(self):
        ch = new_challenge(CONFIG, created="2026-12-25")
        score = DreamScore(symbol="HYPEUSDT", kind="scout",
            tier="candidate", price=70.46, regime="trending",
            total=91.0, eligible=True, entry=70.46,
            stop=69.2771, target=72.2344, source="test")
        opened = datetime(2026, 12, 25, 8, 58, 27, tzinfo=PKT)
        open_challenge_trade(ch, score, CONFIG, now=opened)

        def candle(open_pkt):
            ms = int(open_pkt.timestamp() * 1000)
            return Candle(day=open_pkt.date(), symbol="HYPEUSDT",
                          open=70.58, high=70.90, low=70.10,
                          close=70.58, volume=1.0, open_time_ms=ms,
                          close_time_ms=ms + 5 * 60 * 1000)

        # 12:50 candle band 12:55 (< 4h 12:58:27): khuli barqarar
        closed = check_challenge_exit_sequential(
            ch, CONFIG,
            [candle(datetime(2026, 12, 25, 12, 50, tzinfo=PKT))],
            now=datetime(2026, 12, 25, 12, 58, tzinfo=PKT))
        self.assertIsNone(closed)
        self.assertIsNotNone(ch["open_trade"])
        # 12:55 candle band 13:00 (>= 4h): time-stop par band
        closed = check_challenge_exit_sequential(
            ch, CONFIG,
            [candle(datetime(2026, 12, 25, 12, 55, tzinfo=PKT))],
            now=datetime(2026, 12, 25, 13, 2, tzinfo=PKT))
        self.assertIsNotNone(closed)
        self.assertIn("time-stop", closed["exit_reason"])


if __name__ == "__main__":
    unittest.main()
