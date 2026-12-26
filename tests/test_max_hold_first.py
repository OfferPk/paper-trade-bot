"""Max-hold pehle tests — Chief hukm 2026-12-26 15:37 PKT.

Doosray bot ka sabak: runner max-hold rule tha lekin check aakhir
mein tha, riding branch pehle return kar deta tha, trades 17-20
ghantay phanse. Yahan sabit hai ke hamaray tamam exit raaston par
max-hold unconditional aur horizon-bounded hai: horizon ke baad
ka target jeet nahi, overdue trade horizon par band, data na ho
to data_gap. Sirf farzi paisa, pause barqarar.
"""
import copy
import json
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.data import Candle
from paper_trade_bot.diagnostics import independent_exit_replay
from paper_trade_bot.dream import (
    DreamScore, check_challenge_exit, check_challenge_exit_sequential,
    new_challenge, open_challenge_trade)
from paper_trade_bot.ledger import check_exits, new_ledger, paper_buy
from paper_trade_bot.leverage import check_shadow_exit, new_experiment
from paper_trade_bot.wallet import check_wallet_exit, new_wallet

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))
OPENED = datetime(2026, 12, 26, 0, 0, tzinfo=timezone.utc)
BASE_MS = int(OPENED.timestamp() * 1000)


def candle_at(minutes, open_, high, low, close):
    ms = BASE_MS + minutes * 60_000
    return Candle(day=datetime.fromtimestamp(
        ms / 1000, tz=timezone.utc).date(), symbol="TESTUSDT",
        open=open_, high=high, low=low, close=close, volume=100.0,
        source="test", fetched_at="2026-12-26T00:00:00+00:00",
        open_time_ms=ms, close_time_ms=ms + 59_999)


def lev_trade():
    return {"symbol": "TESTUSDT", "direction": "long", "leverage": 50,
            "entry": 100.0, "stop": 99.5, "target": 101.0,
            "liquidation_price": 98.5, "margin": 1.0, "notional": 50.0,
            "opened_at": OPENED.isoformat(),
            "entry_candle_open_time_ms": BASE_MS, "shadow_only": True}


def good_score():
    return DreamScore(
        symbol="SOLUSDT", kind="core", price=100.0, regime="trending",
        total=85.0,
        layers={"trend": 22, "momentum": 17, "volume": 17,
                "structure": 16, "volatility": 13},
        layer_max={"trend": 25, "momentum": 20, "volume": 20,
                   "structure": 20, "volatility": 15},
        eligible=True, entry=100.0, stop=98.0, target=103.0,
        risk_reward=1.5, profit_cost_multiple=10.0, source="test")


class TestLeverageMaxHold(unittest.TestCase):
    def setUp(self):
        self.exp = new_experiment(CONFIG, created="test")
        self.exp["sleeves"]["50x"]["open_trade"] = lev_trade()
        self.late = OPENED + timedelta(hours=17)

    def test_overdue_profit_closes_at_horizon_not_late_target(self):
        candles = [candle_at(59, 100.3, 100.5, 100.2, 100.4),
                   candle_at(600, 103.0, 105.0, 102.0, 104.0)]
        closed = check_shadow_exit(self.exp, "50x", candles, CONFIG,
                                   now=self.late)
        self.assertEqual(closed["exit_reason"], "time_stop")
        self.assertEqual(closed["exit"], 100.4)
        self.assertEqual(closed["holding_minutes"], 60.0)
        self.assertEqual(closed["outcome"], "win")

    def test_overdue_loss_closes_at_horizon(self):
        candles = [candle_at(59, 99.8, 99.9, 99.6, 99.7),
                   candle_at(600, 103.0, 105.0, 102.0, 104.0)]
        closed = check_shadow_exit(self.exp, "50x", candles, CONFIG,
                                   now=self.late)
        self.assertEqual(closed["exit_reason"], "time_stop")
        self.assertEqual(closed["exit"], 99.7)
        self.assertEqual(closed["outcome"], "lose")

    def test_target_inside_horizon_still_wins(self):
        candles = [candle_at(10, 100.5, 101.2, 100.4, 101.1),
                   candle_at(600, 90.0, 91.0, 89.0, 90.0)]
        closed = check_shadow_exit(self.exp, "50x", candles, CONFIG,
                                   now=self.late)
        self.assertEqual(closed["exit_reason"], "target")
        self.assertEqual(closed["exit"], 101.0)

    def test_stop_inside_horizon_still_wins(self):
        candles = [candle_at(10, 99.8, 99.9, 99.4, 99.6)]
        closed = check_shadow_exit(self.exp, "50x", candles, CONFIG,
                                   now=self.late)
        self.assertEqual(closed["exit_reason"], "stop")

    def test_data_gap_when_no_in_horizon_candle(self):
        candles = [candle_at(600, 103.0, 105.0, 102.0, 104.0)]
        result = check_shadow_exit(self.exp, "50x", candles, CONFIG,
                                   now=self.late)
        self.assertIsNone(result)
        trade = self.exp["sleeves"]["50x"]["open_trade"]
        self.assertIsNotNone(trade)
        self.assertTrue(trade["data_gap"])


class TestWalletMaxHold(unittest.TestCase):
    def test_wallet_late_target_ignored(self):
        wallet = new_wallet(CONFIG, created="test")
        trade = lev_trade()
        trade.update({"margin": 20.0, "notional": 1000.0,
                      "quantity": 10.0})
        wallet["open_trade"] = trade
        candles = [candle_at(59, 100.3, 100.5, 100.2, 100.4),
                   candle_at(600, 103.0, 105.0, 102.0, 104.0)]
        closed = check_wallet_exit(wallet, candles, CONFIG,
                                   now=OPENED + timedelta(hours=20))
        self.assertEqual(closed["exit_reason"], "time_stop")
        self.assertEqual(closed["exit"], 100.4)
        self.assertEqual(closed["holding_minutes"], 60.0)


