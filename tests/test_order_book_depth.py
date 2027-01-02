import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.data import (
    DataError, fetch_order_book_depth, parse_order_book_depth)
from paper_trade_bot.order_book_depth import (
    build_report, capture, depth_bucket, read_events, report_lines,
    write_snapshot)

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 2, 12, 1, tzinfo=PKT)
CONFIG = {"exchange": {"mexc_base_url": "https://api.mexc.com",
                       "binance_base_url": "https://data-api.binance.vision"},
          "data": {"timeout_seconds": 20}}
BOOK = {"bids": [["100", "2"], ["99", "3"]],
        "asks": [["101", "1"], ["102", "4"]]}


def metrics(min_side=250.0):
    return {"symbol": "BTCUSDT", "exchange": "mexc",
            "best_bid": 100.0, "best_ask": 101.0,
            "bid_ask_spread_bps": 99.5,
            "bid_depth_notional_usdt": min_side,
            "ask_depth_notional_usdt": min_side * 2,
            "total_depth_notional_usdt": min_side * 3,
            "min_side_depth_notional_usdt": min_side,
            "depth_imbalance": -0.33, "latency_ms": 12.0}


class OrderBookDepthTests(unittest.TestCase):
    def test_parse_depth_metrics(self):
        m = parse_order_book_depth(BOOK, "BTCUSDT")
        self.assertEqual(m["best_bid"], 100.0)
        self.assertEqual(m["best_ask"], 101.0)
        self.assertEqual(m["bid_depth_notional_usdt"], 497.0)
        self.assertEqual(m["ask_depth_notional_usdt"], 509.0)
        self.assertAlmostEqual(m["bid_ask_spread_bps"], 99.5025, places=3)
        with self.assertRaises(DataError):
            parse_order_book_depth(
                {"bids": [["101", "1"]], "asks": [["100", "1"]]},
                "BTCUSDT")
        with self.assertRaises(DataError):
            parse_order_book_depth({"bids": [], "asks": []}, "BTCUSDT")

    def test_fetch_one_call_short_timeout(self):
        seen = {}

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def opener(request, timeout):
            seen["url"] = request.full_url
            seen["timeout"] = timeout
            return Resp(json.dumps(BOOK).encode())

        m = fetch_order_book_depth("BTCUSDT", CONFIG, opener=opener)
        self.assertIn("/api/v3/depth?symbol=BTCUSDT&limit=20",
                      seen["url"])
        self.assertEqual(seen["timeout"], 2.0)
        self.assertEqual(m["exchange"], "mexc")
        self.assertIn("latency_ms", m)

    def test_capture_dedupe_and_bucket(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ev = capture("BTCUSDT", CONFIG, source="cohort_30m",
                         direction="long", timeframe_minutes=30,
                         entry=100.0, candle_open_time_ms=123,
                         notional=500.0, now=NOW, root=root,
                         fetcher=lambda s, c: metrics(250.0))
            self.assertEqual(ev["status"], "ok")
            self.assertEqual(ev["depth_coverage_x"], 0.5)
            self.assertEqual(ev["bucket"], "patli")
            again = capture("BTCUSDT", CONFIG, source="cohort_30m",
                            direction="long", timeframe_minutes=30,
                            entry=100.0, candle_open_time_ms=123,
                            notional=500.0, now=NOW, root=root,
                            fetcher=lambda s, c: metrics(250.0))
            self.assertTrue(again.get("duplicate_skip"))
            rows, kharab = read_events(root)
            self.assertEqual((len(rows), kharab), (1, 0))
            self.assertEqual(depth_bucket(5.0), "darmiyan")
            self.assertEqual(depth_bucket(10.0), "moti")
            self.assertEqual(depth_bucket(None), "maloom_nahi")

    def test_capture_fail_never_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            def boom(symbol, config):
                raise RuntimeError("timeout")

            ev = capture("BTCUSDT", CONFIG, source="scalp_5m",
                         direction="short", timeframe_minutes=5,
                         entry=100.0, now=NOW, root=Path(tmp),
                         fetcher=boom)
            self.assertEqual(ev["status"], "fail")
            self.assertEqual(ev["bucket"], "maloom_nahi")
            self.assertIn("timeout", ev["error"])

    def test_report_joins_closed_net(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "docs" / "library").mkdir(parents=True)
            patli = capture("BTCUSDT", CONFIG, source="cohort_30m",
                            direction="long", timeframe_minutes=30,
                            entry=100.0, candle_open_time_ms=1,
                            notional=500.0, now=NOW, root=root,
                            fetcher=lambda s, c: metrics(250.0))
            moti = capture("ETHUSDT", CONFIG, source="cohort_30m",
                           direction="long", timeframe_minutes=30,
                           entry=50.0, candle_open_time_ms=2,
                           notional=500.0, now=NOW, root=root,
                           fetcher=lambda s, c: metrics(6000.0))

            def trade(symbol, pnl, depth):
                return {"symbol": symbol, "direction": "long",
                        "entry": 100.0, "stop": 99.0, "target": 102.0,
                        "pnl": pnl, "gross_pnl": pnl + 0.14,
                        "costs": 0.14, "margin": 100.0,
                        "notional": 500.0,
                        "outcome": "win" if pnl > 0 else "lose",
                        "opened_at": NOW.isoformat(),
                        "order_book_depth": depth}

            (root / "data" / "cohorts.json").write_text(json.dumps(
                {"cohorts": {"30m": {
                    "closed_trades": [trade("BTCUSDT", -1.0, patli),
                                      trade("ETHUSDT", 3.0, moti),
                                      trade("SOLUSDT", 1.0, None)],
                    "open_trade": None}}}))
            report = build_report(root, now=NOW)
            self.assertEqual(report["capture"]["ok"], 2)
            band = report["band_natija"]
            self.assertEqual(band["depth_juri_band"], 2)
            self.assertEqual(band["buckets"]["patli"]["net_pnl"], -1.0)
            self.assertEqual(band["buckets"]["moti"]["net_pnl"], 3.0)
            self.assertEqual(
                band["buckets"]["maloom_nahi"]["band_trade"], 1)
            self.assertEqual(band["halat"], "sample_chhota_saboot_nahi")
            self.assertTrue(any("Order-book depth" in x
                                for x in report_lines(report)))
            write_snapshot(now=NOW, root=root)
            self.assertTrue((root / "docs" / "library"
                             / "order-book-depth.json").exists())

    def test_cli_command_registered(self):
        from paper_trade_bot.cli import build_parser
        args = build_parser().parse_args(["order-book-depth"])
        self.assertEqual(args.command, "order-book-depth")


if __name__ == "__main__":
    unittest.main()
