import io
import json
import sys
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from paper_trade_bot.cli import cmd_scan_all
from paper_trade_bot.data import (Candle, DataError, DataSet,
                                  check_fresh_hours,
                                  fetch_exchange_klines,
                                  fetch_klines_with_fallback,
                                  parse_exchange_klines)

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config.json")
                    .read_text(encoding="utf-8"))

# MEXC format: 8 fields. Binance format: 12 fields. Pehlay 6 ek jaisay.
MEXC_ROW = [1798070400000, "47070.74", "48471.48", "46908.21",
            "48447.99", "2170.16413057", 1798156800000, "103757178"]
BINANCE_ROW = [1798070400000, "47070.74", "48471.48", "46908.21",
               "48447.99", "2170.16413057", 1798156799999, "103757178",
               12345, "1000.5", "48400000", "0"]


class FakeResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode()

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def rows(n=40, start_ms=1794614400000):
    out = []
    price = 100.0
    for i in range(n):
        out.append([start_ms + i * 86400000, str(price), str(price + 1),
                    str(price - 1), str(price + 0.5), "1000",
                    start_ms + (i + 1) * 86400000, "100000"])
        price += 0.5
    return out


class TestKlinesParse(unittest.TestCase):
    def test_parse_mexc_row(self):
        candles = parse_exchange_klines([MEXC_ROW], "BTCUSDT", "mexc",
                                        "mexc:test", "2026-12-24T00:00:00Z")
        self.assertEqual(len(candles), 1)
        self.assertEqual(candles[0].close, 48447.99)
        self.assertEqual(candles[0].open_time_ms, 1798070400000)
        self.assertEqual(candles[0].source, "mexc:test")

    def test_parse_binance_row(self):
        candles = parse_exchange_klines([BINANCE_ROW], "BTCUSDT", "binance",
                                        "binance:test", "2026-12-24T00:00:00Z")
        self.assertEqual(candles[0].high, 48471.48)
        self.assertEqual(candles[0].volume, 2170.16413057)

    def test_parse_exchange_error_dict(self):
        with self.assertRaises(DataError):
            parse_exchange_klines({"code": 400, "msg": "bad symbol"},
                                  "XXXUSDT", "mexc", "mexc:test", "t")

    def test_parse_bad_row(self):
        with self.assertRaises(DataError):
            parse_exchange_klines([[123, "x"]], "BTCUSDT", "mexc",
                                  "mexc:test", "t")


class TestExchangeFetch(unittest.TestCase):
    def test_fetch_mexc_mock_no_key(self):
        seen = {}

        def opener(request, timeout):
            seen["url"] = request.full_url
            seen["headers"] = dict(request.header_items())
            return FakeResponse(rows())

        dataset = fetch_exchange_klines("mexc", "BTCUSDT", CONFIG,
                                        min_bars=35, opener=opener)
        self.assertEqual(len(dataset.candles), 40)
        self.assertIn("api.mexc.com/api/v3/klines", seen["url"])
        self.assertIn("symbol=BTCUSDT", seen["url"])
        # Koi API key / auth header nahi gaya.
        self.assertNotIn("Authorization", seen["headers"])
        self.assertTrue(dataset.source.startswith("mexc:"))

    def test_fetch_http_error_clear(self):
        def opener(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 451,
                                         "geo-block", None, None)

        with self.assertRaises(DataError) as ctx:
            fetch_exchange_klines("binance", "BTCUSDT", CONFIG,
                                  opener=opener)
        self.assertIn("451", str(ctx.exception))

    def test_fallback_mexc_fail_binance_ok(self):
        def opener(request, timeout):
            if "mexc" in request.full_url:
                raise urllib.error.URLError("down")
            return FakeResponse(rows())

        dataset = fetch_klines_with_fallback("BTCUSDT", CONFIG,
                                             min_bars=35, opener=opener)
        self.assertTrue(dataset.source.startswith("binance:"))

    def test_both_fail_clear_error(self):
        def opener(request, timeout):
            raise urllib.error.URLError("down")

        with self.assertRaises(DataError) as ctx:
            fetch_klines_with_fallback("BTCUSDT", CONFIG, opener=opener)
        self.assertIn("kisi source se nahi mili", str(ctx.exception))


class TestFreshHours(unittest.TestCase):
    def test_fresh_candle_ok(self):
        now = datetime(2026, 12, 24, 15, 0, tzinfo=timezone.utc)
        candle = Candle(now.date(), "BTCUSDT", 100, 101, 99, 100.5, 10,
                        open_time_ms=int((now - timedelta(hours=15))
                                         .timestamp() * 1000))
        check_fresh_hours([candle], max_age_hours=48, now=now)

    def test_stale_candle_rejected(self):
        now = datetime(2026, 12, 24, 15, 0, tzinfo=timezone.utc)
        candle = Candle(now.date(), "BTCUSDT", 100, 101, 99, 100.5, 10,
                        open_time_ms=int((now - timedelta(hours=72))
                                         .timestamp() * 1000))
        with self.assertRaises(DataError):
            check_fresh_hours([candle], max_age_hours=48, now=now)


class TestScanAll(unittest.TestCase):
    def test_scan_all_watchlist_dry(self):
        import contextlib
        from datetime import date

        from paper_trade_bot.data import DataSet as DS

        def fake_fetch(symbol, config, min_bars=1, exchange=None):
            candles = []
            price = 100.0
            start = date(2026, 11, 1)
            for i in range(60):
                close = price + (0.4 if i % 7 else -0.8)
                candles.append(Candle(
                    start + timedelta(days=i), symbol, price,
                    max(price, close) + 0.5, min(price, close) - 0.5,
                    close, 1000000.0, source="mexc:mock",
                    fetched_at=datetime.now(timezone.utc).isoformat(),
                    open_time_ms=int(datetime(
                        2026, 11, 1, tzinfo=timezone.utc).timestamp() * 1000)
                    + i * 86400000))
                price = close
            return DS(symbol=symbol, candles=candles, source="mexc:mock",
                      fetched_at=candles[-1].fetched_at)

        class Args:
            config = None
            ledger = str(Path(__file__).resolve().parents[1]
                         / "data" / "ledger.json")
            data = None
            symbol = None
            exchange = None
            major_news = False
            market_strong = False
            allow_stale = True
            today = None

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cmd_scan_all(Args(), fetcher=fake_fetch)
        text = out.getvalue()
        self.assertEqual(code, 0)
        for symbol in CONFIG["watchlist"]:
            self.assertIn(symbol, text)
        self.assertIn("Khulasa:", text)
        self.assertIn("band trades 0", text)


if __name__ == "__main__":
    unittest.main()
