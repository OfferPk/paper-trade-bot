"""Leverage shadow experiment tests (Chief hukm 2026-12-24 22:53 PKT).

Sirf farzi paisa: liquidation/fees hisaab, stop gate, scalp signal,
ledger aur liquidation haar ginti parkhi jati hai.
"""
import copy
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.data import Candle, DataSet
from paper_trade_bot.leverage import (
    aggregate_candles, check_shadow_exit, leverage_plan,
    liquidation_distance_pct, liquidation_price, new_experiment,
    open_shadow_trade, scalp_signal, sleeve_stats, trade_costs)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))
BASE_MS = int(datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
              .timestamp() * 1000)


def make_1m_dataset(n=300, start=100.0, step=0.02, volume=100.0,
                    last_volume=None):
    candles = []
    price = start
    for i in range(n):
        open_ = price
        close = price + step
        vol = last_volume if (last_volume and i >= n - 5) else volume
        candles.append(Candle(
            day=datetime.fromtimestamp(
                (BASE_MS + i * 60_000) / 1000, tz=timezone.utc).date(),
            symbol="TESTUSDT", open=open_, high=close + 0.01,
            low=open_ - 0.01, close=close, volume=vol,
            source="test", fetched_at="2026-12-24T12:00:00+00:00",
            open_time_ms=BASE_MS + i * 60_000,
            close_time_ms=BASE_MS + (i + 1) * 60_000 - 1))
        price = close
    return DataSet(symbol="TESTUSDT", candles=candles, source="test",
                   fetched_at="2026-12-24T12:00:00+00:00", interval="1m")


def make_signal(price=100.0, stop=99.7, target=100.45):
    return {"symbol": "TESTUSDT", "passed": True, "price": price,
            "stop": stop, "target": target, "checks": {},
            "momentum_5m_pct": 0.3, "volume_ratio_5m": 2.0,
            "stop_distance_pct": (price - stop) / price * 100,
            "candle_open_time_ms": BASE_MS, "source": "test"}


class TestLiquidationMath(unittest.TestCase):
    def test_liquidation_distance_50x_100x(self):
        # Maintenance 0.5% assumption: 50x par 1.5%, 100x par 0.5%
        self.assertAlmostEqual(liquidation_distance_pct(50, 0.5), 1.5)
        self.assertAlmostEqual(liquidation_distance_pct(100, 0.5), 0.5)
        self.assertAlmostEqual(liquidation_price(100.0, 50, 0.5), 98.5)
        self.assertAlmostEqual(liquidation_price(100.0, 100, 0.5), 99.5)

    def test_fees_on_notional_eat_margin(self):
        # 100x: margin 1, notional 100; fees+slippage round trip
        # (0.05+0.02)*2 = 0.14% notional = 0.14 USDT = margin ka 14%
        costs = trade_costs(notional=100.0, margin=1.0, config=CONFIG)
        self.assertAlmostEqual(costs["total_cost"], 0.14, places=6)
        self.assertAlmostEqual(costs["total_cost_margin_pct"], 14.0)
        # 50x: margin 1, notional 50, wohi fees margin ka 7%
        costs50 = trade_costs(notional=50.0, margin=1.0, config=CONFIG)
        self.assertAlmostEqual(costs50["total_cost_margin_pct"], 7.0)

    def test_funding_prorated(self):
        costs = trade_costs(notional=100.0, margin=1.0, config=CONFIG,
                            holding_minutes=480)
        self.assertAlmostEqual(costs["funding_cost"], 0.01, places=6)


class TestLeverageGates(unittest.TestCase):
    def test_stop_beyond_liquidation_rejected(self):
        # Stop 1% neechay: 100x liquidation 0.5% par hai, reject.
        signal = make_signal(stop=99.0, target=101.5)
        plan100 = leverage_plan(signal, 10.0, 100, CONFIG)
        self.assertFalse(plan100["eligible"])
        self.assertTrue(any("liquidation" in r for r in plan100["reasons"]))

    def test_tight_stop_passes_50x_but_maybe_not_100x(self):
        # Stop 0.3%: 50x hadd 1.5*0.7=1.05 pass, 100x hadd 0.35 pass
        signal = make_signal(stop=99.7, target=100.45)
        self.assertTrue(leverage_plan(signal, 10.0, 50, CONFIG)["eligible"])
        self.assertTrue(leverage_plan(signal, 10.0, 100, CONFIG)["eligible"])
        # Stop 0.4%: 100x safety hadd 0.35 se zyada, reject; 50x pass
        signal2 = make_signal(stop=99.6, target=100.6)
        self.assertTrue(leverage_plan(signal2, 10.0, 50, CONFIG)["eligible"])
        self.assertFalse(leverage_plan(signal2, 10.0, 100, CONFIG)["eligible"])

    def test_target_must_cover_costs(self):
        # Target 0.2% round-trip cost 0.14% ke 3 guna se kam, reject
        signal = make_signal(stop=99.85, target=100.2)
        plan = leverage_plan(signal, 10.0, 50, CONFIG)
        self.assertFalse(plan["eligible"])


