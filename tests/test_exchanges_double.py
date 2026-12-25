"""Chief hukm 2026-12-25: tries double + bot-allowed exchanges.

Sirf public data, key/login nahi. Binance data mirror + OKX parser,
cross-exchange farq gate, total try ginti, config double haddain —
risk hadd double nahi hui.
"""
import json
import unittest
from pathlib import Path

from paper_trade_bot.data import (DataError, count_scan_tries,
                                  cross_exchange_check,
                                  cross_exchange_spread_pct,
                                  parse_okx_candles)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text())


class OkxParserTest(unittest.TestCase):
    def test_newest_first_sorted_and_parsed(self):
        payload = {"code": "0", "data": [
            ["1798215180000", "10", "11", "9", "10.5", "100", "0", "0", "0"],
            ["1798215120000", "9", "10", "8", "9.5", "90", "0", "0", "1"],
        ]}
        candles = parse_okx_candles(payload, "BTCUSDT", "okx:test", "t")
        self.assertEqual([c.close for c in candles], [9.5, 10.5])
        self.assertEqual(candles[0].symbol, "BTCUSDT")

    def test_error_payload_rejected(self):
        with self.assertRaises(DataError):
            parse_okx_candles({"code": "51001", "msg": "x"},
                              "BTCUSDT", "s", "t")


class CrossExchangeGateTest(unittest.TestCase):
    def _fetcher(self, price):
        class DS:
            candles = [type("C", (), {"close": price})()]
        return lambda *a, **k: DS()

    def test_spread_math(self):
        self.assertAlmostEqual(
            cross_exchange_spread_pct(100.0, 101.0), 1.0)

    def test_small_spread_passes(self):
        r = cross_exchange_check("BTCUSDT", 100.0, CONFIG,
                                 fetcher=self._fetcher(100.1))
        self.assertTrue(r["passed"])
        self.assertEqual(r["spread_pct"], 0.1)

    def test_large_spread_rejected(self):
        r = cross_exchange_check("BTCUSDT", 100.0, CONFIG,
                                 fetcher=self._fetcher(102.0))
        self.assertFalse(r["passed"])
        self.assertIn("reject", r["reason"])

    def test_confirm_failure_rejected_not_guessed(self):
        def boom(*a, **k):
            raise DataError("HTTP 403")
        r = cross_exchange_check("BTCUSDT", 100.0, CONFIG, fetcher=boom)
        self.assertFalse(r["passed"])
        self.assertIsNone(r["confirm_price"])


class DoubleTriesConfigTest(unittest.TestCase):
    def test_tries_double_count(self):
        self.assertEqual(count_scan_tries(60, 2), 120)
        self.assertEqual(count_scan_tries(30, 1), 30)

    def test_config_doubled_but_risk_not(self):
        self.assertEqual(
            CONFIG["dream"]["universe"]["deep_scan_candidates"], 60)
        self.assertEqual(
            CONFIG["leverage_experiment"]["scalp"]["max_symbols"], 60)
        self.assertEqual(CONFIG["dream"]["universe"]["size"], 160)
        # Risk haddain double NAHI huin
        self.assertEqual(
            CONFIG["leverage_experiment"]["daily_loss_limit_pct"], 20.0)
        self.assertEqual(CONFIG["risk"]["risk_pct_first_trades"], 0.5)
        self.assertEqual(
            CONFIG["exchange"]["binance_base_url"],
            "https://data-api.binance.vision")
        self.assertIn("okx", CONFIG["exchange"]["sources"])


if __name__ == "__main__":
    unittest.main()