class TestDreamMaxHold(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 26, 0, 0, tzinfo=PKT)
        self.challenge = new_challenge(CONFIG, created="test")

    def test_overdue_profit_riding_branch_cannot_block(self):
        open_challenge_trade(self.challenge, good_score(), CONFIG,
                             now=self.now)
        closed = check_challenge_exit(
            self.challenge, CONFIG, price=110.0, high=112.0, low=109.0,
            now=self.now + timedelta(hours=17))
        self.assertIn("time-stop max-hold", closed["exit_reason"])
        self.assertEqual(
            datetime.fromisoformat(closed["exit_at"]),
            self.now + timedelta(hours=4))

    def test_partial_ladder_then_overdue_closes_remaining(self):
        config = copy.deepcopy(CONFIG)
        config["dream"]["min_notional_usdt"] = 0.0
        open_challenge_trade(self.challenge, good_score(), config,
                             now=self.now)
        partial = check_challenge_exit(
            self.challenge, config, price=102.0, high=102.2, low=100.5,
            now=self.now + timedelta(hours=1))
        self.assertTrue(partial["partial"])
        closed = check_challenge_exit(
            self.challenge, config, price=104.0, high=105.0, low=103.5,
            now=self.now + timedelta(hours=20))
        self.assertFalse(closed["partial"])
        self.assertIn("time-stop max-hold", closed["exit_reason"])
        self.assertIsNone(self.challenge["open_trade"])
        self.assertAlmostEqual(
            closed["pnl"],
            sum(r["pnl"] for r in closed["partial_exits"]), places=6)

    def test_sequential_late_target_ignored(self):
        open_challenge_trade(self.challenge, good_score(), CONFIG,
                             now=self.now)
        candles = []
        for minutes, close in ((235, 100.5), (600, 110.0)):
            ms = int((self.now + timedelta(minutes=minutes))
                     .timestamp() * 1000)
            candles.append(Candle(
                day=self.now.date(), symbol="SOLUSDT", open=close,
                high=close + 2.0, low=close - 0.4, close=close,
                volume=100.0, source="test",
                open_time_ms=ms - 5 * 60_000, close_time_ms=ms))
        closed = check_challenge_exit_sequential(
            self.challenge, CONFIG, candles,
            now=self.now + timedelta(hours=17))
        self.assertIn("time-stop", closed["exit_reason"])
        self.assertEqual(closed["exit"], 100.5)

    def test_sequential_data_gap(self):
        open_challenge_trade(self.challenge, good_score(), CONFIG,
                             now=self.now)
        result = check_challenge_exit_sequential(
            self.challenge, CONFIG, [],
            now=self.now + timedelta(hours=17))
        self.assertIsNone(result)
        self.assertTrue(self.challenge["open_trade"]["data_gap"])


class TestLiveAndDiagnosticsMaxHold(unittest.TestCase):
    def test_live_time_stop_before_late_target(self):
        ledger = new_ledger(1000.0, created="test")
        paper_buy(ledger, CONFIG, symbol="BTCUSDT", entry=100.0,
                  stop=95.0, target=110.0, risk_amount=5.0,
                  reason="test", checklist_summary="test",
                  source="test", entry_date=date(2026, 12, 1))
        candle = Candle(day=date(2026, 12, 20), symbol="BTCUSDT",
                        open=108.0, high=115.0, low=107.0, close=108.0,
                        volume=1.0, source="test")
        closed = check_exits(ledger, CONFIG, {"BTCUSDT": candle},
                             date(2026, 12, 20), source="test")
        self.assertEqual(len(closed), 1)
        self.assertIn("time-stop max-hold", closed[0]["exit_reason"])
        self.assertEqual(closed[0]["quoted_exit"], 108.0)

    def test_live_data_gap_flag(self):
        ledger = new_ledger(1000.0, created="test")
        paper_buy(ledger, CONFIG, symbol="BTCUSDT", entry=100.0,
                  stop=95.0, target=110.0, risk_amount=5.0,
                  reason="test", checklist_summary="test",
                  source="test", entry_date=date(2026, 12, 1))
        closed = check_exits(ledger, CONFIG, {}, date(2026, 12, 20))
        self.assertEqual(closed, [])
        self.assertTrue(ledger["positions"][0]["data_gap"])

    def test_replay_late_target_ignored(self):
        entry_at = datetime(2026, 12, 26, tzinfo=timezone.utc)
        candles = [
            {"open": 100.0, "high": 100.5, "low": 99.8, "close": 100.4,
             "close_time": entry_at + timedelta(hours=3)},
            {"open": 104.0, "high": 106.0, "low": 103.0, "close": 105.0,
             "open_time": entry_at + timedelta(hours=16, minutes=55),
             "close_time": entry_at + timedelta(hours=17)},
        ]
        out = independent_exit_replay(
            candles, entry=100.0, stop=98.0, target=103.0,
            quantity=1.0, actual_risk=2.0, entry_at=entry_at,
            time_stop_hours=4.0)
        self.assertIn("time-stop max-hold", out["exit_reason"])
        self.assertEqual(out["exit"], 100.4)


if __name__ == "__main__":
    unittest.main()
