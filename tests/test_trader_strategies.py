"""Trader strategy one-by-one test + 1000->10000 hisaab tests."""
import json
import tempfile
import unittest
from pathlib import Path

from paper_trade_bot.trader_library import load_library
from paper_trade_bot.trader_strategies import (
    STRATEGIES, backtest_strategy, common_themes,
    ensure_paper_account, signal_for, simulate_paper_account,
    verified_traders, _indicators)


def candles(n=400, start=100.0, step=0.05):
    out, price = [], start
    for i in range(n):
        price += step
        out.append({"symbol": "TESTUSDT",
                    "open_time_ms": i * 900_000,
                    "open": price, "high": price * 1.002,
                    "low": price * 0.998, "close": price * 1.001,
                    "volume": 1000.0})
    return out


class TestTraderStrategies(unittest.TestCase):
    def test_library_60_and_verified_16(self):
        traders = load_library()["traders"]
        self.assertEqual(len(traders), 60)
        self.assertEqual(len(verified_traders(traders)), 26)

    def test_common_themes_exact_counts(self):
        traders = load_library()["traders"]
        themes = common_themes(traders)
        self.assertTrue(themes)
        for t in themes:
            self.assertEqual(t["traders_count"], len(t["traders"]))
            self.assertLessEqual(t["traders_count"], 60)

    def test_strategies_have_trader_rule_note(self):
        self.assertEqual(len(STRATEGIES), 11)  # 10 + verified default
        keys = [s["key"] for s in STRATEGIES]
        self.assertIn("verified16_default", keys)
        for s in STRATEGIES:
            self.assertTrue(s["trader"] and s["rule"] and s["note"])

    def test_signal_no_lookahead_warmup(self):
        c = candles()
        ind = _indicators(c)
        self.assertIsNone(signal_for("dennis_turtle_20", c, ind, 100))

    def test_backtest_runs_and_counts(self):
        r = backtest_strategy("seykota_ema_cross", candles(), 15)
        self.assertEqual(r["candles"], 400)
        for t in r["trades"]:
            self.assertIn(t["outcome"], ("win", "lose", "breakeven"))
            self.assertAlmostEqual(t["pnl"],
                                   max(t["gross_pnl"] - t["costs"],
                                       -20.0), places=4)

    def test_paper_account_1000_to_10000_separate(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "paper.json"
            a = ensure_paper_account(p)
            self.assertEqual(a["balance"], 1000.0)
            self.assertEqual(a["target_balance"], 10000.0)
            self.assertEqual(a["default_strategy"],
                             "verified16_default")
            self.assertIn("old_balances_snapshot", a)
            # Dobara bulane par balance reset nahi hota
            a["balance"] = 1234.0
            p.write_text(json.dumps(a))
            self.assertEqual(ensure_paper_account(p)["balance"],
                             1234.0)

    def test_simulate_account_exact(self):
        trades = [
            {"opened_at_ms": 1, "exit_at_ms": 2, "entry": 100.0,
             "stop": 99.0, "gross_pnl": 2.0, "costs": 0.14},
            {"opened_at_ms": 3, "exit_at_ms": 4, "entry": 100.0,
             "stop": 99.0, "gross_pnl": -1.0, "costs": 0.14},
            # Overlap wala skip hoga
            {"opened_at_ms": 3, "exit_at_ms": 9, "entry": 100.0,
             "stop": 99.0, "gross_pnl": 50.0, "costs": 0.14},
        ]
        r = simulate_paper_account(trades)
        self.assertEqual(r["closed"], 2)
        self.assertEqual(r["win"], 1)
        self.assertEqual(r["lose"], 1)
        self.assertFalse(r["target_hit"])


if __name__ == "__main__":
    unittest.main()
