import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from paper_trade_bot.data import Candle
from paper_trade_bot.ledger import (LedgerError, check_exits, days_held,
                                    load_ledger, new_ledger, paper_buy,
                                    paper_close, save_ledger, stats)
from paper_trade_bot.risk import (check_limits, position_size, risk_amount,
                                  risk_pct_for, risk_reward)

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config.json")
                    .read_text(encoding="utf-8"))


def buy(ledger, symbol="BTCUSDT", entry=100.0, stop=98.0, target=103.0,
        day=date(2026, 12, 24)):
    return paper_buy(ledger, CONFIG, symbol=symbol, entry=entry, stop=stop,
                     target=target, risk_amount=5.0, reason="test",
                     checklist_summary="pass", source="test", entry_date=day)


class TestRisk(unittest.TestCase):
    def test_risk_pct_first_30_is_half_percent(self):
        self.assertEqual(risk_pct_for(0, CONFIG), 0.5)
        self.assertEqual(risk_pct_for(29, CONFIG), 0.5)
        self.assertEqual(risk_pct_for(30, CONFIG), 1.0)

    def test_risk_amount_usdt(self):
        # 1,000 USDT ka 0.5% = 5 USDT
        self.assertEqual(risk_amount(1000, 0, CONFIG), 5.0)

    def test_position_size_fractional_crypto(self):
        # risk 5, stop faasla 2 => 2.5 units, lekin value hadd 250 USDT
        # entry 100 par fees mila kar hadd ke andar.
        qty = position_size(100.0, 98.0, 5.0, CONFIG)
        self.assertLess(qty, 2.5)
        # Fees 0.1% + slippage 0.05% mila kar hadd 250 ke andar.
        self.assertAlmostEqual(qty * 100 * 1.0015, 250.0, places=3)

    def test_position_size_btc_price_fractional(self):
        # BTC jaisi bari qeemat par bhi fractional quantity banti hai.
        qty = position_size(48448.0, 47000.0, 5.0, CONFIG)
        self.assertGreater(qty, 0)
        self.assertLess(qty, 0.01)

    def test_position_size_bad_stop(self):
        with self.assertRaises(ValueError):
            position_size(100.0, 100.0, 5.0, CONFIG)

    def test_risk_reward(self):
        self.assertAlmostEqual(risk_reward(100.0, 98.0, 103.0), 1.5)

    def test_check_limits_cash_reserve(self):
        problems = check_limits(cash=600, capital=1000, open_positions=0,
                                position_value=200, new_trades_today=0,
                                weekly_loss=0, config=CONFIG)
        self.assertTrue(any("cash" in p for p in problems))

    def test_check_limits_daily_trade(self):
        problems = check_limits(cash=1000, capital=1000, open_positions=0,
                                position_value=100, new_trades_today=1,
                                weekly_loss=0, config=CONFIG)
        self.assertTrue(any("daily" in p for p in problems))


