"""Session diary tests — sirf report, qaida nahi badalta."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from paper_trade_bot import session_diary as diary

PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 31, 22, 40, tzinfo=PKT)


def trade(hour, pnl, outcome=None, symbol="BTCUSDT", direction="long"):
    opened = datetime(2026, 12, 31, hour, 15, tzinfo=PKT)
    return {
        "symbol": symbol, "direction": direction, "timeframe_minutes": 15,
        "opened_at": opened.isoformat(),
        "exit_at": (opened + timedelta(hours=2)).isoformat(),
        "pnl": pnl, "gross_pnl": pnl + 0.1, "costs": 0.1,
        "outcome": outcome or ("win" if pnl > 0 else "lose"),
        "exit_reason": "target" if pnl > 0 else "stop",
    }


class SessionDiaryTests(unittest.TestCase):
    def test_session_boundaries_pkt(self):
        self.assertEqual(diary.session_key("2026-12-31T00:00:00+05:00"),
                         "raat_00-06")
        self.assertEqual(diary.session_key("2026-12-31T05:59:00+05:00"),
                         "raat_00-06")
        self.assertEqual(diary.session_key("2026-12-31T06:00:00+05:00"),
                         "subha_06-12")
        self.assertEqual(diary.session_key("2026-12-31T12:00:00+05:00"),
                         "din_12-18")
        self.assertEqual(diary.session_key("2026-12-31T18:00:00+05:00"),
                         "shaam_18-24")
        # UTC 19:30 = PKT agli raat 00:30.
        self.assertEqual(diary.session_key("2026-12-31T19:30:00+00:00"),
                         "raat_00-06")
        self.assertIsNone(diary.session_key("kharab"))

    def test_ginti_expectancy_pf_aur_hissa(self):
        rows = [diary.normalize_trade(t, "cohort_15m") for t in (
            trade(2, -2.0), trade(3, -1.0), trade(8, 3.0),
            trade(14, 1.0), trade(20, -0.5, direction="short"))]
        result = diary.build_diary(rows, now=NOW)
        self.assertEqual(result["kul"]["band"], 5)
        self.assertEqual(result["kul"]["win"], 2)
        self.assertEqual(result["kul"]["lose"], 3)
        raat = result["entry_session_wise"]["raat_00-06"]
        self.assertEqual(raat["band"], 2)
        self.assertEqual(raat["net_pnl"], -3.0)
        self.assertEqual(raat["expectancy"], -1.5)
        self.assertEqual(raat["kul_nuqsan_ka_hissa_pct"], 85.7)
        self.assertEqual(result["sab_se_zyada_nuqsan_session"]["key"],
                         "raat_00-06")
        self.assertEqual(result["saboot_halat"],
                         "abhi_sample_kam_saboot_nahi")
        self.assertEqual(result["direction_wise"]["short"]["band"], 1)
        self.assertEqual(result["ghanta_wise_entry"]["2"]["band"], 1)
        self.assertTrue(result["paper_only"])

    def test_mirror_duplicate_kul_mein_nahi(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "docs" / "library").mkdir(parents=True)
            (root / "data" / "cohorts.json").write_text(json.dumps({
                "cohorts": {"15m": {"closed_trades": [trade(20, 1.0)]}}}))
            (root / "data" / "daily_target.json").write_text(json.dumps({
                "days": {"2026-12-31": {"closed_trades": [trade(20, 2.0)]}}}))
            (root / "docs" / "library" / "portfolio.json").write_text(
                json.dumps({"closed_trades": [trade(20, 1.0)]}))
            rows, quality = diary.collect_trades(root)
            self.assertEqual(len(rows), 1)
            self.assertEqual(quality["mirror_duplicate_chhoray"], 2)
            self.assertEqual(rows[0]["source"], "cohort_15m")

    def test_kharab_record_andaza_nahi(self):
        self.assertIsNone(diary.normalize_trade(
            {"symbol": "BTCUSDT", "pnl": "kharab",
             "opened_at": NOW.isoformat()}, "x"))
        self.assertIsNone(diary.normalize_trade(
            {"symbol": "BTCUSDT", "pnl": 1.0}, "x"))

    def test_snapshot_aur_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "session-diary.json"
            rows = [diary.normalize_trade(trade(21, -1.25), "danger_skills")]
            with mock.patch.dict(
                    os.environ,
                    {"PAPER_SESSION_DIARY_SNAPSHOT": str(snapshot)}):
                result = diary.write_snapshot(now=NOW)
                # write_snapshot asal ledgers parhta hai; snapshot banna
                # aur report shakal asal jaanch hai.
                saved = json.loads(snapshot.read_text(encoding="utf-8"))
            self.assertTrue(saved["paper_only"])
            self.assertIn("entry_session_wise", saved)
            lines = diary.report_lines(diary.build_diary(rows, now=NOW))
            self.assertIn("Session/time-of-day diary", lines[0])
            self.assertIn("Shaam 18-24 PKT: band 1", "\n".join(lines))
            self.assertIn("mirror duplicate", lines[-1])
            self.assertEqual(result["warning"].split(".")[0],
                             "Sirf report hai, trade qaida nahi badalta")

    def test_behtar_sample_saboot_label(self):
        rows = [diary.normalize_trade(
            trade(hour, -1.0 if hour == 2 else 0.1,
                  symbol=f"C{hour}-{i}USDT"), "wallet_20")
            for hour in (2, 8, 14, 20) for i in range(20)]
        result = diary.build_diary(rows, now=NOW)
        self.assertEqual(
            result["entry_session_wise"]["raat_00-06"]["sample_halat"],
            "behtar_sample")
        self.assertEqual(result["saboot_halat"],
                         "khaas_waqt_saboot_ke_qareeb")


if __name__ == "__main__":
    unittest.main()
