"""Exit-reason audit tests — sirf report, qaida nahi badalta."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from paper_trade_bot import exit_reason_audit as audit

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 1, 0, 31, tzinfo=PKT)


def trade(reason, pnl, opened="2026-12-31T22:00:00+05:00",
          exited="2026-12-31T23:00:00+05:00", source="wallet_20"):
    return {"symbol": "AAAUSDT", "source": source, "direction": "long",
            "timeframe_minutes": 5, "entry_session": "shaam_18-24",
            "opened_at_pkt": opened, "exit_at_pkt": exited,
            "outcome": "win" if pnl > 0 else "lose",
            "pnl": pnl, "gross_pnl": pnl + 0.1, "costs": 0.1,
            "exit_reason": reason, "margin": 20.0,
            "margin_return_pct": pnl / 20 * 100, "paper_only": True}


class ExitReasonAuditTests(unittest.TestCase):
    def test_category_mapping(self):
        self.assertEqual(audit.exit_category("stop"), "stop")
        self.assertEqual(audit.exit_category("stop-loss"), "stop")
        self.assertEqual(audit.exit_category("target"), "target")
        self.assertEqual(audit.exit_category("time_stop"), "time_exit")
        self.assertEqual(audit.exit_category(
            "time-stop (4.0 ghantay)"), "time_exit")
        self.assertEqual(audit.exit_category("liquidation"),
                         "liquidation")
        self.assertEqual(audit.exit_category(None, "liquidation"),
                         "liquidation")
        self.assertEqual(audit.exit_category("ajnabi"), "deegar")

    def test_ginti_net_aur_raw(self):
        rows = [trade("stop", -3.0), trade("stop-loss", -1.0),
                trade("target", 2.0), trade("time_stop", 0.5)]
        result = audit.build_audit(rows, now=NOW)
        self.assertEqual(result["kul"]["band"], 4)
        stop = result["exit_category_wise"]["stop"]
        self.assertEqual((stop["band"], stop["lose"]), (2, 2))
        self.assertEqual(stop["net_pnl"], -4.0)
        self.assertEqual(stop["raw_wajah_wise"],
                         {"stop": 1, "stop-loss": 1})
        self.assertEqual(
            result["exit_category_wise"]["target"]["net_pnl"], 2.0)
        self.assertEqual(
            result["exit_category_wise"]["time_exit"]["band"], 1)
        self.assertEqual(
            result["sab_se_zyada_nuqsan_category"]["key"], "stop")
        self.assertTrue(result["paper_only"])

    def test_hold_duration(self):
        rows = [trade("target", 1.0,
                      exited="2026-12-31T22:30:00+05:00"),
                trade("target", 1.0,
                      exited="2027-01-01T00:00:00+05:00")]
        stats = audit.build_audit(rows, now=NOW)[
            "exit_category_wise"]["target"]
        self.assertEqual(stats["ausat_hold_minutes"], 75.0)
        self.assertEqual(stats["median_hold_minutes"], 75.0)
        self.assertEqual(stats["kam_hold_minutes"], 30.0)
        self.assertEqual(stats["zyada_hold_minutes"], 120.0)

    def test_source_breakdown(self):
        rows = [trade("stop", -1.0, source="wallet_20"),
                trade("target", 2.0, source="danger_skills")]
        result = audit.build_audit(rows, now=NOW)
        self.assertEqual(result["source_category_wise"]["wallet_20"]
                         ["stop"]["band"], 1)
        self.assertEqual(result["source_category_wise"]["danger_skills"]
                         ["target"]["net_pnl"], 2.0)

    def test_khaali_data(self):
        result = audit.build_audit([], now=NOW)
        self.assertEqual(result["kul"]["band"], 0)
        self.assertIsNone(result["sab_se_zyada_nuqsan_category"])
        self.assertIn("sirf report", audit.report_lines(result)[0])

    def test_snapshot_atomic_aur_fail_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "exit-reason-audit.json"
            with mock.patch.dict(os.environ, {
                    "PAPER_EXIT_REASON_SNAPSHOT": str(target)}):
                result = audit.write_snapshot(now=NOW)
                self.assertTrue(target.exists())
                saved = json.loads(target.read_text())
                self.assertEqual(saved["kul"]["band"],
                                 result["kul"]["band"])
                self.assertTrue(saved["paper_only"])


if __name__ == "__main__":
    unittest.main()
