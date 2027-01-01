import json
import tempfile
import unittest
from pathlib import Path

from paper_trade_bot.rsi_bucket_diary import (
    bucket_key, build_report, khinchi_group, normalize_trade,
    report_lines, rsi_of, write_snapshot)


def trade(pnl, **kw):
    base = {"symbol": "TESTUSDT", "entry": 100.0, "stop": 99.0,
            "pnl": pnl, "costs": 0.1, "gross_pnl": pnl + 0.1}
    base.update(kw)
    return base


class RsiBucketDiaryTests(unittest.TestCase):
    def test_bucket_haddain(self):
        self.assertEqual(bucket_key(29.9), "rsi_30_se_kam")
        self.assertEqual(bucket_key(30), "rsi_30_45")
        self.assertEqual(bucket_key(45), "rsi_45_55")
        self.assertEqual(bucket_key(55), "rsi_55_70")
        self.assertEqual(bucket_key(70), "rsi_70_plus")
        self.assertEqual(bucket_key(None), "maloom_nahi")
        self.assertEqual(bucket_key(101), "maloom_nahi")

    def test_rsi_sirf_record_se(self):
        self.assertEqual(
            rsi_of(trade(1, signal={"rsi": 48.67})), 48.67)
        self.assertEqual(
            rsi_of(trade(1, indicators={"rsi": 75.46})), 75.46)
        self.assertIsNone(rsi_of(trade(1)))
        self.assertIsNone(rsi_of(trade(1, signal={"rsi": "x"})))

    def test_khinchi_group_direction(self):
        self.assertEqual(khinchi_group(70, "long"), "khinchi")
        self.assertEqual(khinchi_group(30, "short"), "khinchi")
        self.assertEqual(khinchi_group(30, "long"), "ulta_extreme")
        self.assertEqual(khinchi_group(70, "short"), "ulta_extreme")
        self.assertEqual(khinchi_group(50, "long"), "darmiyan")
        self.assertEqual(
            khinchi_group(70, "maloom_nahi"), "maloom_nahi")
        self.assertEqual(khinchi_group(None, "long"), "maloom_nahi")

    def test_report_bucket_expectancy_kharch(self):
        rows = [
            normalize_trade(trade(2.0, direction="long",
                                  signal={"rsi": 72}), "cohort_15m"),
            normalize_trade(trade(-1.0, direction="long",
                                  signal={"rsi": 68}), "cohort_15m"),
            normalize_trade(trade(-3.0, direction="short",
                                  signal={"rsi": 48}), "cohort_30m"),
            normalize_trade(trade(1.0), "wallet_20"),
        ]
        report = build_report(rows, {"kharab_record": 1,
                                     "mirror_duplicate_chhoray": 2,
                                     "source_files": {}})
        kul = report["kul"]
        self.assertEqual((kul["band_trade"], kul["win"],
                          kul["lose"]), (4, 2, 2))
        self.assertAlmostEqual(kul["net_pnl"], -1.0)
        self.assertAlmostEqual(kul["expectancy"], -0.25)
        tez = report["buckets"]["rsi_70_plus"]
        self.assertEqual((tez["band_trade"], tez["win"]), (1, 1))
        self.assertEqual(tez["rsi_record_wali"], 1)
        self.assertIsNotNone(tez["warning"])
        na = report["buckets"]["maloom_nahi"]
        self.assertEqual(na["band_trade"], 1)
        self.assertIsNone(na["rsi_ausat"])
        kh = report["khinchi_muqabla"]["khinchi"]
        self.assertEqual(kh["band_trade"], 2)
        self.assertAlmostEqual(kh["net_pnl"], 1.0)
        self.assertEqual(report["win_rsi"]["ginti"], 1)
        self.assertEqual(report["lose_rsi"]["ginti"], 2)
        lines = report_lines(report)
        self.assertTrue(any("RSI >=70" in x for x in lines))
        self.assertTrue(any("Khinchi" in x for x in lines))

    def test_snapshot_atomic_aur_mirror(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "docs" / "library").mkdir(parents=True)
            (root / "data" / "cohorts.json").write_text(json.dumps({
                "cohorts": {"15m": {"closed_trades": [
                    trade(1.5, direction="short",
                          signal={"rsi": 48.67})]}}}))
            (root / "data" / "daily_target.json").write_text(
                json.dumps({"days": {"2027-01-01": {
                    "closed_trades": [trade(1.5)]}}}))
            (root / "docs" / "library" / "portfolio.json").write_text(
                json.dumps({"closed_trades": [trade(1.5)]}))
            dest = root / "docs" / "library" / "rsi-bucket-diary.json"
            report = write_snapshot(target=dest, root=root)
            self.assertTrue(dest.exists())
            self.assertEqual(report["kul"]["band_trade"], 1)
            self.assertEqual(
                report["data_quality"]["mirror_duplicate_chhoray"], 2)
            saved = json.loads(dest.read_text())
            self.assertTrue(saved["paper_only"])
            self.assertEqual(
                saved["buckets"]["rsi_45_55"]["band_trade"], 1)

    def test_kharab_record_chhuta(self):
        self.assertIsNone(normalize_trade({"symbol": "X"}, "s"))
        self.assertIsNone(normalize_trade("x", "s"))
        row = normalize_trade(trade(-0.5, outcome="liquidation"),
                              "leverage_50x")
        self.assertEqual(row["outcome"], "liquidation")
        self.assertEqual(row["bucket"], "maloom_nahi")


if __name__ == "__main__":
    unittest.main()
