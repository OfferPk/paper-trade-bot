"""Chief faisla 2026-12-29 10:26 PKT: entry live qeemat par.

Signal band candles se, entry live ticker se. Purani band candle
close par entry kabhi nahi; live na mile to entry band.
Volume qaida nahi badla.
"""
import io
import json
import unittest

from paper_trade_bot.data import DataError, fetch_live_price, parse_live_price
from paper_trade_bot.danger_skills import scan_shadow
from paper_trade_bot.sympathy import verify_candidate

CONFIG = {"exchange": {"primary": "mexc", "fallback": "binance",
                       "sources": ["okx"],
                       "mexc_base_url": "https://api.mexc.com",
                       "binance_base_url": "https://data-api.binance.vision",
                       "okx_base_url": "https://www.okx.com"},
          "data": {"timeout_seconds": 5}}


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener_for(payloads):
    def _open(request, timeout):
        url = request.full_url
        for key, payload in payloads.items():
            if key in url:
                return FakeResp(json.dumps(payload).encode())
        raise OSError("no route " + url)
    return _open


class LivePriceTest(unittest.TestCase):
    def test_parse_mexc_binance_okx(self):
        self.assertEqual(parse_live_price({"price": "100.5"}, "mexc"), 100.5)
        self.assertEqual(parse_live_price({"price": "99"}, "binance"), 99.0)
        self.assertEqual(parse_live_price(
            {"code": "0", "data": [{"last": "101.25"}]}, "okx"), 101.25)

    def test_parse_kharab_qeemat_reject(self):
        for payload, ex in (({"price": "0"}, "mexc"),
                            ({"code": "1", "data": []}, "okx"),
                            ({"msg": "err"}, "binance")):
            with self.assertRaises(DataError):
                parse_live_price(payload, ex)

    def test_fetch_live_source_waqt(self):
        live = fetch_live_price("BTCUSDT", CONFIG, opener=opener_for(
            {"api.mexc.com": {"symbol": "BTCUSDT", "price": "90000.5"}}))
        self.assertEqual(live["price"], 90000.5)
        self.assertIn("mexc:", live["source"])
        self.assertIn("+05:00", live["fetched_at_pkt"])

    def test_fetch_fallback_okx(self):
        live = fetch_live_price("ETHUSDT", CONFIG, opener=opener_for(
            {"okx.com": {"code": "0", "data": [{"last": "3000"}]}}))
        self.assertEqual(live["price"], 3000.0)
        self.assertIn("okx:", live["source"])

    def test_live_na_mile_to_error_purani_qeemat_nahi(self):
        with self.assertRaises(DataError):
            fetch_live_price("BTCUSDT", CONFIG, opener=opener_for({}))

    def test_sympathy_live_baghair_reject(self):
        cand = {"symbol": "ETHUSDT", "leader": "BTCUSDT",
                "direction": "long", "timeframe_minutes": 60,
                "evidence": ["a", "b", "c"]}
        candles = [{"symbol": "ETHUSDT", "open_time_ms": i * 3600000,
                    "open": 100, "high": 101, "low": 99, "close": 100,
                    "volume": 10} for i in range(220)]
        verdict = verify_candidate(cand, candles, [], {}, live_price=None)
        self.assertFalse(verdict["approved"])
        self.assertTrue(any("live qeemat" in r for r in verdict["reasons"]))

    def test_danger_live_baghair_entry_nahi(self):
        ledger = {"paper_only": True, "scans": 0, "candidates": 0,
                  "open_trade": None, "closed_trades": []}
        _ledger, found, opened = scan_shadow({}, 60, ledger, live_prices={})
        self.assertEqual(found, [])
        self.assertIsNone(opened)


if __name__ == "__main__":
    unittest.main()
