"""DeepSeek plan tests — GHOST-LADDER, partial exit, tiers, universe."""
import copy
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.data import Candle, DataSet, select_universe
from paper_trade_bot.dream import (DreamScore, challenge_stats,
                                   check_challenge_exit, ghost_ladder_signal,
                                   new_challenge, open_challenge_trade,
                                   order_flow_proxy, score_coin,
                                   tier_for_symbol)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))
BASE = datetime(2026, 12, 24, tzinfo=timezone.utc)


def candle(i, open_p, high, low, close, minutes=15, volume=1000.0):
    when = BASE + timedelta(minutes=i * minutes)
    return Candle(day=when.date(), symbol="SOLUSDT", open=open_p,
                  high=high, low=low, close=close, volume=volume,
                  source="test",
                  open_time_ms=int(when.timestamp() * 1000))


def ghost_datasets():
    candles15 = [candle(i, 100.0, 101.0, 99.0, 100.2) for i in range(32)]
    candles15 += [candle(32 + i, 100.0, 100.6, 99.4, 100.2)
                  for i in range(3)]
    # Wick sweep: low range (99) se neechay, body close range ke andar
    candles15.append(candle(35, 100.0, 100.4, 98.5, 100.1))
    ds15 = DataSet(symbol="SOLUSDT", candles=candles15, source="test")
    candles5 = [candle(i, 100.0, 100.4, 99.6, 100.1, minutes=5)
                for i in range(18)]
    # Displacement: mazboot green body
    candles5.append(candle(18, 99.9, 100.7, 99.8, 100.6, minutes=5))
    # Retest: range low 99 ke qareeb, close oopar
    candles5.append(candle(19, 100.05, 100.3, 99.1, 100.1, minutes=5))
    ds5 = DataSet(symbol="SOLUSDT", candles=candles5, source="test")
    return ds15, ds5


def good_score(symbol="SOLUSDT", kind="core", stop=98.0, target=110.0):
    return DreamScore(
        symbol=symbol, kind=kind, tier=tier_for_symbol(symbol, CONFIG),
        price=100.0, regime="ranging", total=85.0,
        layers={"trend": 22, "momentum": 17, "volume": 17,
                "structure": 16, "volatility": 13},
        layer_max={"trend": 25, "momentum": 20, "volume": 20,
                   "structure": 20, "volatility": 15},
        eligible=True, entry=100.0, stop=stop, target=target,
        risk_reward=2.0, profit_cost_multiple=10.0, source="test")


class TestGhostLadder(unittest.TestCase):
    def test_ghost_signal_in_ranging(self):
        ds15, ds5 = ghost_datasets()
        signal = ghost_ladder_signal("SOLUSDT", ds15, ds5, CONFIG,
                                     {"regime": "ranging"})
        self.assertIsNotNone(signal)
        self.assertEqual(signal["strategy"], "ghost_ladder")
        self.assertEqual(signal["range_low"], 99.0)
        self.assertLess(signal["sweep_low"], 99.0)

    def test_ghost_rejected_in_trending(self):
        # No-trade filter: trending regime mein bot bahar
        ds15, ds5 = ghost_datasets()
        for regime in ("trending", "choppy"):
            self.assertIsNone(ghost_ladder_signal(
                "SOLUSDT", ds15, ds5, CONFIG, {"regime": regime}))

    def test_ghost_needs_wick_sweep(self):
        ds15, ds5 = ghost_datasets()
        # Sweep candle body close range se neechay kar do — signal nahi
        ds15.candles[-1] = candle(35, 99.5, 99.8, 98.5, 98.8)
        self.assertIsNone(ghost_ladder_signal(
            "SOLUSDT", ds15, ds5, CONFIG, {"regime": "ranging"}))

    def test_order_flow_proxy_known(self):
        proxy = order_flow_proxy(candle(0, 100.0, 101.0, 98.0, 100.5))
        self.assertAlmostEqual(proxy["body_ratio"], 0.5 / 3.0, places=4)
        self.assertAlmostEqual(proxy["lower_wick_ratio"], 2.0 / 3.0,
                               places=4)
        self.assertAlmostEqual(proxy["upper_wick_ratio"], 0.5 / 3.0,
                               places=4)


