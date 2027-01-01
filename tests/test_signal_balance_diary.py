"""Signal balance diary tests — sirf report, qaida nahi badalta."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from paper_trade_bot import signal_balance_diary as diary

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 1, 9, 45, tzinfo=PKT)


def row(symbol, direction, at, source="wallet_20", opened=False):
    return {"symbol": symbol, "direction": direction,
            "at_pkt": at.isoformat(),
            "hour_pkt": at.replace(minute=0).isoformat(),
            "sources": [source], "timeframe_minutes": 5,
            "opened": opened, "passed": None, "paper_only": True}


class SignalBalanceDiaryTests(unittest.TestCase):
    def test_ghanta_aaj_24h_kul_ginti(self):
        rows = [
            row("BTCUSDT", "long", NOW - timedelta(minutes=10), opened=True),
            row("ETHUSDT", "short", NOW - timedelta(minutes=20)),
            row("SOLUSDT", "long", NOW - timedelta(hours=2)),
            row("XRPUSDT", "maloom_nahi", NOW - timedelta(days=2)),
        ]
        result = diary.build_diary(rows, now=NOW)
        self.assertEqual(result["is_ghantay"]["long"], 1)
        self.assertEqual(result["is_ghantay"]["short"], 1)
        self.assertEqual(result["aaj"]["kul_signal"], 3)
        self.assertEqual(result["pichlay_24_ghantay"]["long"], 2)
        self.assertEqual(result["kul"]["maloom_nahi"], 1)
        self.assertEqual(result["kul"]["khulay_signal"], 1)
        self.assertEqual(len(result["ghanta_wise_pichlay_48"]), 48)
        self.assertTrue(result["paper_only"])

    def test_wallet_leverage_duplicate_ek_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            signal = {"at": NOW.isoformat(), "symbol": "BTCUSDT",
                      "direction": "short", "opened": False,
                      "candle_open_time_ms": 1799000000000}
            (root / "data" / "wallet_20.json").write_text(json.dumps(
                {"signal_log": [signal]}))
            lev = dict(signal)
            lev.pop("direction")
            lev.update({"passed": True, "opened_sleeves": []})
            (root / "data" / "leverage_experiment.json").write_text(
                json.dumps({"signal_log": [lev]}))
            rows, quality = diary.collect_signals(root)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["direction"], "short")
            self.assertEqual(rows[0]["sources"],
                             ["wallet_20", "leverage"])
            self.assertEqual(quality["duplicate_chhoray"], 1)

    def test_direction_andaza_nahi(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data" / "sympathy.json").write_text(json.dumps({
                "scan_log": [{"at": NOW.isoformat(),
                              "timeframe_minutes": 60,
                              "decisions": [{"symbol": "CRVUSDT",
                                             "approved": False}]}]}))
            rows, _ = diary.collect_signals(root)
            self.assertEqual(rows[0]["direction"], "maloom_nahi")

    def test_balance_label_sample_hadd(self):
        rows = [row(f"C{i}USDT", "long", NOW - timedelta(days=1))
                for i in range(20)]
        result = diary.build_diary(rows, now=NOW)
        self.assertEqual(result["kul"]["balance_label"],
                         "long_zyada_ishara")
        self.assertEqual(result["saboot_halat"], "balance_ishara")
        small = diary.build_diary(rows[:3], now=NOW)
        self.assertEqual(small["kul"]["balance_label"], "kam_sample")

    def test_snapshot_aur_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "signal-balance-diary.json"
            with mock.patch.dict(
                    os.environ,
                    {"PAPER_SIGNAL_BALANCE_SNAPSHOT": str(snapshot)}):
                result = diary.write_snapshot(now=NOW)
                saved = json.loads(snapshot.read_text(encoding="utf-8"))
            self.assertTrue(saved["paper_only"])
            self.assertIn("ghanta_wise_pichlay_48", saved)
            lines = diary.report_lines(diary.build_diary(
                [row("BTCUSDT", "long", NOW)], now=NOW))
            self.assertIn("Long/short signal balance diary", lines[0])
            self.assertIn("is ghantay: kul 1 long 1 short 0",
                          "\n".join(lines))
            self.assertEqual(result["warning"].split(".")[0],
                             "Sirf report hai, trade qaida nahi badalta")

    def test_kharab_record_chhoray(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data" / "wallet_20.json").write_text(json.dumps({
                "signal_log": [{"symbol": "", "at": NOW.isoformat()},
                               {"symbol": "BTCUSDT", "at": "kharab"}]}))
            rows, quality = diary.collect_signals(root)
            self.assertEqual(rows, [])
            self.assertEqual(quality["kharab_record"], 2)


if __name__ == "__main__":
    unittest.main()
