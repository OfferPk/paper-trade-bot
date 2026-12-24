import json
import math
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from paper_trade_bot.backtest import run_backtest
from paper_trade_bot.checklist import evaluate
from paper_trade_bot.data import (Candle, DataError, DataSet, check_fresh,
                                  load_csv, validate_candles)

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config.json")
                    .read_text(encoding="utf-8"))


def synthetic_candles(n=160):
    """Deterministic synthetic uptrend with pullbacks (asal data nahi)."""
    candles, price, day, i = [], 100.0, date(2026, 5, 4), 0
    while len(candles) < n:
        if day.weekday() < 5:
            phase = i % 17
            drift = 0.6 if phase < 12 else -1.0
            open_ = price
            close = price + drift + math.sin(i / 6) * 0.08
            volume = 2000000 if (close > open_ and phase == 0) else (
                900000 if close > open_ else 700000)
            candles.append(Candle(day, "SAMPLE", open_,
                                  max(open_, close) + 0.3,
                                  min(open_, close) - 0.3, close, volume))
            price, i = close, i + 1
        day += timedelta(days=1)
    return candles


def passing_window():
    candles = synthetic_candles()
    for i in range(35, len(candles)):
        window = DataSet("SAMPLE", candles[:i + 1])
        if evaluate(window, CONFIG, capital_pkr=100000).passed:
            return window
    raise AssertionError("synthetic data mein koi passing window nahi mila")


class TestChecklist(unittest.TestCase):
    def test_passing_setup_exists_and_passes_all_8(self):
        result = evaluate(passing_window(), CONFIG, capital_pkr=100000)
        self.assertTrue(result.passed)
        self.assertEqual(len(result.points), 8)
        self.assertGreaterEqual(len(result.confirmations), 3)
        self.assertGreaterEqual(result.risk_reward, 1.5)

    def test_major_news_blocks_trade(self):
        result = evaluate(passing_window(), CONFIG, capital_pkr=100000,
                          major_news=True)
        self.assertFalse(result.passed)
        self.assertIn("f", result.failed_keys)

    def test_consecutive_losses_block_trade(self):
        result = evaluate(passing_window(), CONFIG, capital_pkr=100000,
                          consecutive_losses=2)
        self.assertFalse(result.passed)
        self.assertIn("g", result.failed_keys)

    def test_downtrend_fails_trend_point(self):
        candles, price, day = [], 200.0, date(2026, 5, 4)
        while len(candles) < 60:
            if day.weekday() < 5:
                close = price - 1.0
                candles.append(Candle(day, "SAMPLE", price, price + 0.3,
                                      close - 0.3, close, 500000))
                price = close
            day += timedelta(days=1)
        result = evaluate(DataSet("SAMPLE", candles), CONFIG,
                          capital_pkr=100000)
        self.assertFalse(result.passed)
        self.assertIn("a", result.failed_keys)

    def test_fomo_zone_blocks_trade(self):
        window = passing_window()
        entry = window.closes[-1]
        result = evaluate(window, CONFIG, capital_pkr=100000,
                          entry_zone=(entry * 0.90, entry * 0.92))
        self.assertFalse(result.passed)
        self.assertIn("h", result.failed_keys)


class TestData(unittest.TestCase):
    def test_validate_rejects_bad_ohlc(self):
        bad = [Candle(date(2026, 12, 24), "OGDC", 100, 99, 98, 100, 1000)]
        with self.assertRaises(DataError):
            validate_candles(bad)

    def test_validate_rejects_duplicate_dates(self):
        rows = [Candle(date(2026, 12, 24), "OGDC", 100, 101, 99, 100, 1000),
                Candle(date(2026, 12, 24), "OGDC", 100, 101, 99, 100, 1000)]
        with self.assertRaises(DataError):
            validate_candles(rows)

    def test_stale_data_rejected(self):
        rows = [Candle(date(2026, 12, 1), "OGDC", 100, 101, 99, 100, 1000)]
        with self.assertRaises(DataError):
            check_fresh(rows, max_age_days=4, today=date(2026, 12, 24))

    def test_fresh_data_ok(self):
        rows = [Candle(date(2026, 12, 24), "OGDC", 100, 101, 99, 100, 1000)]
        check_fresh(rows, max_age_days=4, today=date(2026, 12, 24))

    def test_load_csv_skips_synthetic_comment(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.csv"
            path.write_text(
                "# SYNTHETIC SAMPLE\n"
                "date,symbol,open,high,low,close,volume\n"
                "2026-12-24,SAMPLE,100,101,99,100.5,1000\n",
                encoding="utf-8")
            dataset = load_csv(path, symbol="SAMPLE")
            self.assertEqual(len(dataset.candles), 1)
            self.assertEqual(dataset.candles[0].close, 100.5)

    def test_load_csv_bad_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.csv"
            path.write_text("date,close\n2026-12-24,100\n", encoding="utf-8")
            with self.assertRaises(DataError):
                load_csv(path, symbol="SAMPLE")


class TestBacktest(unittest.TestCase):
    def test_backtest_on_synthetic_sample(self):
        dataset = DataSet("SAMPLE", synthetic_candles())
        outcome = run_backtest(dataset, CONFIG)
        self.assertGreaterEqual(outcome["stats"]["closed_trades"], 1)
        for trade in outcome["trades"]:
            self.assertIn(trade["outcome"], ("win", "lose", "breakeven"))
            self.assertIn("post_mortem", trade)


if __name__ == "__main__":
    unittest.main()