class TestPartialExitLadder(unittest.TestCase):
    def setUp(self):
        self.challenge = new_challenge(CONFIG, created="2026-12-24")
        self.now = datetime(2026, 12, 24, 19, 0, tzinfo=PKT)

    def test_partial_ladder_1r_2r_trailing_fees(self):
        config = copy.deepcopy(CONFIG)
        config["dream"]["min_notional_usdt"] = 0.0  # ladder mechanics
        trade = open_challenge_trade(self.challenge, good_score(), config,
                                     now=self.now)
        original_qty = trade["quantity"]
        cash_after_open = self.challenge["account"]["cash"]
        # 1R = entry_fill 100.05 + 2.05 = 102.10
        partial = check_challenge_exit(
            self.challenge, config, price=102.0, high=102.2, low=100.5,
            now=self.now + timedelta(hours=1))
        self.assertTrue(partial["partial"])
        self.assertAlmostEqual(partial["remaining_quantity"],
                               original_qty * 0.5, places=6)
        self.assertGreater(self.challenge["account"]["cash"],
                           cash_after_open)
        self.assertIsNotNone(self.challenge["open_trade"])
        # 2R = 104.15
        partial2 = check_challenge_exit(
            self.challenge, config, price=104.0, high=104.3, low=102.5,
            atr_value=1.0, now=self.now + timedelta(hours=2))
        self.assertTrue(partial2["partial"])
        self.assertAlmostEqual(partial2["remaining_quantity"],
                               original_qty * 0.2, places=6)
        # Baqi 20% trailing stop par band
        closed = check_challenge_exit(
            self.challenge, config, price=104.0, high=105.0, low=103.4,
            atr_value=1.0, now=self.now + timedelta(hours=3))
        self.assertFalse(closed["partial"])
        self.assertEqual(closed["exit_reason"], "trailing-stop")
        self.assertEqual(len(closed["partial_exits"]), 3)
        for record in closed["partial_exits"]:
            self.assertGreater(record["exit_fee"], 0)  # fees har hisay par
        self.assertAlmostEqual(
            closed["pnl"],
            sum(r["pnl"] for r in closed["partial_exits"]), places=6)
        self.assertEqual(closed["outcome"], "win")
        self.assertIsNone(self.challenge["open_trade"])

    def test_partial_ladder_can_be_disabled(self):
        config = copy.deepcopy(CONFIG)
        config["dream"]["partial_exit"]["enabled"] = False
        challenge = new_challenge(config, created="2026-12-24")
        open_challenge_trade(challenge, good_score(target=103.0), config,
                             now=self.now)
        closed = check_challenge_exit(
            challenge, config, price=103.0, high=103.0, low=101.0,
            now=self.now + timedelta(hours=1))
        self.assertFalse(closed["partial"])
        self.assertEqual(len(closed["partial_exits"]), 1)
        self.assertEqual(closed["exit_reason"], "target")

    def test_stop_before_partial_same_candle(self):
        open_challenge_trade(self.challenge, good_score(), CONFIG,
                             now=self.now)
        closed = check_challenge_exit(
            self.challenge, CONFIG, price=100.0, high=102.2, low=97.9,
            now=self.now + timedelta(hours=1))
        self.assertEqual(closed["exit_reason"], "stop-loss")
        self.assertEqual(closed["outcome"], "lose")


