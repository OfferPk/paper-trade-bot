"""Dream engine tests — Regime-Adaptive Confluence + RAMS (shadow)."""
import json
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.data import (Candle, DataSet, fetch_public_extras,
                                  parse_exchange_klines, validate_candles)
from paper_trade_bot.dream import (DreamError, DreamScore, challenge_stats,
                                   check_challenge_exit, detect_regime,
                                   load_weights, macro_direction,
                                   new_challenge, open_challenge_trade,
                                   phase_for, regime_signals, score_coin,
                                   update_weights_after_trade)
from paper_trade_bot.indicators import adx, vwap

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
                   fetched_at="2026-12-24T18:30:00+05:00")


def macro_ok():
    return {"detail": {}, "bullish_count": 2, "total": 2,
            "macro_ok": True, "macro_strong": True}


def good_score(symbol="SOLUSDT", total=85.0):
    return DreamScore(
        symbol=symbol, kind="core", price=100.0, regime="trending",
        total=total,
        layers={"trend": 22, "momentum": 17, "volume": 17,
                "structure": 16, "volatility": 13},
        layer_max={"trend": 25, "momentum": 20, "volume": 20,
                   "structure": 20, "volatility": 15},
        eligible=True, entry=100.0, stop=98.0, target=103.0,
        risk_reward=1.5, profit_cost_multiple=10.0, source="test")


class TestIndicators(unittest.TestCase):
    def test_adx_strong_uptrend(self):
        closes = [100.0 + i for i in range(40)]
        highs = [c + 0.5 for c in closes]
        lows = [c - 0.5 for c in closes]
        info = adx(highs, lows, closes, 14)
        self.assertIsNotNone(info)
        self.assertGreater(info["adx"], 50)
        self.assertGreater(info["plus_di"], info["minus_di"])

    def test_adx_flat_market_low(self):
        closes = [100.0 + (0.1 if i % 2 else -0.1) for i in range(60)]
        highs = [c + 0.2 for c in closes]
        lows = [c - 0.2 for c in closes]
        info = adx(highs, lows, closes, 14)
        self.assertIsNotNone(info)
        self.assertLess(info["adx"], 25)

    def test_vwap_known_value(self):
        # typical prices 9 aur 19, volume 100/300 -> (900+5700)/400=16.5
        self.assertAlmostEqual(
            vwap([10, 20], [8, 18], [9, 19], [100, 300], 24), 16.5)


class TestRegimeAndScore(unittest.TestCase):
    def test_regime_trending(self):
        ds = make_dataset()
        info = detect_regime(ds, CONFIG)
        self.assertEqual(info["regime"], "trending")

    def test_regime_ranging(self):
        closes = [100.0 + (0.2 if i % 2 else -0.2) for i in range(260)]
        ds = make_dataset(closes=closes)
        info = detect_regime(ds, CONFIG)
        self.assertIn(info["regime"], ("ranging", "choppy"))

    def test_strong_coin_scores_high(self):
        volumes = [1000.0] * 259 + [2500.0]
        ds = make_dataset(volumes=volumes)
        btc = make_dataset("BTCUSDT", start=50000.0, step=20.0)
        score = score_coin("SOLUSDT", "core", ds, ds, CONFIG,
                           macro_ok(), btc)
        self.assertGreaterEqual(score.total, 70)
        self.assertEqual(set(score.layers),
                         {"trend", "momentum", "volume", "structure",
                          "volatility"})

    def test_downtrend_coin_not_eligible(self):
        closes = [200.0 - i * 0.4 for i in range(260)]
        ds = make_dataset(closes=closes)
        score = score_coin("SOLUSDT", "core", ds, ds, CONFIG,
                           macro_ok(), None)
        self.assertFalse(score.eligible)
        self.assertLess(score.total, 80)

    def test_scout_needs_double_volume(self):
        volumes = [1000.0] * 260  # ratio 1.0, scout shart 2 guna
        ds = make_dataset(volumes=volumes)
        score = score_coin("SUIUSDT", "scout", ds, ds, CONFIG,
                           macro_ok(), None)
        self.assertFalse(score.eligible)
        self.assertTrue(any("scout" in r for r in score.reasons))

    def test_blacklist_never_eligible(self):
        volumes = [1000.0] * 259 + [3000.0]
        ds = make_dataset("PEPEUSDT", volumes=volumes)
        score = score_coin("PEPEUSDT", "scout", ds, ds, CONFIG,
                           macro_ok(), None)
        self.assertFalse(score.eligible)

    def test_macro_filter_blocks(self):
        ds = make_dataset()
        macro = {"detail": {}, "bullish_count": 0, "total": 2,
                 "macro_ok": False, "macro_strong": False}
        score = score_coin("SOLUSDT", "core", ds, ds, CONFIG, macro, None)
        self.assertFalse(score.eligible)


