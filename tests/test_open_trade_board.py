"""Open-trade board tests — sirf report, qaida nahi badalta."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from paper_trade_bot import open_trade_board as board

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 1, 1, 15, tzinfo=PKT)


def row(symbol="XRPUSDT", direction="short", entry=0.7437,
        stop=0.753803, target=0.718443, opened="2026-12-31T21:01:08+05:00",
        source="danger_skills", hold_hours=48):
    return board.normalize_open(
        {"symbol": symbol, "direction": direction, "timeframe_minutes": 60,
         "skill": "falling_market_short", "entry": entry, "stop": stop,
         "target": target, "margin": 20.0, "leverage": 5.0,
         "hold_hours": hold_hours, "opened_at_pkt": opened}, source)


def fetcher(price):
    return lambda symbol: {"symbol": symbol, "price": price,
                           "source": "mexc:test",
                           "fetched_at_pkt": NOW.isoformat()}


class OpenTradeBoardTests(unittest.TestCase):
    def test_short_umar_faasla_r(self):
        result = board.build_board([row()], now=NOW, fetcher=fetcher(0.74))
        trade = result["khuli_trades"][0]
        self.assertEqual(result["kul_khuli"], 1)
        self.assertAlmostEqual(trade["umar_ghantay"], 4.23, places=2)
        self.assertGreater(trade["harkat_pct"], 0)  # short, qeemat neechay
        self.assertGreater(trade["unrealized_r"], 0)
        self.assertGreater(trade["stop_se_faasla_r"], 1.0)
        self.assertLess(trade["target_se_faasla_r"],
                        trade["stop_se_faasla_r"] + 2)
        self.assertEqual(trade["khatra_label"], "darmiyan")
        self.assertGreater(trade["bacha_minutes"], 0)
        self.assertTrue(result["paper_only"])
        line = board.report_lines(result)[2]
        self.assertIn("XRPUSDT short 60m", line)
        self.assertIn("stop se", line)
        self.assertIn("target se", line)

    def test_long_stop_qareeb_aur_paar(self):
        long_row = row("AAAUSDT", "long", 100.0, 98.0, 105.0)
        near = board.build_board([long_row], now=NOW,
                                 fetcher=fetcher(98.4))
        self.assertEqual(near["khuli_trades"][0]["khatra_label"],
                         "stop_qareeb")
        paar = board.build_board([long_row], now=NOW,
                                 fetcher=fetcher(97.0))
        self.assertEqual(paar["khuli_trades"][0]["khatra_label"],
                         "stop_paar_exit_jaanch_pending")
        target = board.build_board([long_row], now=NOW,
                                   fetcher=fetcher(106.0))
        self.assertEqual(target["khuli_trades"][0]["khatra_label"],
                         "target_paar_exit_jaanch_pending")
        self.assertGreater(
            target["khuli_trades"][0]["target_taraf_progress_pct"], 100)

    def test_live_fail_data_gap_andaza_nahi(self):
        def boom(symbol):
            raise RuntimeError("timeout")
        result = board.build_board([row()], now=NOW, fetcher=boom)
        trade = result["khuli_trades"][0]
        self.assertEqual(trade["live_halat"], "data_gap")
        self.assertIsNone(trade["live_price"])
        self.assertIsNone(trade["unrealized_r"])
        self.assertEqual(result["data_gap_wali"], 1)
        self.assertIn("data_gap", board.trade_line(trade))

    def test_collect_mirror_aur_kharab(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "docs" / "library").mkdir(parents=True)
            danger = {"open_trade": {
                "symbol": "XRPUSDT", "direction": "short",
                "entry": 0.7437, "stop": 0.753803, "target": 0.718443,
                "opened_at_pkt": "2026-12-31T21:01:08+05:00"}}
            (root / "data" / "danger_skills.json").write_text(
                json.dumps(danger))
            (root / "data" / "wallet_20.json").write_text(json.dumps(
                {"open_trade": {"symbol": "BADUSDT"}}))
            (root / "data" / "daily_target.json").write_text(json.dumps(
                {"days": {"2027-01-01": {"open_trade": danger["open_trade"]}}}))
            (root / "docs" / "library" / "portfolio.json").write_text(
                json.dumps({"open_trade": danger["open_trade"]}))
            rows, quality = board.collect_open(root)
            self.assertEqual(len(rows), 1)
            self.assertEqual(quality["mirror_duplicate_chhoray"], 2)
            self.assertEqual(quality["kharab_record"], 1)

    def test_khuli_koi_nahi(self):
        result = board.build_board([], now=NOW, fetcher=fetcher(1.0))
        self.assertEqual(result["kul_khuli"], 0)
        self.assertIn("khuli trade koi nahi",
                      board.report_lines(result)[2])

    def test_snapshot_atomic_env_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "board.json"
            with mock.patch.dict(os.environ,
                                 {"PAPER_OPEN_TRADE_SNAPSHOT": str(target)}):
                result = board.write_snapshot(
                    now=NOW, root=Path(tmp), fetcher=fetcher(0.74))
            self.assertTrue(target.exists())
            saved = json.loads(target.read_text())
            self.assertEqual(saved["kul_khuli"], result["kul_khuli"])
            self.assertTrue(saved["paper_only"])


if __name__ == "__main__":
    unittest.main()
