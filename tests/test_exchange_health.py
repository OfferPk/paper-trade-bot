"""Exchange health scoreboard tests — sirf jaanch, qaida nahi badalta."""
import json
import os
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from paper_trade_bot import exchange_health as eh

PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 31, 16, 30, tzinfo=PKT)


class ExchangeHealthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.events = Path(self.tmp.name) / "events.jsonl"
        self.snapshot = Path(self.tmp.name) / "exchange-health.json"
        env = {"PAPER_EXCHANGE_HEALTH_EVENTS": str(self.events),
               "PAPER_EXCHANGE_HEALTH_SNAPSHOT": str(self.snapshot)}
        self.env = mock.patch.dict(os.environ, env)
        self.env.start()
        os.environ.pop("PAPER_EXCHANGE_HEALTH_OFF", None)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_ghantay_war_ginti(self):
        eh.record("mexc", "klines", "ok", 100, "BTCUSDT", now=NOW)
        eh.record("mexc", "klines", "timeout", 20000, "ETHUSDT", now=NOW)
        eh.record("binance", "klines", "http_error", 50, "HTTP 400",
                  now=NOW)
        eh.record("okx", "live_price", "data_fail", 30, "kharab", now=NOW)
        eh.record("mexc", "klines", "ok", 90, "SOLUSDT",
                  now=NOW - timedelta(hours=2))
        board = eh.build_scoreboard(now=NOW)
        mexc = board["is_ghantay"]["mexc"]
        self.assertEqual((mexc["koshish"], mexc["ok"], mexc["timeout"]),
                         (2, 1, 1))
        self.assertEqual(mexc["kamyabi_pct"], 50.0)
        self.assertEqual(mexc["health"], "kharab")
        self.assertEqual(board["is_ghantay"]["binance"]["http_error"], 1)
        self.assertEqual(board["is_ghantay"]["okx"]["data_fail"], 1)
        self.assertEqual(board["pichlay_24_ghantay"]["mexc"]["koshish"], 3)
        self.assertEqual(len(board["history_ghantay_war"]), 2)
        self.assertTrue(board["paper_only"])

    def test_classify_error(self):
        self.assertEqual(eh.classify_error(TimeoutError("timed out")),
                         "timeout")
        self.assertEqual(
            eh.classify_error(urllib.error.HTTPError(
                "https://x", 451, "geo", None, None)), "http_error")
        self.assertEqual(
            eh.classify_error(urllib.error.URLError("refused")),
            "network")
        self.assertEqual(eh.classify_error(ValueError("kharab data")),
                         "data_fail")

    def test_record_fail_scan_nahi_rokta(self):
        # Directory ki jagah file rakh do: record khamoshi se fail ho.
        blocker = Path(self.tmp.name) / "blocker"
        blocker.write_text("x")
        eh.record("mexc", "klines", "ok", 1, "",
                  path=blocker / "events.jsonl")  # exception nahi aani
        eh.record("unknown-exchange", "klines", "ok", 1, "", now=NOW)
        self.assertEqual(eh.read_events(), [])

    def test_snapshot_atomic_aur_report(self):
        eh.record("mexc", "universe", "ok", 200, "", now=NOW)
        board = eh.write_snapshot(now=NOW)
        saved = json.loads(self.snapshot.read_text(encoding="utf-8"))
        self.assertEqual(saved["is_ghantay"]["mexc"]["ok"], 1)
        lines = eh.report_lines(board)
        self.assertEqual(len(lines), 4)
        self.assertIn("mexc", lines[1])
        self.assertIn("timeout 0", lines[1])

    def test_kharab_satar_skip(self):
        eh.record("binance", "klines", "ok", 10, "", now=NOW)
        with self.events.open("a", encoding="utf-8") as fh:
            fh.write("ye json nahi hai\n")
        board = eh.build_scoreboard(now=NOW)
        self.assertEqual(board["is_ghantay"]["binance"]["ok"], 1)

    def test_data_fetch_record_karta_hai_sirf_asal_opener_par(self):
        # Fake opener (test) par record nahi hona chahiye taake test
        # asal scoreboard ganda na kare; asal raasta record karta hai
        # is ki jaanch code path se hai, network test mein nahi.
        from paper_trade_bot.data import fetch_exchange_klines
        config = {"exchange": {"mexc_base_url": "https://example.invalid"},
                  "data": {"timeout_seconds": 1}}

        def boom(request, timeout):
            raise TimeoutError("timed out")

        with self.assertRaises(Exception):
            fetch_exchange_klines("mexc", "BTCUSDT", config,
                                  opener=boom, interval="15m")
        self.assertEqual(eh.read_events(), [])


if __name__ == "__main__":
    unittest.main()