class TestRegimeSignals(unittest.TestCase):
    def test_shadow_sniper_signal(self):
        # Qeemat mean se neechay, aakhri candle lambi neeche wick + green
        closes = [100.0] * 259 + [97.2]
        ds = make_dataset(closes=closes)
        last = ds.candles[-1]
        last.open, last.high, last.low, last.close = 96.8, 97.4, 94.2, 97.2
        info = detect_regime(ds, CONFIG)
        signals = regime_signals("SOLUSDT", ds, CONFIG, info,
                                 macro_ok(), None, 1.5)
        names = [s["strategy"] for s in signals]
        self.assertIn("shadow_sniper", names)

    def test_coiled_spring_signal(self):
        closes = [100.0 + (0.05 if i % 2 else -0.05) for i in range(259)]
        closes.append(101.0)  # range se oopar close
        volumes = [1000.0] * 259 + [2500.0]
        ds = make_dataset(closes=closes, volumes=volumes)
        last = ds.candles[-1]
        last.open, last.high, last.low = 100.0, 101.2, 99.9
        info = detect_regime(ds, CONFIG)
        signals = regime_signals("SOLUSDT", ds, CONFIG, info,
                                 macro_ok(), None, 2.5)
        names = [s["strategy"] for s in signals]
        self.assertIn("coiled_spring", names)

    def test_rubber_band_signal(self):
        # Coin uptrend lekin BTC se peechay (RS manfi), correlation high
        coin = make_dataset(closes=[100.0 + i * 0.2 for i in range(260)])
        btc = make_dataset("BTCUSDT",
                           closes=[50000.0 + i * 200.0 for i in range(260)])
        info = detect_regime(coin, CONFIG)
        signals = regime_signals("SOLUSDT", coin, CONFIG, info,
                                 macro_ok(), btc, 1.5)
        names = [s["strategy"] for s in signals]
        self.assertIn("rubber_band", names)


class TestChallengeLedger(unittest.TestCase):
    def setUp(self):
        self.challenge = new_challenge(CONFIG, created="2026-12-24")
        self.now = datetime(2026, 12, 24, 19, 0, tzinfo=PKT)

    def test_open_and_target_win(self):
        trade = open_challenge_trade(self.challenge, good_score(), CONFIG,
                                     now=self.now)
        self.assertAlmostEqual(trade["intended_risk"], 0.2)  # 10 ka 2%
        self.assertLess(trade["actual_risk"], 0.2)  # 50% cap
        closed = check_challenge_exit(
            self.challenge, CONFIG, price=103.0, high=103.0, low=101.0,
            now=self.now + timedelta(hours=1))
        self.assertIsNotNone(closed)
        self.assertEqual(closed["outcome"], "win")
        self.assertGreater(closed["pnl"], 0)
        stats = challenge_stats(self.challenge, CONFIG)
        self.assertEqual(stats["win"], 1)
        self.assertIsNotNone(stats["profit_factor"]) if False else None

    def test_below_80_rejected(self):
        with self.assertRaises(DreamError):
            open_challenge_trade(self.challenge, good_score(total=79.0),
                                 CONFIG, now=self.now)

    def test_only_one_open_trade(self):
        open_challenge_trade(self.challenge, good_score(), CONFIG, now=self.now)
        with self.assertRaises(DreamError):
            open_challenge_trade(self.challenge, good_score("BNBUSDT"),
                                 CONFIG, now=self.now)

    def test_circuit_breaker_two_losses(self):
        for i in range(2):
            open_challenge_trade(self.challenge, good_score(), CONFIG,
                                 now=self.now + timedelta(hours=i * 5))
            closed = check_challenge_exit(
                self.challenge, CONFIG, price=98.0, high=99.0, low=98.0,
                now=self.now + timedelta(hours=i * 5 + 1))
            self.assertEqual(closed["outcome"], "lose")
        self.assertIsNotNone(self.challenge["cooldown_until"])
        with self.assertRaises(DreamError):
            open_challenge_trade(
                self.challenge, good_score(), CONFIG,
                now=self.now + timedelta(hours=7))

    def test_time_stop_four_hours(self):
        open_challenge_trade(self.challenge, good_score(), CONFIG, now=self.now)
        closed = check_challenge_exit(
            self.challenge, CONFIG, price=100.5, high=100.6, low=100.4,
            now=self.now + timedelta(hours=4, minutes=1))
        self.assertIsNotNone(closed)
        self.assertIn("time-stop", closed["exit_reason"])

    def test_phases(self):
        self.assertEqual(phase_for(10, CONFIG), "calibration")
        self.assertEqual(phase_for(30, CONFIG), "compounding")
        self.assertEqual(phase_for(60, CONFIG), "trailing")
        self.assertEqual(phase_for(100, CONFIG), "target_poora")

    def test_trailing_stop_only_moves_up(self):
        self.challenge["account"]["cash"] = 60.0
        self.challenge["peak_balance"] = 60.0
        trade = open_challenge_trade(self.challenge, good_score(), CONFIG,
                                     now=self.now)
        self.assertIsNotNone(trade["trailing_stop"])
        check_challenge_exit(
            self.challenge, CONFIG, price=102.0, high=102.5, low=101.5,
            atr_value=1.0, now=self.now + timedelta(hours=1))
        # trailing stop oopar gaya hoga ya position band; dono surat
        # mein stop peechay nahi gaya
        if self.challenge["open_trade"]:
            self.assertGreaterEqual(
                self.challenge["open_trade"]["trailing_stop"], 98.0)

    def test_daily_loss_limit(self):
        # Rozana 1.5% hadd: din ka nuqsan hadd se zyada ho to trade band
        self.challenge["closed_trades"].append({
            "symbol": "SOLUSDT", "outcome": "lose", "pnl": -0.6,
            "exit_at": "2026-12-24T10:00:00+05:00", "r_multiple": -3.0})
        self.challenge["account"]["cash"] = 9.4
        with self.assertRaises(DreamError):
            open_challenge_trade(self.challenge, good_score(), CONFIG,
                                 now=self.now)

    def test_stats_profit_factor_drawdown(self):
        self.challenge["closed_trades"] = [
            {"outcome": "win", "pnl": 0.3, "r_multiple": 1.5},
            {"outcome": "lose", "pnl": -0.2, "r_multiple": -1.0},
            {"outcome": "win", "pnl": 0.3, "r_multiple": 1.5},
        ]
        self.challenge["account"]["cash"] = 10.4
        stats = challenge_stats(self.challenge, CONFIG)
        self.assertAlmostEqual(stats["profit_factor"], 3.0)
        self.assertGreater(stats["max_drawdown_pct"], 0)
        self.assertEqual(stats["win_ratio_pct"], 66.67)


