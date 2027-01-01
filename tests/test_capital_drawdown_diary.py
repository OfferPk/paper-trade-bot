"""Capital drawdown diary tests — sirf report, qaida nahi."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.capital_drawdown_diary import (
    build_diary, report_lines, write_snapshot)

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 1, 14, 10, tzinfo=PKT)


def trade(pnl, day, symbol="AAAUSDT"):
    return {
        "symbol": symbol,
        "outcome": "win" if pnl > 0 else "lose" if pnl < 0
        else "breakeven",
        "pnl": pnl, "gross_pnl": pnl + 0.1, "costs": 0.1,
        "exit_at": f"2026-12-{day:02d}T10:00:00+05:00",
    }


def portfolio(trades):
    return {
        "start_balance": 1000.0, "balance": 1000.0,
        "started_at_pkt": "2026-12-30T14:21:00+05:00",
        "open_trade": {"symbol": "XRPUSDT", "direction": "short"},
        "closed_trades": trades,
    }


class CapitalDrawdownDiaryTests(unittest.TestCase):
    def test_peak_to_trough_girawat(self):
        # 1000 -> 1010 -> 1004 -> 1001 -> 1012: max dd 9 (0.891%)
        diary = build_diary(portfolio([
            trade(10, 30), trade(-6, 30), trade(-3, 31),
            trade(11, 31)]), {}, now=NOW)
        p = diary["portfolio_1000"]
        self.assertEqual(p["sab_se_bari_girawat"], 9.0)
        self.assertAlmostEqual(p["sab_se_bari_girawat_pct"], 0.8911,
                               places=3)
        self.assertEqual(p["girawat_peak_equity"], 1010.0)
        self.assertEqual(p["girawat_trough_equity"], 1001.0)
        self.assertEqual(p["abhi_equity"], 1012.0)
        self.assertEqual(p["abhi_peak_se_girawat"], 0.0)
        self.assertFalse(p["underwater_hai"])
        self.assertEqual(p["net_pnl"], 12.0)
        self.assertEqual(p["expectancy"], 3.0)
        self.assertEqual(p["sab_se_lambi_haar_lari"], 2)

    def test_underwater_recovery_darkaar(self):
        diary = build_diary(portfolio([
            trade(20, 30), trade(-30, 31)]), {}, now=NOW)
        p = diary["portfolio_1000"]
        self.assertEqual(p["abhi_equity"], 990.0)
        self.assertEqual(p["abhi_peak_se_girawat"], 30.0)
        self.assertTrue(p["underwater_hai"])
        self.assertAlmostEqual(
            p["wapas_peak_recovery_pct_darkaar"], 3.0303, places=3)

    def test_roz_log(self):
        diary = build_diary(portfolio([
            trade(5, 30), trade(-8, 30), trade(2, 31)]), {},
            now=NOW)
        roz = diary["portfolio_1000"]["roz_log"]
        self.assertEqual(len(roz), 2)
        self.assertEqual(roz[0]["tareekh_pkt"], "2026-12-30")
        self.assertEqual(roz[0]["din_net"], -3.0)
        self.assertEqual(roz[0]["din_aakhir_equity"], 997.0)
        self.assertEqual(roz[0]["us_din_tak_sab_bari_girawat"], 8.0)
        self.assertEqual(roz[1]["din_net"], 2.0)

    def test_cohort_alag_aur_majmooi(self):
        cohorts = {
            "rotation_anchor_pkt": "2026-12-27T13:00:00+05:00",
            "cohorts": {
                "15m": {"closed_trades": [trade(4, 29),
                                          trade(-1, 30)]},
                "30m": {"closed_trades": []},
                "60m": {"closed_trades": [trade(-2, 31)]},
            },
        }
        diary = build_diary(portfolio([]), cohorts, now=NOW)
        self.assertEqual(
            diary["cohort_wise"]["15m"]["sab_se_bari_girawat"], 1.0)
        self.assertEqual(
            diary["cohort_wise"]["30m"]["band_trade"], 0)
        maj = diary["cohort_majmooi"]
        self.assertEqual(maj["band_trade"], 3)
        self.assertEqual(maj["net_pnl"], 1.0)
        # peak 4 (29 Dec) -> trough 1 (31 Dec): dd 3
        self.assertEqual(maj["sab_se_bari_girawat"], 3.0)

    def test_kharab_record_andaza_nahi(self):
        diary = build_diary(portfolio([
            trade(5, 30), {"symbol": "BAD"}, "kharab",
            {"pnl": 3}]), {}, now=NOW)
        self.assertEqual(diary["kharab_record"], 3)
        self.assertEqual(diary["portfolio_1000"]["band_trade"], 1)
        self.assertEqual(diary["portfolio_1000"]["khuli_trade"]
                         ["symbol"], "XRPUSDT")

    def test_snapshot_atomic_aur_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            src_p = Path(tmp) / "portfolio.json"
            src_c = Path(tmp) / "cohorts.json"
            dest = Path(tmp) / "snap.json"
            src_p.write_text(json.dumps(portfolio([trade(-5, 31)])))
            src_c.write_text(json.dumps({"cohorts": {}}))
            diary = write_snapshot(now=NOW, portfolio_source=src_p,
                                   cohorts_source=src_c,
                                   target=dest)
            saved = json.loads(dest.read_text())
            self.assertEqual(saved["portfolio_1000"]
                             ["sab_se_bari_girawat"], 5.0)
            lines = report_lines(diary)
            self.assertTrue(any("sab se bari girawat" in line
                                for line in lines))
            self.assertTrue(diary["paper_only"])


if __name__ == "__main__":
    unittest.main()
