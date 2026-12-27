"""Claude report #19 audit: backtest truncation (lookahead) tasdeeq.

Claude ka ek kaam: data ko waqt t par kaat kar trade nikalo, phir
poore data se — t se pehle band trades dono mein bilkul ek hon.
Saath live/backtest signal farq label ki jaanch (5m backtest vs
1m/3m/5m live scalp). Audit ke liye gate config naram hai taake
kaafi trades banein; strategy qaiday nahi badlay. Sirf paper.
"""
import math
import unittest

from paper_trade_bot import backtest_1year
from paper_trade_bot.backtest_1year import backtest_coin

AUDIT_CFG = {"learning_momentum_pct": 0.05,
             "learning_volume_ratio": 1.0,
             "cost_cap_multiple": 1.0}


def make_series(n=3000):
    candles = []
    price = 100.0
    for i in range(n):
        drift = 0.0012 * math.sin(i / 40.0)
        o = price
        c = price * (1 + drift)
        candles.append({
            "open_time_ms": i * 300_000, "open": o,
            "high": max(o, c) * 1.0015, "low": min(o, c) * 0.9985,
            "close": c,
            "volume": 100.0 * (3.0 if i % 97 < 20 else 1.0),
        })
        price = c
    return candles


def closed_before(trades, cut_ms):
    return [t for t in trades
            if t["opened_at_ms"] + t["holding_minutes"] * 60_000 <= cut_ms]


class TruncationAuditTest(unittest.TestCase):
    def test_truncated_trades_match_full_up_to_cut(self):
        candles = make_series()
        full = backtest_coin(candles, AUDIT_CFG)["trades"]
        self.assertGreater(len(full), 20)
        for cut in (1000, 2000, 2500):
            truncated = backtest_coin(candles[:cut], AUDIT_CFG)["trades"]
            cut_ms = candles[cut - 1]["open_time_ms"]
            self.assertEqual(closed_before(full, cut_ms),
                             closed_before(truncated, cut_ms))

    def test_entry_is_candle_open_after_signal(self):
        candles = make_series()
        trades = backtest_coin(candles, AUDIT_CFG)["trades"]
        opens = {c["open_time_ms"]: c["open"] for c in candles}
        self.assertGreater(len(trades), 0)
        for t in trades:
            self.assertIn(t["opened_at_ms"], opens)
            self.assertAlmostEqual(t["entry"], opens[t["opened_at_ms"]],
                                   places=8)

    def test_interval_difference_labelled(self):
        doc = backtest_1year.__doc__ or ""
        self.assertIn("5m", doc)
        self.assertIn("1m/3m", doc)


if __name__ == "__main__":
    unittest.main()