class TestLedger(unittest.TestCase):
    def test_buy_and_win_close_with_fees(self):
        ledger = new_ledger(1000)
        pos = buy(ledger)
        self.assertGreater(pos["quantity"], 0)
        # Slippage se fill 100.05, quantity risk faaslay se kam, cost
        # 250 hadd ke andar — cash 750 se oopar rehta hai.
        self.assertEqual(pos["quoted_entry"], 100.0)
        self.assertAlmostEqual(pos["entry"], 100.05, places=6)
        self.assertGreater(ledger["account"]["cash"], 750.0)
        self.assertLess(ledger["account"]["cash"], 760.0)
        trade = paper_close(ledger, CONFIG, symbol="BTCUSDT", exit_price=103.0,
                            exit_date=date(2026, 12, 28), exit_reason="target")
        self.assertEqual(trade["outcome"], "win")
        self.assertGreater(trade["pnl"], 0)
        self.assertIn("Post-mortem", trade["post_mortem"])
        s = stats(ledger)
        self.assertEqual((s["closed_trades"], s["win"], s["lose"]), (1, 1, 0))
        self.assertEqual(s["win_ratio_pct"], 100.0)
        self.assertEqual(s["currency"], "USDT")

    def test_lose_close_and_expectancy(self):
        ledger = new_ledger(1000)
        buy(ledger)
        trade = paper_close(ledger, CONFIG, symbol="BTCUSDT", exit_price=98.0,
                            exit_date=date(2026, 12, 28), exit_reason="stop-loss")
        self.assertEqual(trade["outcome"], "lose")
        self.assertLess(trade["pnl"], -5)  # fees mila kar risk se zyada
        s = stats(ledger)
        self.assertEqual(s["win_ratio_pct"], 0.0)
        self.assertLess(s["expectancy_r"], -1.0)
        self.assertIsNotNone(s["expectancy_per_trade"])

    def test_averaging_down_refused(self):
        ledger = new_ledger(1000)
        buy(ledger)
        with self.assertRaises(LedgerError):
            buy(ledger, day=date(2026, 12, 25))

    def test_daily_limit_refused_next_day_allowed(self):
        ledger = new_ledger(1000)
        buy(ledger, symbol="BTCUSDT", day=date(2026, 12, 24))
        with self.assertRaises(LedgerError):
            buy(ledger, symbol="ETHUSDT", day=date(2026, 12, 24))
        # Agla din doosri position jaiz hai (hadd 2 positions).
        pos = buy(ledger, symbol="ETHUSDT", day=date(2026, 12, 25))
        self.assertEqual(pos["symbol"], "ETHUSDT")
        self.assertEqual(len(ledger["positions"]), 2)

    def test_check_exits_stop_target_time(self):
        ledger = new_ledger(1000)
        buy(ledger)
        closed = check_exits(ledger, CONFIG, {"BTCUSDT": 97.0},
                             date(2026, 12, 26))
        self.assertEqual(len(closed), 1)
        self.assertEqual(closed[0]["exit_reason"], "stop-loss")
        self.assertEqual(closed[0]["quoted_exit"], 98.0)
        # Slippage 0.05% ke baad fill stop se thora neechay.
        self.assertAlmostEqual(closed[0]["exit"], 97.951, places=6)

        ledger = new_ledger(1000)
        buy(ledger)
        closed = check_exits(ledger, CONFIG, {"BTCUSDT": 104.0},
                             date(2026, 12, 26))
        self.assertEqual(closed[0]["exit_reason"], "target")

        ledger = new_ledger(1000)
        buy(ledger)  # 2026-12-24
        closed = check_exits(ledger, CONFIG, {"BTCUSDT": 101.0},
                             date(2026, 12, 31))
        self.assertEqual(len(closed), 1)
        self.assertIn("time-stop", closed[0]["exit_reason"])

    def test_check_exits_candle_high_low_stop_first(self):
        # Ek hi daily candle mein stop aur target dono chhue hon to
        # mehfooz andaza: stop pehle gina jata hai.
        ledger = new_ledger(1000)
        buy(ledger)
        candle = Candle(date(2026, 12, 25), "BTCUSDT", 100.0, 104.0, 97.0,
                        101.0, 1000.0)
        closed = check_exits(ledger, CONFIG, {"BTCUSDT": candle},
                             date(2026, 12, 25))
        self.assertEqual(closed[0]["exit_reason"], "stop-loss")

    def test_days_held_calendar_crypto(self):
        # Weekend bhi gina jata hai (24/7 market).
        self.assertEqual(days_held(date(2026, 12, 24), date(2026, 12, 31)), 7)

    def test_atomic_save_and_load(self):
        ledger = new_ledger(1000)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.json"
            save_ledger(path, ledger)
            loaded = load_ledger(path)
            self.assertEqual(loaded["account"]["cash"], 1000)
            self.assertEqual(loaded["account"]["currency"], "USDT")
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])

    def test_stats_empty(self):
        s = stats(new_ledger(1000))
        self.assertEqual(s["closed_trades"], 0)
        self.assertIsNone(s["win_ratio_pct"])
        self.assertIsNone(s["expectancy_per_trade"])


if __name__ == "__main__":
    unittest.main()
