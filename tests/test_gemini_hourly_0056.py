"""Gemini hourly 2026-12-25 00:56 PKT safety fix tests.

Khuli leverage shadow trade ka symbol scan list mein hamesha pehle
ho, warna exit miss/late darj hota hai (UCN/RIVER sabak). Sirf
farzi paisa, qaida nahi badalta.
"""
import unittest

from paper_trade_bot.leverage import prioritize_open_symbols


class TestPrioritizeOpenSymbols(unittest.TestCase):
    def test_open_symbol_first_even_if_not_in_scan_list(self):
        exp = {"sleeves": {
            "50x": {"open_trade": {"symbol": "UCNUSDT"}},
            "100x": {"open_trade": None}}}
        symbols = [f"COIN{i}USDT" for i in range(40)]
        out = prioritize_open_symbols(symbols, exp, 30)
        self.assertEqual(out[0], "UCNUSDT")
        self.assertEqual(len(out), 30)
        self.assertEqual(out[1:], symbols[:29])

    def test_no_open_trade_keeps_order_and_cap(self):
        exp = {"sleeves": {"50x": {"open_trade": None},
                           "100x": {"open_trade": None}}}
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
        self.assertEqual(prioritize_open_symbols(symbols, exp, 2),
                         ["BTCUSDT", "ETHUSDT"])

    def test_both_sleeves_same_symbol_once(self):
        exp = {"sleeves": {
            "50x": {"open_trade": {"symbol": "RIVERUSDT"}},
            "100x": {"open_trade": {"symbol": "RIVERUSDT"}}}}
        out = prioritize_open_symbols(["BTCUSDT", "RIVERUSDT"], exp, 30)
        self.assertEqual(out, ["RIVERUSDT", "BTCUSDT"])


if __name__ == "__main__":
    unittest.main()
