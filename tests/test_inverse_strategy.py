"""Short/long refine + ulta post-mortem + 20$ wallet tests.

Chief hukm 2026-12-26 02:35-02:36 PKT. Sirf farzi paisa.
"""
import copy
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.data import Candle, DataSet
from paper_trade_bot.inverse import inverse_outcome
from paper_trade_bot.leverage import (
    check_shadow_exit, leverage_plan, liquidation_price,
    new_experiment, open_shadow_trade, scalp_signal)
from paper_trade_bot.wallet import (
    check_wallet_exit, new_wallet, open_wallet_trade, wallet_hourly_line,
    wallet_stats)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))
BASE_MS = int(datetime(2026, 12, 26, 0, 0, tzinfo=timezone.utc)
              .timestamp() * 1000)


def make_ds(n=300, start=100.0, step=0.02, volume=100.0, last_volume=None):
    candles, price = [], start
    for i in range(n):
        close = price + step
        vol = last_volume if (last_volume and i >= n - 5) else volume
        candles.append(Candle(
            day=datetime.fromtimestamp(
                (BASE_MS + i * 60_000) / 1000, tz=timezone.utc).date(),
            symbol="TESTUSDT", open=price,
            high=max(price, close) + 0.01, low=min(price, close) - 0.01,
            close=close, volume=vol, source="test",
            fetched_at="2026-12-26T00:00:00+00:00",
            open_time_ms=BASE_MS + i * 60_000,
            close_time_ms=BASE_MS + (i + 1) * 60_000 - 1))
        price = close
    return DataSet(symbol="TESTUSDT", candles=candles, source="test",
                   fetched_at="2026-12-26T00:00:00+00:00", interval="1m")


def candle_at(minutes, open_, high, low, close):
    ms = BASE_MS + minutes * 60_000
    return Candle(day=datetime.fromtimestamp(
        ms / 1000, tz=timezone.utc).date(), symbol="TESTUSDT",
        open=open_, high=high, low=low, close=close, volume=100.0,
        source="test", fetched_at="2026-12-26T00:00:00+00:00",
        open_time_ms=ms, close_time_ms=ms + 59_999)


def short_signal(price=100.0, stop=100.3, target=99.55):
    return {"symbol": "TESTUSDT", "passed": True, "direction": "short",
            "price": price, "stop": stop, "target": target, "checks": {},
            "momentum_5m_pct": -0.3, "volume_ratio_5m": 2.0,
            "stop_distance_pct": 0.3, "candle_open_time_ms": BASE_MS,
            "source": "test"}


class TestShortSignal(unittest.TestCase):
    def test_downtrend_gives_short_signal(self):
        ds = make_ds(step=-0.02, last_volume=300.0)
        sig = scalp_signal("TESTUSDT", ds, CONFIG)
        self.assertEqual(sig["direction"], "short")
        self.assertTrue(sig["passed"], sig["reasons"])
        self.assertGreater(sig["stop"], sig["price"])
        self.assertLess(sig["target"], sig["price"])

    def test_uptrend_still_long(self):
        ds = make_ds(step=0.02, last_volume=300.0)
        sig = scalp_signal("TESTUSDT", ds, CONFIG)
        self.assertEqual(sig["direction"], "long")
        self.assertTrue(sig["passed"], sig["reasons"])

    def test_anti_chase_gate_blocks_late_entry(self):
        ds = make_ds(step=0.30, last_volume=300.0)
        sig = scalp_signal("TESTUSDT", ds, CONFIG)
        self.assertFalse(sig["checks"]["momentum_not_chasing"])
        self.assertFalse(sig["passed"])

    def test_short_liquidation_above_entry(self):
        self.assertAlmostEqual(
            liquidation_price(100.0, 50, 0.5, "short"), 101.5)
        self.assertAlmostEqual(
            liquidation_price(100.0, 100, 0.5, "short"), 100.5)
        plan = leverage_plan(short_signal(), 10.0, 50, CONFIG)
        self.assertTrue(plan["eligible"], plan["reasons"])
        self.assertGreater(plan["liquidation_price"], 100.0)
        self.assertGreater(plan["net_if_target"], 0)
        self.assertLess(plan["net_if_stop"], 0)

    def test_short_exit_target_and_stop(self):
        exp = new_experiment(CONFIG)
        now = datetime.fromtimestamp(BASE_MS / 1000, tz=PKT)
        opened = open_shadow_trade(exp, short_signal(), CONFIG, now=now)
        self.assertTrue(opened)
        self.assertEqual(exp["sleeves"]["50x"]["open_trade"]["direction"],
                         "short")
        # Qeemat neechay target tak: short jeet
        candles = [candle_at(1, 99.9, 100.0, 99.5, 99.6)]
        closed = check_shadow_exit(exp, "50x", candles, CONFIG,
                                   now=now + timedelta(minutes=2))
        self.assertEqual(closed["exit_reason"], "target")
        self.assertEqual(closed["outcome"], "win")
        # Stop oopar: short haar, fees samet
        exp2 = new_experiment(CONFIG)
        open_shadow_trade(exp2, short_signal(), CONFIG, now=now)
        closed2 = check_shadow_exit(
            exp2, "50x", [candle_at(1, 100.1, 100.4, 100.0, 100.2)],
            CONFIG, now=now + timedelta(minutes=2))
        self.assertEqual(closed2["exit_reason"], "stop")
        self.assertEqual(closed2["outcome"], "lose")


