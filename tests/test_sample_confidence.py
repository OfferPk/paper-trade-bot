"""Sample confidence tests — sirf report, qaida nahi badalta."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot import sample_confidence as sc

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 1, 16, 16, tzinfo=PKT)


def trades(pnls):
    return [{"symbol": "AAA", "pnl": p,
             "outcome": "win" if p > 0 else "lose"} for p in pnls]


def portfolio(pnls):
    return {"closed_trades": trades(pnls)}


def cohorts(mapping):
    return {"cohorts": {k: {"closed_trades": trades(v)}
                        for k, v in mapping.items()}}


class SampleConfidenceTests(unittest.TestCase):
    def test_chhota_sample_warning_lazmi(self):
        r = sc.build_report(portfolio([1.9081]), cohorts({}), now=NOW)
        b = r["portfolio_1000"]
        self.assertEqual(b["band_trade"], 1)
        self.assertEqual(b["expectancy"], 1.9081)
        self.assertEqual(b["warning"],
                         "sample chhota, natija pakka nahi")
        self.assertIn("band 1 · sample chhota", b["nishan"])
        self.assertEqual(b["confidence_darja"], "bohat_chhota")
        self.assertEqual(b["hadd_tak_baqi"], 29)
        self.assertEqual(b["edge_halat"],
                         "sample_chhota_edge_pakka_nahi")
        self.assertTrue(r["paper_only"])

    def test_30_band_warning_khatam_darja_ibtidai(self):
        r = sc.build_report(portfolio([1.0] * 20 + [-1.0] * 10),
                            cohorts({}), now=NOW)
        b = r["portfolio_1000"]
        self.assertEqual(b["band_trade"], 30)
        self.assertIsNone(b["warning"])
        self.assertEqual(b["confidence_darja"], "ibtidai")
        self.assertEqual(b["hadd_tak_baqi"], 0)
        self.assertEqual(b["hadd_progress_pct"], 100.0)
        self.assertAlmostEqual(b["expectancy"], 10 / 30, places=6)

    def test_darja_haddain(self):
        self.assertEqual(sc.confidence_darja(0), "data_nahi")
        self.assertEqual(sc.confidence_darja(9), "bohat_chhota")
        self.assertEqual(sc.confidence_darja(10), "chhota")
        self.assertEqual(sc.confidence_darja(29), "chhota")
        self.assertEqual(sc.confidence_darja(30), "ibtidai")
        self.assertEqual(sc.confidence_darja(100),
                         "behtar_zamanat_nahi")

    def test_wilson_aur_ci_interval(self):
        small = sc.build_report(
            portfolio([1.0]), cohorts({}), now=NOW)["portfolio_1000"]
        # 1/1 win 100% magar Wilson low bohat neechay — yehi saboot
        self.assertEqual(small["win_pct"], 100.0)
        self.assertLess(small["win_pct_wilson95_low"], 25.0)
        self.assertIsNone(small["expectancy_ci95_low"])
        big = sc.build_report(
            portfolio([2.0, -1.0] * 25), cohorts({}),
            now=NOW)["portfolio_1000"]
        self.assertIsNotNone(big["expectancy_ci95_low"])
        self.assertLess(big["expectancy_ci95_low"],
                        big["expectancy"])
        self.assertGreater(big["expectancy_ci95_high"],
                           big["expectancy"])

    def test_cohort_alag_aur_majmooi_kharab_record(self):
        data = cohorts({"15m": [1.0343], "30m": [], "60m": [-2.0]})
        data["cohorts"]["15m"]["closed_trades"].append(
            {"symbol": "B", "pnl": None})
        r = sc.build_report(portfolio([]), data, now=NOW)
        self.assertEqual(r["cohort_wise"]["15m"]["band_trade"], 1)
        self.assertEqual(r["cohort_wise"]["30m"]["band_trade"], 0)
        self.assertEqual(r["cohort_wise"]["30m"]["confidence_darja"],
                         "data_nahi")
        self.assertIsNone(r["cohort_wise"]["30m"]["expectancy"])
        self.assertEqual(r["cohort_majmooi"]["band_trade"], 2)
        self.assertEqual(r["kharab_record"], 1)

    def test_snapshot_atomic_aur_report_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            psrc = Path(tmp) / "portfolio.json"
            csrc = Path(tmp) / "cohorts.json"
            dest = Path(tmp) / "sample-confidence.json"
            psrc.write_text(json.dumps(portfolio([1.9081])),
                            encoding="utf-8")
            csrc.write_text(json.dumps(cohorts({"15m": [1.0343]})),
                            encoding="utf-8")
            r = sc.write_snapshot(now=NOW, portfolio_source=psrc,
                                  cohorts_source=csrc, target=dest)
            saved = json.loads(dest.read_text(encoding="utf-8"))
            self.assertEqual(saved["portfolio_1000"]["band_trade"], 1)
            text = "\n".join(sc.report_lines(r))
            self.assertIn("expectancy +1.9081 (band 1 · sample "
                          "chhota, natija pakka nahi)", text)
            self.assertIn("Cohort 15m", text)


if __name__ == "__main__":
    unittest.main()
