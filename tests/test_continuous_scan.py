"""Chief hukm 2026-12-31: lagatar scan, duplicate kabhi nahi."""
import fcntl
import http.client
import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.continuous_scan import due_jobs, next_due
from paper_trade_bot.data import fetch_klines_with_fallback
from paper_trade_bot.scan_guard import (DuplicateScanSlot,
                                        ScanAlreadyRunning, execute_guard,
                                        slot_key)

PKT = timezone(timedelta(hours=5))


def at(hour, minute, second=0):
    return datetime(2026, 12, 31, hour, minute, second, tzinfo=PKT)


class ContinuousScanTest(unittest.TestCase):
    def test_slot_keys(self):
        self.assertEqual(slot_key("scalp-scan", at(16, 7, 30)),
                         "scalp-scan:2026-12-31T16:05:00+05:00")
        self.assertEqual(slot_key("cohort-scan", at(16, 31, 5)),
                         "cohort-scan:2026-12-31T16:30:00+05:00")
        self.assertIsNone(slot_key("report", at(16, 31)))

    def test_due_jobs_cohort_window(self):
        self.assertEqual([c for c, _ in due_jobs(at(16, 1, 5))],
                         ["cohort-scan", "scalp-scan"])
        # 120 second hadd ke baad cohort nahi, sirf scalp.
        self.assertEqual([c for c, _ in due_jobs(at(16, 3, 0))],
                         ["scalp-scan"])
        self.assertEqual([c for c, _ in due_jobs(at(16, 31, 30))],
                         ["cohort-scan", "scalp-scan"])
        self.assertEqual(due_jobs(at(16, 4, 59)), [])

    def test_next_due(self):
        self.assertEqual(next_due(at(15, 59, 0)), at(16, 0, 5))
        self.assertEqual(next_due(at(16, 0, 10)), at(16, 1, 0))
        self.assertEqual(next_due(at(16, 1, 10)), at(16, 5, 5))

    def test_duplicate_slot_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with execute_guard("scalp-scan", root, now=at(16, 5, 10)):
                pass
            with self.assertRaises(DuplicateScanSlot):
                with execute_guard("scalp-scan", root, now=at(16, 9, 59)):
                    pass
            # Agla slot aam tartib se chalega.
            with execute_guard("scalp-scan", root, now=at(16, 10, 5)):
                pass

    def test_incomplete_read_fallback_crash_nahi(self):
        rows = [[1700000000000 + i * 60000, "100", "101", "99",
                 "100.5", "10", 1700000060000 + i * 60000]
                for i in range(3)]

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def opener(request, timeout):
            if "mexc" in request.full_url:
                raise http.client.IncompleteRead(b"", 10)
            return Resp(json.dumps(rows).encode())

        config = {"exchange": {
            "primary": "mexc", "fallback": "binance", "sources": [],
            "mexc_base_url": "https://mexc.example",
            "binance_base_url": "https://binance.example"},
            "data": {"timeout_seconds": 5}}
        ds = fetch_klines_with_fallback(
            "BTCUSDT", config, min_bars=1, opener=opener,
            interval="1m", limit=3)
        self.assertIn("binance:", ds.source)
        self.assertTrue(ds.candles)

    def test_lock_busy_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            lock = (root / "data" / ".scan-execute.lock").open("a+")
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                with self.assertRaises(ScanAlreadyRunning):
                    with execute_guard("cohort-scan", root,
                                       now=at(16, 1, 5)):
                        pass
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
                lock.close()


if __name__ == "__main__":
    unittest.main()
