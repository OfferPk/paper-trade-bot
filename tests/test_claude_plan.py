"""Claude plan tests — Healthy Dip, lookahead jaanch, sakht risk."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.data import (Candle, DataSet, closed_candles,
                                  fetch_exchange_klines)
from paper_trade_bot.dream import (DreamError, DreamScore, check_challenge_exit,
                                   detect_regime, healthy_dip_signal,
                                   new_challenge, open_challenge_trade,
                                   regime_signals, score_coin)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))


def make_dataset(symbol="SOLUSDT", closes=None, volumes=None, hours=1):
    closes = closes or [100.0 + i * 0.4 for i in range(260)]
    volumes = volumes or [1000.0] * len(closes)
    candles = []
    base = datetime(2026, 12, 10, tzinfo=timezone.utc)
    for i, close in enumerate(closes):
        open_price = closes[i - 1] if i else close - 0.1
        candles.append(Candle(
            day=(base + timedelta(hours=i * hours)).date(), symbol=symbol,
            open=open_price, high=max(open_price, close) + 0.3,
            low=min(open_price, close) - 0.3, close=close,
            volume=volumes[i], source="test",
            open_time_ms=int((base + timedelta(
                hours=i * hours)).timestamp() * 1000)))
    return DataSet(symbol=symbol, candles=candles, source="test",
                   fetched_at="2026-12-24T18:45:00+05:00")


def dip_closes():
    closes = [100.0 + i * 0.15 for i in range(250)]
    base = closes[-1]
    closes += [base - 0.8, base - 1.6, base - 2.4, base - 3.0,
               base - 3.4, base - 3.6, base - 3.5, base - 3.2,
               base - 2.8, base - 2.2]
    return closes


def healthy_sets():
    coin_1h = make_dataset(closes=dip_closes())
    coin_4h = make_dataset(closes=[100.0 + i * 0.2 for i in range(260)],
                           hours=4)
    btc_4h = make_dataset("BTCUSDT",
                          closes=[50000.0 + i * 50.0 for i in range(260)],
                          hours=4)
    btc_1h = make_dataset("BTCUSDT",
                          closes=[50000.0 + i * 20.0 for i in range(260)])
    return coin_1h, coin_4h, btc_4h, btc_1h


def good_score(stop=98.0):
    return DreamScore(
        symbol="SOLUSDT", kind="core", price=100.0, regime="trending",
        total=85.0, layers={"trend": 22, "momentum": 17, "volume": 17,
                            "structure": 16, "volatility": 13},
        layer_max={"trend": 25, "momentum": 20, "volume": 20,
                   "structure": 20, "volatility": 15},
        eligible=True, entry=100.0, stop=stop, target=103.0,
        risk_reward=1.5, profit_cost_multiple=10.0, source="test")


class TestHealthyDip(unittest.TestCase):
    def test_healthy_dip_signal(self):
        coin_1h, coin_4h, btc_4h, btc_1h = healthy_sets()
        info = detect_regime(coin_1h, CONFIG)
        signal = healthy_dip_signal("SOLUSDT", coin_1h, coin_4h, btc_4h,
                                    btc_1h, CONFIG, info, 1.5)
        self.assertIsNotNone(signal)
        self.assertEqual(signal["strategy"], "healthy_dip")
        self.assertGreater(signal["rs_7d_pct"], 0)
        # Exit khaaka: stop 1.5xATR, target stop ka 2 guna
        price = coin_1h.closes[-1]
        self.assertAlmostEqual(signal["target"] - price,
                               2.0 * (price - signal["stop"]), places=5)

    def test_market_filter_blocks_when_btc_weak(self):
        coin_1h, coin_4h, _btc_4h, btc_1h = healthy_sets()
        weak_btc_4h = make_dataset(
            "BTCUSDT", closes=[60000.0 - i * 50.0 for i in range(260)],
            hours=4)
        info = detect_regime(coin_1h, CONFIG)
        signal = healthy_dip_signal("SOLUSDT", coin_1h, coin_4h,
                                    weak_btc_4h, btc_1h, CONFIG, info, 1.5)
        self.assertIsNone(signal)

    def test_healthy_dip_in_regime_signals(self):
        coin_1h, coin_4h, btc_4h, btc_1h = healthy_sets()
        info = detect_regime(coin_1h, CONFIG)
        macro = {"macro_ok": True, "macro_strong": True}
        signals = regime_signals("SOLUSDT", coin_1h, CONFIG, info, macro,
                                 btc_1h, 1.5, ds4h=coin_4h, btc_4h=btc_4h)
        self.assertIn("healthy_dip", [s["strategy"] for s in signals])


class TestLookahead(unittest.TestCase):
    def test_closed_candles_drops_incomplete(self):
        now = datetime(2026, 12, 24, 14, 30, tzinfo=timezone.utc)
        candles = []
        for i, hour in enumerate((12, 13, 14)):
            open_dt = datetime(2026, 12, 24, hour, tzinfo=timezone.utc)
            candles.append(Candle(
                open_dt.date(), "SOLUSDT", 100, 101, 99, 100.5, 10,
                open_time_ms=int(open_dt.timestamp() * 1000)))
        kept, dropped = closed_candles(candles, "1h", now=now)
        self.assertEqual((len(kept), dropped), (2, 1))

    def test_fetch_drops_incomplete_last_candle(self):
        now = datetime.now(timezone.utc)
        start = now - timedelta(hours=70)
        rows = []
        for i in range(70):
            open_dt = start + timedelta(hours=i)
            rows.append([int(open_dt.timestamp() * 1000), "100", "101",
                         "99", "100.5", "1000",
                         int((open_dt + timedelta(hours=1)).timestamp()
                             * 1000), "0"])
        # Aakhri chalti candle: extreme qeemat, signal badal sakti thi
        open_dt = now.replace(minute=0, second=0, microsecond=0)
        rows.append([int(open_dt.timestamp() * 1000), "100", "999",
                     "1", "500", "999999",
                     int((open_dt + timedelta(hours=1)).timestamp()
                         * 1000), "0"])

        class FakeResponse:
            def read(self):
                return json.dumps(rows).encode()

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        dataset = fetch_exchange_klines(
            "mexc", "SOLUSDT", CONFIG, min_bars=60,
            opener=lambda request, timeout: FakeResponse(),
            interval="1h", limit=70)
        self.assertEqual(dataset.dropped_incomplete, 1)
        self.assertEqual(dataset.last.close, 100.5)
        self.assertEqual(len(dataset.candles), 70)

    def test_incomplete_candle_does_not_change_signal(self):
        coin_1h, coin_4h, btc_4h, btc_1h = healthy_sets()
        macro = {"macro_ok": True, "macro_strong": True}
        before = score_coin("SOLUSDT", "core", coin_1h, coin_1h, CONFIG,
                            macro, btc_1h, ds4h=coin_4h, btc_4h=btc_4h)
        # Chalti incomplete candle extreme values ke saath jodo, phir
        # band-candle filter lagao — score/signal wohi rehna chahiye.
        last = coin_1h.candles[-1]
        incomplete = Candle(
            last.day, "SOLUSDT", last.close, last.close * 3,
            last.close * 0.2, last.close * 2.5, 999999.0, source="test",
            open_time_ms=last.open_time_ms + 3600000)
        now = datetime.fromtimestamp(
            (last.open_time_ms + 3600000) / 1000 + 1800,
            tz=timezone.utc)
        kept, dropped = closed_candles(
            coin_1h.candles + [incomplete], "1h", now=now)
        self.assertEqual(dropped, 1)
        filtered = DataSet(symbol="SOLUSDT", candles=kept, source="test")
        after = score_coin("SOLUSDT", "core", filtered, filtered, CONFIG,
                           macro, btc_1h, ds4h=coin_4h, btc_4h=btc_4h)
        self.assertEqual(before.total, after.total)
        self.assertEqual([s["strategy"] for s in before.signals],
                         [s["strategy"] for s in after.signals])


class TestClaudeRisk(unittest.TestCase):
    def setUp(self):
        self.challenge = new_challenge(CONFIG, created="2026-12-24")
        self.now = datetime(2026, 12, 24, 19, 0, tzinfo=PKT)

    def test_position_cap_half_balance(self):
        # Stop 1% door: risk hisaab se position 20 USDT banti, cap 5 hai
        trade = open_challenge_trade(self.challenge, good_score(stop=99.0),
                                     CONFIG, now=self.now)
        self.assertLessEqual(trade["position_value"], 5.0)

    def test_stop_too_far_skipped(self):
        with self.assertRaises(DreamError) as ctx:
            open_challenge_trade(self.challenge, good_score(stop=96.0),
                                 CONFIG, now=self.now)
        self.assertIn("3.5", str(ctx.exception))

    def test_two_losses_day_band(self):
        for hour in (10, 12):
            self.challenge["closed_trades"].append({
                "symbol": "SOLUSDT", "outcome": "lose", "pnl": -0.1,
                "exit_at": f"2026-12-24T{hour}:00:00+05:00",
                "r_multiple": -0.5})
        self.challenge["account"]["cash"] = 9.8
        with self.assertRaises(DreamError) as ctx:
            open_challenge_trade(self.challenge, good_score(), CONFIG,
                                 now=self.now)
        self.assertIn("din band", str(ctx.exception))

    def test_two_losses_cooldown_until_midnight(self):
        for i in range(2):
            open_challenge_trade(
                self.challenge, good_score(), CONFIG,
                now=self.now + timedelta(hours=i * 2))
            closed = check_challenge_exit(
                self.challenge, CONFIG, price=98.0, high=99.0, low=98.0,
                now=self.now + timedelta(hours=i * 2 + 1))
            self.assertEqual(closed["outcome"], "lose")
        # Doosri haar 22:00 PKT, cooldown aglay din 00:00 tak
        self.assertEqual(self.challenge["cooldown_until"],
                         "2026-12-25T00:00:00+05:00")

    def test_balance_eight_halt(self):
        self.challenge["account"]["cash"] = 8.0
        self.challenge["peak_balance"] = 8.5  # drawdown halt se pehle na aaye
        with self.assertRaises(DreamError) as ctx:
            open_challenge_trade(self.challenge, good_score(), CONFIG,
                                 now=self.now)
        self.assertIn("halt", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