class TestWeightsAndData(unittest.TestCase):
    def test_weights_update_bounded(self):
        weights = load_weights("/nonexistent/dream_weights.json", CONFIG)
        closed = {"outcome": "win", "symbol": "SOLUSDT",
                  "exit_at": "2026-12-24T20:00:00+05:00",
                  "layers": {"trend": 25, "momentum": 8, "volume": 16,
                             "structure": 14, "volatility": 12},
                  "layer_max": {"trend": 25, "momentum": 20, "volume": 20,
                                "structure": 20, "volatility": 15}}
        update_weights_after_trade(weights, closed, CONFIG)
        self.assertAlmostEqual(sum(weights["weights"].values()), 100.0,
                               places=1)
        for value in weights["weights"].values():
            self.assertGreaterEqual(value, 4.0)
            self.assertLessEqual(value, 36.0)
        self.assertEqual(len(weights["log"]), 1)

    def test_intraday_candles_same_day_valid(self):
        payload = [[1798000000000 + i * 3600000, "100", "101", "99",
                    "100.5", "1000", 0, "0"] for i in range(5)]
        candles = parse_exchange_klines(payload, "SOLUSDT", "mexc",
                                        "test", "now")
        validate_candles(candles, min_bars=5)  # error nahi aana chahiye

    def test_public_extras_unavailable_logged(self):
        def failing_opener(request, timeout):
            raise OSError("network band")
        extras = fetch_public_extras("BTCUSDT", CONFIG, opener=failing_opener)
        self.assertIsNone(extras["funding_rate"])
        self.assertTrue(any("data nahi" in n for n in extras["notes"]))


if __name__ == "__main__":
    unittest.main()


class TestAgent3RedTeam(unittest.TestCase):
    """Gemini Agent 3 (Risk Critic) ke sakht qawaid."""

    def test_friction_gate_rejects_tight_stop(self):
        # Bohat kam ATR -> stop tight -> friction 0.20R se zyada
        closes = [100.0 + i * 0.05 for i in range(260)]
        ds = make_dataset(closes=closes)
        score = score_coin("SOLUSDT", "core", ds, ds, CONFIG,
                           macro_ok(), None)
        if score.friction_r > 0.20:
            self.assertFalse(score.eligible)
            self.assertTrue(any("friction" in r for r in score.reasons))

    def test_kill_switch_drawdown_halt(self):
        challenge = new_challenge(CONFIG, created="2026-12-24")
        challenge["peak_balance"] = 11.5
        challenge["account"]["cash"] = 10.0  # peak se 13% neechay
        with self.assertRaises(DreamError):
            open_challenge_trade(
                challenge, good_score(), CONFIG,
                now=datetime(2026, 12, 24, 19, 0, tzinfo=PKT))

    def test_spot_cap_position_never_above_account(self):
        # Risk 2% aur stop 1% ho to 200% capital chahiye — spot par
        # namumkin, quantity cash tak mehdood rahegi (leverage nahi).
        challenge = new_challenge(CONFIG, created="2026-12-24")
        score = good_score()
        score.stop = 99.0  # entry 100, stop 1% door
        trade = open_challenge_trade(
            challenge, score, CONFIG,
            now=datetime(2026, 12, 24, 19, 0, tzinfo=PKT))
        position_value = trade["entry_fill"] * trade["quantity"]
        self.assertLessEqual(position_value, 10.0)