class TestTiersUniverseFunding(unittest.TestCase):
    def test_tier_labels(self):
        self.assertEqual(tier_for_symbol("BTCUSDT", CONFIG), "tier1")
        self.assertEqual(tier_for_symbol("LINKUSDT", CONFIG), "tier2")
        self.assertEqual(tier_for_symbol("ARBUSDT", CONFIG), "tier3")
        self.assertEqual(tier_for_symbol("SUIUSDT", CONFIG), "scout")

    def test_tier3_half_size(self):
        challenge = new_challenge(CONFIG, created="2026-12-24")
        trade = open_challenge_trade(
            challenge, good_score("ARBUSDT", kind="scout", stop=99.0),
            CONFIG, now=datetime(2026, 12, 24, 19, 0, tzinfo=PKT))
        self.assertEqual(trade["tier"], "tier3")
        self.assertAlmostEqual(trade["intended_risk"], 0.1)  # 2% ka aadha
        self.assertLess(trade["actual_risk"], trade["intended_risk"])
        self.assertLessEqual(trade["position_value"], 2.5)  # cap ka aadha

    def test_universe_candidates(self):
        tickers = [
            {"symbol": "BTCUSDT", "quoteVolume": "1000000",
             "priceChangePercent": "0.03", "lastPrice": "100"},
            {"symbol": "USDCUSDT", "quoteVolume": "900000",
             "priceChangePercent": "0.0", "lastPrice": "1"},
            {"symbol": "PEPEUSDT", "quoteVolume": "800000",
             "priceChangePercent": "0.10", "lastPrice": "1"},
            {"symbol": "BTCUPUSDT", "quoteVolume": "700000",
             "priceChangePercent": "0.05", "lastPrice": "1"},
            {"symbol": "NEARUSDT", "quoteVolume": "600000",
             "priceChangePercent": "0.04", "lastPrice": "2"},
            {"symbol": "WLDUSDT", "quoteVolume": "500000",
             "priceChangePercent": "0.08", "lastPrice": "2"},
            {"symbol": "ENAUSDT", "quoteVolume": "400000",
             "priceChangePercent": "0.06", "lastPrice": "1"},
            {"symbol": "TAOUSDT", "quoteVolume": "300000",
             "priceChangePercent": "-0.02", "lastPrice": "300"},
        ]
        result = select_universe(tickers, CONFIG)
        symbols = [u["symbol"] for u in result["universe"]]
        self.assertNotIn("USDCUSDT", symbols)   # stablecoin bahar
        self.assertNotIn("PEPEUSDT", symbols)   # blacklist bahar
        self.assertNotIn("BTCUPUSDT", symbols)  # leveraged token bahar
        candidates = [c["symbol"] for c in result["candidates"]]
        self.assertEqual(candidates, ["WLDUSDT", "ENAUSDT", "TAOUSDT"])
        self.assertNotIn("NEARUSDT", candidates)  # pool coin candidate nahi

    def test_high_funding_scout_skipped(self):
        closes = [100.0 + i * 0.4 for i in range(260)]
        candles = [candle(i, closes[i - 1] if i else 99.9,
                          max(closes[i], closes[i - 1] if i else 99.9) + 0.3,
                          min(closes[i], closes[i - 1] if i else 99.9) - 0.3,
                          closes[i], minutes=60, volume=3000.0)
                   for i in range(260)]
        ds = DataSet(symbol="ARBUSDT", candles=candles, source="test")
        macro = {"macro_ok": True, "macro_strong": True}
        score = score_coin("ARBUSDT", "scout", ds, ds, CONFIG, macro, None,
                           funding_rate=0.001)
        self.assertFalse(score.eligible)
        self.assertTrue(any("funding" in r for r in score.reasons))
        self.assertEqual(score.tier, "tier3")
        self.assertIsNotNone(score.indicators["order_flow_body_ratio"])

    def test_challenge_age_and_alive(self):
        challenge = new_challenge(
            CONFIG, created="2026-12-24T18:30:00+05:00")
        stats = challenge_stats(
            challenge, CONFIG,
            now=datetime(2026, 12, 26, 18, 30, tzinfo=PKT))
        self.assertEqual(stats["age_days"], 2.0)
        self.assertTrue(stats["alive"])
        self.assertEqual(stats["alive_status"], "zinda")


if __name__ == "__main__":
    unittest.main()
