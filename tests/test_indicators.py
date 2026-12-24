import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from paper_trade_bot import indicators


class TestIndicators(unittest.TestCase):
    def test_sma_known_value(self):
        self.assertEqual(indicators.sma([1, 2, 3, 4, 5], 5), 3.0)
        self.assertEqual(indicators.sma([1, 2, 3, 4, 5], 3), 4.0)
        self.assertIsNone(indicators.sma([1, 2], 5))

    def test_ema_moves_toward_price(self):
        values = [10.0] * 10 + [20.0]
        result = indicators.ema(values, 5)
        self.assertGreater(result, 10.0)
        self.assertLess(result, 20.0)

    def test_rsi_all_gains_is_100(self):
        values = [float(i) for i in range(1, 40)]
        self.assertEqual(indicators.rsi(values, 14), 100.0)

    def test_rsi_all_losses_is_0(self):
        values = [float(i) for i in range(40, 1, -1)]
        self.assertEqual(indicators.rsi(values, 14), 0.0)

    def test_rsi_needs_enough_data(self):
        self.assertIsNone(indicators.rsi([1, 2, 3], 14))

    def test_macd_uptrend_positive(self):
        values = [100 + i * 0.8 for i in range(60)]
        result = indicators.macd(values)
        self.assertIsNotNone(result)
        self.assertGreater(result["macd"], 0)

    def test_macd_needs_enough_data(self):
        self.assertIsNone(indicators.macd([1.0] * 10))

    def test_support_resistance_recent_swing_low(self):
        highs = [110, 112, 111, 113, 112, 114, 113, 115, 114, 116]
        lows = [100, 102, 101, 103, 102, 104, 103, 105, 104, 106]
        sr = indicators.support_resistance(highs, lows, lookback=10)
        self.assertEqual(sr["resistance"], 116)
        self.assertGreaterEqual(sr["support_low"], 100)
        self.assertLessEqual(sr["support_low"], 105)

    def test_volume_ratio(self):
        volumes = [100.0] * 20 + [250.0]
        self.assertAlmostEqual(indicators.volume_ratio(volumes, 20), 2.5)

    def test_structure_uptrend(self):
        highs = [10, 12, 11, 13, 12, 14, 13, 15]
        lows = [8, 10, 9, 11, 10, 12, 11, 13]
        self.assertTrue(indicators.structure_uptrend(highs, lows, lookback=8))

    def test_structure_downtrend_false(self):
        highs = [15, 13, 14, 12, 13, 11, 12, 10]
        lows = [13, 11, 12, 10, 11, 9, 10, 8]
        self.assertFalse(indicators.structure_uptrend(highs, lows, lookback=8))


    def test_atr_known_value(self):
        # Har candle range 2, close darmiyan mein: TR har dafa 2, ATR 2.
        highs = [11.0] * 20
        lows = [9.0] * 20
        closes = [10.0] * 20
        self.assertAlmostEqual(indicators.atr(highs, lows, closes, 14), 2.0)

    def test_atr_gap_counts(self):
        highs = [11.0] * 15 + [21.0]
        lows = [9.0] * 15 + [19.0]
        closes = [10.0] * 15 + [20.0]
        # Aakhri TR = max(2, |21-10|, |19-10|) = 11, ATR 2 se barh jayega.
        self.assertGreater(indicators.atr(highs, lows, closes, 14), 2.0)

    def test_atr_needs_enough_data(self):
        self.assertIsNone(indicators.atr([1.0] * 5, [1.0] * 5, [1.0] * 5, 14))


if __name__ == "__main__":
    unittest.main()