class TestInverseOutcome(unittest.TestCase):
    def _trade(self):
        opened = datetime.fromtimestamp(BASE_MS / 1000, tz=PKT)
        return {"symbol": "TESTUSDT", "leverage": 50, "entry": 100.0,
                "stop": 99.7, "target": 100.45, "margin": 1.0,
                "notional": 50.0, "opened_at": opened.isoformat(),
                "exit_reason": "stop", "pnl": -0.22}

    def test_inverse_short_wins_when_price_falls(self):
        # Asal long stop par haara; ulta short target 99.55 par jeeta
        candles = [candle_at(1, 99.9, 100.05, 99.5, 99.6)]
        row = inverse_outcome(self._trade(), candles, CONFIG,
                              "leverage", "test")
        self.assertEqual(row["outcome"], "win")
        self.assertEqual(row["exit_reason"], "target")
        self.assertGreater(row["inverse_pnl"], 0)
        self.assertGreater(row["inverse_costs"], 0)

    def test_inverse_stop_first_when_both_touched(self):
        candles = [candle_at(1, 100.0, 100.4, 99.5, 100.0)]
        row = inverse_outcome(self._trade(), candles, CONFIG,
                              "leverage", "test")
        self.assertEqual(row["exit_reason"], "stop")
        self.assertEqual(row["outcome"], "lose")

    def test_inverse_data_gap_no_guess(self):
        row = inverse_outcome(self._trade(), [], CONFIG,
                              "leverage", "test")
        self.assertEqual(row["outcome"], "data_gap")
        # Horizon adhoora aur exit nahi: bhi data_gap
        candles = [candle_at(1, 100.0, 100.1, 99.9, 100.0)]
        row2 = inverse_outcome(self._trade(), candles, CONFIG,
                               "leverage", "test")
        self.assertEqual(row2["outcome"], "data_gap")


class TestWallet20(unittest.TestCase):
    def test_wallet_fixed_ticket_and_hourly_line(self):
        wallet = new_wallet(CONFIG)
        self.assertEqual(wallet["balance"], 200.0)
        now = datetime.fromtimestamp(BASE_MS / 1000, tz=PKT)
        opened = open_wallet_trade(wallet, short_signal(), CONFIG, now=now)
        self.assertIsNotNone(opened)
        self.assertEqual(opened["margin"], 20.0)
        self.assertEqual(opened["notional"], 1000.0)  # 20 x 50x
        closed = check_wallet_exit(
            wallet, [candle_at(1, 99.9, 100.0, 99.5, 99.6)], CONFIG,
            now=now + timedelta(minutes=2))
        self.assertEqual(closed["outcome"], "win")
        stats = wallet_stats(wallet)
        self.assertEqual(stats["closed_trades"], 1)
        self.assertEqual(stats["win"], 1)
        self.assertEqual(stats["by_direction"]["short"]["closed"], 1)
        self.assertAlmostEqual(stats["profit"], closed["pnl"], places=6)
        line = wallet_hourly_line(wallet)
        self.assertIn("20$ wallet: shuru 200.00", line)
        self.assertIn("total try 1 band 1 win 1 lose 0", line)

    def test_wallet_halt_below_ticket_no_half_ticket(self):
        wallet = new_wallet(CONFIG)
        wallet["balance"] = 15.0
        now = datetime.fromtimestamp(BASE_MS / 1000, tz=PKT)
        opened = open_wallet_trade(wallet, short_signal(), CONFIG, now=now)
        self.assertIsNone(opened)
        self.assertIsNone(wallet["open_trade"])

    def test_wallet_daily_loss_limit(self):
        wallet = new_wallet(CONFIG)
        now = datetime.fromtimestamp(BASE_MS / 1000, tz=PKT)
        wallet["closed_trades"] = [{
            "symbol": "XUSDT", "direction": "long", "outcome": "lose",
            "pnl": -40.0, "costs": {"total_cost": 1.0},
            "exit_at": now.isoformat()}]
        opened = open_wallet_trade(wallet, short_signal(), CONFIG, now=now)
        self.assertIsNone(opened)


if __name__ == "__main__":
    unittest.main()
