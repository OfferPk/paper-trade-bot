import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from paper_trade_bot.ledger import (LedgerError, check_exits, load_ledger,
                                    new_ledger, paper_buy, paper_close,
                                    save_ledger, stats, trading_days_held)
from paper_trade_bot.risk import (check_limits, position_size, risk_amount_pkr,
                                  risk_pct_for, risk_reward)

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config.json")
                    .read_text(encoding="utf-8"))


def buy(ledger, symbol="OGDC", entry=100.0, stop=98.0, target=103.0,
        day=date(2026, 12, 28)):
    return paper_buy(ledger, CONFIG, symbol=symbol, entry=entry, stop=stop,
                     target=target, risk_pkr=500.0, reason="test",
                     checklist_summary="pass", source="test", entry_date=day)


class TestRisk(unittest.TestCase):
    def test_risk_pct_first_30_is_half_percent(self):
        self.assertEqual(risk_pct_for(0, CONFIG), 0.5)
        self.assertEqual(risk_pct_for(29, CONFIG), 0.5)
        self.assertEqual(risk_pct_for(30, CONFIG), 1.0)
        self.assertEqual(risk_pct_for(0, CONFIG, before_holiday=True), 0.25)

    def test_risk_amount(self):
        self.assertEqual(risk_amount_pkr(100000, 0, CONFIG), 500.0)

    def test_position_size_by_stop_distance(self):
        # risk 500, stop faasla 2 => 250 shares, lekin value hadd 25,000
        # entry 100 par 250 shares = 25,000, bilkul hadd par.
        self.assertEqual(position_size(100.0, 98.0, 500.0, CONFIG), 249)  # fees mila kar hadd ke andar

    def test_position_size_value_cap(self):
        self.assertEqual(position_size(500.0, 499.0, 500.0, CONFIG), 49)

    def test_position_size_bad_stop(self):
        with self.assertRaises(ValueError):
            position_size(100.0, 100.0, 500.0, CONFIG)

    def test_risk_reward(self):
        self.assertAlmostEqual(risk_reward(100.0, 98.0, 103.0), 1.5)

    def test_check_limits_cash_reserve(self):
        problems = check_limits(cash_pkr=60000, capital_pkr=100000,
                                open_positions=0, position_value_pkr=20000,
                                new_trades_this_week=0, weekly_loss_pkr=0,
                                config=CONFIG)
        self.assertTrue(any("cash" in p for p in problems))

    def test_check_limits_weekly_trade(self):
        problems = check_limits(cash_pkr=100000, capital_pkr=100000,
                                open_positions=0, position_value_pkr=10000,
                                new_trades_this_week=1, weekly_loss_pkr=0,
                                config=CONFIG)
        self.assertTrue(problems)


class TestLedger(unittest.TestCase):
    def test_buy_and_win_close_with_fees(self):
        ledger = new_ledger(100000)
        pos = buy(ledger)
        self.assertEqual(pos["shares"], 249)
        # cash: 100000 - 24900 - 62.25 fee
        self.assertEqual(ledger["account"]["cash_pkr"], 75037.75)
        trade = paper_close(ledger, CONFIG, symbol="OGDC", exit_price=103.0,
                            exit_date=date(2027, 1, 4), exit_reason="target")
        # proceeds 25647 - 64.12 fee; cost 24962.25; pnl takreeban 620.63
        self.assertEqual(trade["outcome"], "win")
        self.assertAlmostEqual(trade["pnl_pkr"], 620.63, places=1)
        self.assertIn("Post-mortem", trade["post_mortem"])
        s = stats(ledger)
        self.assertEqual((s["closed_trades"], s["win"], s["lose"]), (1, 1, 0))
        self.assertEqual(s["win_ratio_pct"], 100.0)

    def test_lose_close_and_expectancy(self):
        ledger = new_ledger(100000)
        buy(ledger)
        trade = paper_close(ledger, CONFIG, symbol="OGDC", exit_price=98.0,
                            exit_date=date(2027, 1, 4), exit_reason="stop-loss")
        self.assertEqual(trade["outcome"], "lose")
        self.assertLess(trade["pnl_pkr"], -500)  # fees mila kar risk se zyada
        s = stats(ledger)
        self.assertEqual(s["win_ratio_pct"], 0.0)
        self.assertLess(s["expectancy_r"], -1.0)

    def test_averaging_down_refused(self):
        ledger = new_ledger(100000)
        buy(ledger)
        with self.assertRaises(LedgerError):
            buy(ledger, day=date(2027, 1, 4))

    def test_weekly_limit_refused(self):
        ledger = new_ledger(100000)
        buy(ledger, symbol="OGDC")
        with self.assertRaises(LedgerError):
            buy(ledger, symbol="PPL", day=date(2026, 12, 29))

    def test_check_exits_stop_target_time(self):
        ledger = new_ledger(100000)
        buy(ledger)
        closed = check_exits(ledger, CONFIG, {"OGDC": 97.0}, date(2026, 12, 30))
        self.assertEqual(len(closed), 1)
        self.assertEqual(closed[0]["exit_reason"], "stop-loss")
        self.assertEqual(closed[0]["exit"], 98.0)

        ledger = new_ledger(100000)
        buy(ledger)
        closed = check_exits(ledger, CONFIG, {"OGDC": 104.0}, date(2026, 12, 30))
        self.assertEqual(closed[0]["exit_reason"], "target")

        ledger = new_ledger(100000)
        buy(ledger)  # 2026-12-28 Monday
        closed = check_exits(ledger, CONFIG, {"OGDC": 101.0}, date(2027, 1, 11))
        self.assertEqual(len(closed), 1)
        self.assertIn("time-stop", closed[0]["exit_reason"])

    def test_trading_days_held(self):
        self.assertEqual(trading_days_held(date(2026, 12, 28),
                                           date(2027, 1, 11)), 10)

    def test_atomic_save_and_load(self):
        ledger = new_ledger(100000)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.json"
            save_ledger(path, ledger)
            loaded = load_ledger(path)
            self.assertEqual(loaded["account"]["cash_pkr"], 100000)
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])

    def test_stats_empty(self):
        s = stats(new_ledger(100000))
        self.assertEqual(s["closed_trades"], 0)
        self.assertIsNone(s["win_ratio_pct"])
        self.assertIsNone(s["expectancy_pkr_per_trade"])


if __name__ == "__main__":
    unittest.main()
