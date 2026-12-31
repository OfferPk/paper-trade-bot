"""Slippage diary tests — sirf report, qaida nahi badalta."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from paper_trade_bot import slippage_diary as sd

PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 31, 19, 35, tzinfo=PKT)


class SlippageDiaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.events = Path(self.tmp.name) / "events.jsonl"
        self.snapshot = Path(self.tmp.name) / "slippage-diary.json"
        env = {"PAPER_SLIPPAGE_DIARY_EVENTS": str(self.events),
               "PAPER_SLIPPAGE_DIARY_SNAPSHOT": str(self.snapshot)}
        self.env = mock.patch.dict(os.environ, env)
        self.env.start()
        os.environ.pop("PAPER_SLIPPAGE_DIARY_OFF", None)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_long_adverse_short_adverse(self):
        long_event = sd.build_event(
            "cohort_15m", "BTCUSDT", "long", 15, 100.0, 101.0,
            candle_close_at=NOW - timedelta(seconds=60),
            live_at=NOW, stop_distance=2.0, now=NOW)
        self.assertEqual(long_event["halat"], "adverse")
        self.assertEqual(long_event["adverse_bps"], 100.0)
        self.assertEqual(long_event["edge_khaya_r"], 0.5)
        self.assertEqual(long_event["delay_bucket"], "on_time")
        short_event = sd.build_event(
            "scalp_5m", "ETHUSDT", "short", 5, 100.0, 99.0,
            candle_close_at=NOW - timedelta(seconds=300),
            live_at=NOW, now=NOW)
        self.assertEqual(short_event["halat"], "adverse")
        self.assertEqual(short_event["adverse_bps"], 100.0)
        self.assertEqual(short_event["delay_bucket"], "delayed")
        favourable = sd.build_event(
            "dream", "SOLUSDT", "long", 60, 100.0, 99.5, now=NOW)
        self.assertEqual(favourable["halat"], "favourable")
        self.assertLess(favourable["adverse_bps"], 0)

    def test_dedupe_aur_ginti(self):
        args = ("cohort_15m", "BTCUSDT", "long", 15, 100.0, 100.5)
        kwargs = dict(candle_close_at=NOW - timedelta(seconds=30),
                      live_at=NOW, now=NOW)
        self.assertIsNotNone(sd.record(*args, **kwargs))
        self.assertIsNone(sd.record(*args, **kwargs))  # duplicate
        sd.record("scalp_5m", "ETHUSDT", "short", 5, 50.0, 49.75,
                  candle_close_at=NOW - timedelta(seconds=200),
                  live_at=NOW, now=NOW)
        diary = sd.build_diary(now=NOW)
        self.assertEqual(diary["is_ghantay"]["signal"], 2)
        self.assertEqual(diary["is_ghantay"]["adverse"], 2)
        self.assertEqual(
            diary["is_ghantay"]["delayed_120s_se_zyada"], 1)
        self.assertEqual(diary["source_wise_24h"]["cohort_15m"]["signal"], 1)
        self.assertTrue(diary["paper_only"])

    def test_kharab_qeemat_andaza_nahi(self):
        self.assertIsNone(sd.build_event(
            "x", "BTCUSDT", "long", 15, 0, 100, now=NOW))
        self.assertIsNone(sd.record(
            "x", "BTCUSDT", "long", 15, "kharab", 100, now=NOW))
        self.assertEqual(sd.read_events(), [])

    def test_record_fail_scan_nahi_rokta(self):
        blocker = Path(self.tmp.name) / "blocker"
        blocker.write_text("x")
        result = sd.record(
            "cohort_15m", "BTCUSDT", "long", 15, 100.0, 101.0,
            now=NOW, path=blocker / "events.jsonl")
        self.assertIsNone(result)  # exception nahi aani

    def test_snapshot_aur_report(self):
        sd.record("danger_liquidity_sweep_divergence", "AEROUSDT",
                  "long", 60, 0.38, 0.381,
                  candle_close_at=NOW - timedelta(seconds=90),
                  live_at=NOW, stop_distance=0.01, now=NOW)
        diary = sd.write_snapshot(now=NOW)
        saved = json.loads(self.snapshot.read_text(encoding="utf-8"))
        self.assertEqual(saved["kul"]["signal"], 1)
        self.assertEqual(diary["aakhri_signal"][0]["symbol"], "AEROUSDT")
        lines = sd.report_lines(diary)
        self.assertIn("Slippage diary", lines[0])
        self.assertIn("signal 1", lines[1])

    def test_kharab_satar_skip(self):
        self.events.write_text(
            "yeh json nahi\n"
            + json.dumps(sd.build_event(
                "cohort_30m", "BTCUSDT", "long", 30, 100, 100.1,
                now=NOW)) + "\n", encoding="utf-8")
        self.assertEqual(len(sd.read_events()), 1)


if __name__ == "__main__":
    unittest.main()
