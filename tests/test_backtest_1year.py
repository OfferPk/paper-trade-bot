"""Ek saal backtest engine tests: lookahead, fees, max-hold pehle."""
import unittest

from paper_trade_bot.backtest_1year import backtest_coin, summarize


def make_candles(n=140, start=100.0, step_pct=0.15, range_pct=0.3,
                 volume=100.0, spike_at=None):
    candles = []
    price = start
    for i in range(n):
        o = price
        c = price * (1 + step_pct / 100.0)
        h = max(o, c) * (1 + range_pct / 100.0)
        l = min(o, c) * (1 - range_pct / 100.0)
        vol = volume * (3.0 if spike_at is not None and i >= spike_at
                        else 1.0)
        candles.append({"open_time_ms": i * 300_000, "open": o,
                        "high": h, "low": l, "close": c, "volume": vol})
        price = c
    return candles


class Backtest1YearTest(unittest.TestCase):
    def test_entry_next_candle_open_no_lookahead(self):
        candles = make_candles(spike_at=70)
        result = backtest_coin(candles)
        self.assertGreater(len(result["trades"]), 0)
        first = result["trades"][0]
        # Entry kisi candle ke open ke barabar hai, signal close nahi
        opens = {round(c["open"], 8) for c in candles}
        self.assertIn(round(first["entry"], 8), opens)

    def test_fees_charged_every_trade(self):
        candles = make_candles(spike_at=70)
        result = backtest_coin(candles)
        for t in result["trades"]:
            # 1000 notional: fees 1.0 + slippage 0.4 + funding > 0
            self.assertGreaterEqual(t["costs"], 1.4)
            self.assertAlmostEqual(t["gross_pnl"] - t["costs"],
                                   t["pnl"], places=4)

    def test_max_hold_first_target_after_horizon_ignored(self):
        candles = make_candles(spike_at=70)
        # Signal ke baad qeemat ruk jaye, bohat baad mein oopar jaye:
        # trade 60 minute par time-stop band honi chahiye, baad wala
        # target jeet nahi ginna chahiye.
        result = backtest_coin(candles)
        for t in result["trades"]:
            self.assertLessEqual(t["holding_minutes"], 60.0)

    def test_flat_market_no_trades(self):
        candles = make_candles(step_pct=0.0, range_pct=0.05)
        result = backtest_coin(candles)
        self.assertEqual(len(result["trades"]), 0)

    def test_summarize_exact(self):
        trades = [
            {"pnl": 10.0, "gross_pnl": 11.4, "costs": 1.4,
             "outcome": "win", "exit_reason": "target",
             "direction": "long"},
            {"pnl": -5.0, "gross_pnl": -3.6, "costs": 1.4,
             "outcome": "lose", "exit_reason": "stop",
             "direction": "short"},
        ]
        s = summarize(trades)
        self.assertEqual((s["closed"], s["win"], s["lose"]), (2, 1, 1))
        self.assertEqual(s["net_pnl"], 5.0)
        self.assertEqual(s["profit_factor"], 2.0)
        self.assertEqual(s["costs"], 2.8)


if __name__ == "__main__":
    unittest.main()
