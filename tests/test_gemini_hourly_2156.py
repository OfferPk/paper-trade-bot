import sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.data import cross_exchange_check, DataError

CFG = {"exchange": {"cross_exchange": {"confirm_source": "binance",
                                       "max_spread_pct": 0.5}}}

class RejectReasonCode(unittest.TestCase):
    def test_not_listed(self):
        def fetch(*a, **k): raise DataError("binance HTTP 400 invalid symbol")
        r = cross_exchange_check("CAPUSDT", 1.0, CFG, fetcher=fetch)
        self.assertFalse(r["passed"])
        self.assertEqual(r["reason_code"], "not_listed_external")

    def test_disagreed(self):
        class DS: candles = [type("C", (), {"close": 1.02})()]
        r = cross_exchange_check("BTCUSDT", 1.0, CFG,
                                 fetcher=lambda *a, **k: DS())
        self.assertFalse(r["passed"])
        self.assertEqual(r["reason_code"], "price_signal_disagreed")

    def test_confirmed(self):
        class DS: candles = [type("C", (), {"close": 1.001})()]
        r = cross_exchange_check("BTCUSDT", 1.0, CFG,
                                 fetcher=lambda *a, **k: DS())
        self.assertTrue(r["passed"])
        self.assertEqual(r["reason_code"], "confirmed")

if __name__ == "__main__":
    unittest.main()
