"""ChatGPT Blueprint V1.0 tests — Market Agreement Score waghera."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.data import Candle, DataSet
from paper_trade_bot.dream import (DreamError, DreamScore, load_weights,
                                   new_challenge, open_challenge_trade,
                                   rank_relative_strength, score_coin)
from paper_trade_bot.indicators import macd, obv, obv_series, volume_profile

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))


def make_dataset(symbol="SOLUSDT", closes=None, volumes=None,
                 start=100.0, step=0.4, bars=260):
    closes = closes or [start + i * step for i in range(bars)]
    volumes = volumes or [1000.0] * len(closes)
    candles = []
    base = datetime(2026, 12, 20, tzinfo=timezone.utc)
    for i, close in enumerate(closes):
        open_price = closes[i - 1] if i else close - step
        candles.append(Candle(
            day=(base + timedelta(hours=i)).date(), symbol=symbol,
            open=open_price, high=max(open_price, close) + 0.3,
            low=min(open_price, close) - 0.3, close=close,
            volume=volumes[i], source="test",
            open_time_ms=int((base + timedelta(hours=i)).timestamp() * 1000)))
    return DataSet(symbol=symbol, candles=candles, source="test",
                   fetched_at="2026-12-24T18:40:00+05:00")


def macro_ok():
    return {"detail": {}, "bullish_count": 2, "total": 2,
            "macro_ok": True, "macro_strong": True}


def good_score(total=85.0):
    return DreamScore(
        symbol="SOLUSDT", kind="core", price=100.0, regime="trending",
        total=total,
        layers={"trend": 22, "momentum": 17, "volume": 17,
                "structure": 16, "volatility": 13},
        layer_max={"trend": 25, "momentum": 20, "volume": 20,
                   "structure": 20, "volatility": 15},
        eligible=True, entry=100.0, stop=98.0, target=103.0,
        risk_reward=1.5, profit_cost_multiple=10.0, source="test")


class TestBlueprintIndicators(unittest.TestCase):
    def test_obv_known_values(self):
        # up +10, down -5, flat 0, up +7  => 0,10,5,5,12
        self.assertEqual(
            obv_series([10, 11, 10, 10, 12], [100, 10, 5, 99, 7]),
            [0.0, 10.0, 5.0, 5.0, 12.0])
        self.assertEqual(obv([10, 11, 10], [100, 10, 5]), 5.0)
        self.assertIsNone(obv([], []))

    def test_macd_uptrend_positive(self):
        info = macd([100.0 + i * 0.5 for i in range(80)], 12, 26, 9)
        self.assertIsNotNone(info)
        self.assertGreater(info["macd"], 0)

    def test_volume_profile_poc_estimate(self):
        # Zyada volume 100 ke aas paas, kam volume 120 par
        closes = [100.0] * 60 + [120.0] * 12
        highs = [c + 0.5 for c in closes]
        lows = [c - 0.5 for c in closes]
        volumes = [1000.0] * 60 + [10.0] * 12
        profile = volume_profile(highs, lows, closes, volumes,
                                 period=72, bins=12)
        self.assertIsNotNone(profile)
        self.assertTrue(profile["estimate"])
        self.assertLess(abs(profile["poc"] - 100.0), 3.0)
        self.assertGreaterEqual(profile["value_area_volume_pct"], 70.0)
        self.assertLessEqual(profile["value_area_low"], profile["poc"])
        self.assertGreaterEqual(profile["value_area_high"], profile["poc"])


class TestBlueprintScore(unittest.TestCase):
    def test_weights_sum_100_blueprint(self):
        weights = CONFIG["dream"]["weights"]
        self.assertEqual(weights, {"trend": 25, "momentum": 20,
                                   "volume": 20, "structure": 20,
                                   "volatility": 15})
        self.assertEqual(sum(weights.values()), 100)

    def test_score_components_and_indicators(self):
        volumes = [1000.0] * 259 + [2500.0]
        ds = make_dataset(volumes=volumes)
        btc = make_dataset("BTCUSDT", start=50000.0, step=20.0)
        score = score_coin("SOLUSDT", "core", ds, ds, CONFIG,
                           macro_ok(), btc)
        self.assertEqual(set(score.layers),
                         {"trend", "momentum", "volume", "structure",
                          "volatility"})
        for name, value in score.layers.items():
            self.assertLessEqual(value, score.layer_max[name])
        self.assertAlmostEqual(sum(score.layers.values()), score.total,
                               places=1)
        self.assertIn("obv", score.indicators)
        self.assertIn("macd_histogram", score.indicators)
        self.assertIn("poc_estimate", score.indicators)

    def test_rs_rotation_ranking(self):
        def fake(symbol, kind, rs, total):
            s = good_score(total)
            s.symbol, s.kind, s.relative_strength = symbol, kind, rs
            return s
        scores = [fake("BTCUSDT", "macro", 5.0, 70),
                  fake("SOLUSDT", "core", 3.0, 85),
                  fake("BNBUSDT", "core", -1.0, 60),
                  fake("XRPUSDT", "core", None, 90)]
        ranking = rank_relative_strength(scores)
        self.assertEqual([r["symbol"] for r in ranking],
                         ["BTCUSDT", "SOLUSDT", "BNBUSDT"])
        candidate = next(r for r in ranking if r["rotation_candidate"])
        self.assertEqual(candidate["symbol"], "SOLUSDT")
        self.assertEqual(scores[1].rs_rank, 2)

    def test_weights_migration_from_old_khaaka(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "w.json"
            path.write_text(json.dumps({
                "weights": {"trend": 30, "momentum": 25,
                            "volume": 25, "volatility": 20},
                "log": []}), encoding="utf-8")
            data = load_weights(path, CONFIG)
            self.assertEqual(set(data["weights"]),
                             set(CONFIG["dream"]["weights"]))
            self.assertEqual(sum(data["weights"].values()), 100)
            self.assertTrue(any("migrate" in str(e)
                                for e in data["log"]))


class TestBlueprintRisk(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 24, 19, 0, tzinfo=PKT)

    def test_daily_loss_limit_1_5_pct_blocks(self):
        challenge = new_challenge(CONFIG, created="2026-12-24")
        # Din ka nuqsan 0.16 = 10 ka 1.6% > 1.5% hadd
        challenge["closed_trades"].append({
            "symbol": "SOLUSDT", "outcome": "lose", "pnl": -0.16,
            "exit_at": "2026-12-24T10:00:00+05:00", "r_multiple": -0.8})
        challenge["account"]["cash"] = 9.84
        with self.assertRaises(DreamError) as ctx:
            open_challenge_trade(challenge, good_score(), CONFIG,
                                 now=self.now)
        self.assertIn("1.5%", str(ctx.exception))

    def test_daily_loss_below_1_5_pct_allows(self):
        challenge = new_challenge(CONFIG, created="2026-12-24")
        challenge["closed_trades"].append({
            "symbol": "SOLUSDT", "outcome": "lose", "pnl": -0.14,
            "exit_at": "2026-12-24T10:00:00+05:00", "r_multiple": -0.7})
        challenge["account"]["cash"] = 9.86
        trade = open_challenge_trade(challenge, good_score(), CONFIG,
                                     now=self.now)
        self.assertEqual(trade["symbol"], "SOLUSDT")
        self.assertEqual(set(trade["layer_max"]),
                         {"trend", "momentum", "volume", "structure",
                          "volatility"})


if __name__ == "__main__":
    unittest.main()
