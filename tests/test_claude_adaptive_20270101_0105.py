"""Claude CFO mukhtasar mashwara 2027-01-01 02:12 PKT.

XRP jaanch: diary ka 0.7513 asal mein 19:00 PKT 60m candle ka close
tha, entry 21:01 par — yani danger signal aakhri band candle ke
bajaye us se pehli candle par ban raha tha (scan_shadow len-2 aur
signal_for ki i+1 wali shart). Fix: live scan aakhri band candle
(len-1) par, backtest purani shart par barqarar. Qaida nahi badla.
"""
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from paper_trade_bot import danger_skills
from paper_trade_bot.danger_skills import scan_shadow, signal_for

PKT = timezone(timedelta(hours=5))


def candles(n=260, start_ms=1798700000000):
    out, p = [], 100.0
    for i in range(n):
        p *= 0.999
        out.append({"symbol": "TESTUSDT", "open": p, "high": p * 1.002,
                    "low": p * 0.998, "close": p, "volume": 100,
                    "open_time_ms": start_ms + i * 3600000})
    return out


def falling_ind(n=260):
    base = {"atr": 1.0, "volume_ratio": 2.0, "rsi": 40.0, "ema50": 90.0,
            "ema200": 95.0, "ema20": 1000.0, "ema10": 1000.0,
            "prior_low20": 1.0}
    ind = [dict(base) for _ in range(n)]
    # pichli candle EMA20 ke oopar band, aakhri neechay (reclaim fail)
    ind[-2]["ema20"] = 1.0
    for j in range(n - 6, n - 1):
        ind[j]["ema20"] = 1.0
    return ind


class T(unittest.TestCase):
    def test_live_signal_last_closed_candle(self):
        c, ind = candles(), falling_ind()
        sig = signal_for("falling_market_short", c, ind, len(c) - 1,
                         live=True)
        self.assertIsNotNone(sig)
        self.assertEqual(sig["direction"], "short")

    def test_backtest_guard_unchanged(self):
        c, ind = candles(), falling_ind()
        self.assertIsNone(
            signal_for("falling_market_short", c, ind, len(c) - 1))

    def test_scan_shadow_uses_last_candle_and_bar_times(self):
        c = candles()
        seen = []

        def fake(key, candles_, ind, i, btc=None, live=False):
            seen.append((i, live))
            if len(seen) == 1:
                return {"direction": "short", "stop_dist": 1.0, "rr": 2.5,
                        "hold_hours": 48}
            return None

        last_open = datetime.fromtimestamp(
            c[-1]["open_time_ms"] / 1000, tz=PKT)
        now = last_open + timedelta(minutes=61)
        with mock.patch.object(danger_skills, "signal_for", fake):
            _led, found, opened = scan_shadow(
                {"TESTUSDT": c}, 60,
                {"paper_only": True, "scans": 0, "candidates": 0,
                 "open_trade": None, "closed_trades": []},
                now=now,
                live_prices={"TESTUSDT": {"price": 50.0,
                                          "source": "test",
                                          "fetched_at_pkt": now.isoformat()}})
        self.assertTrue(seen)
        self.assertTrue(all(i == len(c) - 1 and live for i, live in seen))
        self.assertEqual(len(found), 1)
        bar_open = datetime.fromisoformat(found[0]["signal_bar_open_at_pkt"])
        bar_close = datetime.fromisoformat(
            found[0]["signal_bar_close_at_pkt"])
        self.assertEqual(bar_open, last_open)
        self.assertEqual(bar_close - bar_open, timedelta(minutes=60))
        self.assertEqual(found[0]["signal_age_seconds"], 60.0)
        self.assertIsNotNone(opened)
        self.assertEqual(opened["signal_age_seconds"], 60.0)


if __name__ == "__main__":
    unittest.main()