class TestScalpSignal(unittest.TestCase):
    def test_aggregate_only_complete_buckets(self):
        ds = make_1m_dataset(n=302)
        agg3 = aggregate_candles(ds.candles, 3)
        agg5 = aggregate_candles(ds.candles, 5)
        self.assertEqual(len(agg3), 100)  # 302 mein 100 mukammal 3m
        self.assertEqual(len(agg5), 60)

    def test_uptrend_volume_spike_signal(self):
        ds = make_1m_dataset(n=300, step=0.03, last_volume=400.0)
        signal = scalp_signal("TESTUSDT", ds, CONFIG)
        self.assertTrue(signal["passed"], signal["reasons"])
        self.assertLess(signal["stop"], signal["price"])
        self.assertGreater(signal["target"], signal["price"])

    def test_flat_market_no_signal(self):
        ds = make_1m_dataset(n=300, step=0.0)
        signal = scalp_signal("TESTUSDT", ds, CONFIG)
        self.assertFalse(signal["passed"])


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.config = copy.deepcopy(CONFIG)
        self.now = datetime(2026, 12, 24, 22, 53, tzinfo=PKT)

    def test_open_both_sleeves_and_target_exit(self):
        exp = new_experiment(self.config)
        opened = open_shadow_trade(exp, make_signal(), self.config,
                                   now=self.now)
        self.assertEqual({o["sleeve"] for o in opened}, {"50x", "100x"})
        # Agli 1m candle target chhuay
        candle = Candle(
            day=self.now.date(), symbol="TESTUSDT", open=100.1,
            high=100.5, low=100.0, close=100.45, volume=100,
            # Claude 2026-12-25: exit candle entry ke baad khuli ho
            open_time_ms=int((self.now + timedelta(minutes=1))
                             .timestamp() * 1000),
            close_time_ms=int((self.now + timedelta(minutes=2))
                              .timestamp() * 1000) - 1)
        closed = check_shadow_exit(exp, "50x", [candle], self.config,
                                   now=self.now + timedelta(minutes=2))
        self.assertEqual(closed["outcome"], "win")
        # Notional 50 (margin 1 x 50), gross 0.45% = 0.225, costs ~0.07
        self.assertGreater(closed["pnl"], 0)
        self.assertLess(closed["pnl"], 0.225)
        stats = sleeve_stats(exp["sleeves"]["50x"], day="2026-12-24")
        self.assertEqual(stats["win"], 1)
        self.assertGreater(stats["total_costs"], 0)

    def test_liquidation_counts_as_loss_full_margin(self):
        exp = new_experiment(self.config)
        open_shadow_trade(exp, make_signal(), self.config, now=self.now)
        # Gap down: candle liquidation (99.5 for 100x) se neechay khuli
        candle = Candle(
            day=self.now.date(), symbol="TESTUSDT", open=99.4,
            high=99.45, low=99.3, close=99.35, volume=100,
            # Claude 2026-12-25: exit candle entry ke baad khuli ho
            open_time_ms=int((self.now + timedelta(minutes=1))
                             .timestamp() * 1000),
            close_time_ms=int((self.now + timedelta(minutes=2))
                              .timestamp() * 1000) - 1)
        closed = check_shadow_exit(exp, "100x", [candle], self.config,
                                   now=self.now + timedelta(minutes=2))
        self.assertEqual(closed["outcome"], "liquidation")
        self.assertAlmostEqual(closed["pnl"], -1.0)  # poora margin
        stats = sleeve_stats(exp["sleeves"]["100x"], day="2026-12-24")
        self.assertEqual(stats["liquidation"], 1)
        self.assertAlmostEqual(stats["balance"], 9.0)

    def test_entry_candle_not_used_for_exit(self):
        exp = new_experiment(self.config)
        open_shadow_trade(exp, make_signal(), self.config, now=self.now)
        # Wohi entry candle (open_time = BASE_MS) target chhuay to bhi
        # exit nahi — lookahead mana hai
        candle = Candle(
            day=self.now.date(), symbol="TESTUSDT", open=100.0,
            high=101.0, low=99.0, close=100.5, volume=100,
            open_time_ms=BASE_MS, close_time_ms=BASE_MS + 60_000 - 1)
        closed = check_shadow_exit(exp, "50x", [candle], self.config,
                                   now=self.now + timedelta(minutes=2))
        self.assertIsNone(closed)

    def test_daily_loss_limit_blocks_new_trade(self):
        exp = new_experiment(self.config)
        sleeve = exp["sleeves"]["50x"]
        sleeve["closed_trades"].append({
            "symbol": "TESTUSDT", "outcome": "lose", "pnl": -2.5,
            "exit_at": "2026-12-24T10:00:00+05:00",
            "costs": {"total_cost": 0.07}})
        sleeve["balance"] = 7.5
        opened = open_shadow_trade(exp, make_signal(), self.config,
                                   now=self.now)
        self.assertNotIn("50x", {o["sleeve"] for o in opened})


if __name__ == "__main__":
    unittest.main()
