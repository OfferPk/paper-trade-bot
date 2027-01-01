import json
import tempfile
import unittest
from pathlib import Path

from paper_trade_bot.atr_bucket_diary import (
    atr_pct_of, bucket_key, build_report, normalize_trade,
    report_lines, write_snapshot)


def trade(pnl, **kw):
    base = {"symbol": "TESTUSDT", "entry": 100.0, "stop": 99.0,
            "pnl": pnl, "costs": 0.1, "gross_pnl": pnl + 0.1}
    base.update(kw)
    return base


class AtrBucketDiaryTests(unittest.TestCase):
    def test_bucket_haddain(self):
        self.assertEqual(bucket_key(0.1), "sust_0.25_se_kam")
        self.assertEqual(bucket_key(0.25), "darmiyan_0.25_0.5")
        self.assertEqual(bucket_key(0.5), "tez_0.5_1.0")
        self.assertEqual(bucket_key(1.0), "bohat_tez_1.0_plus")
        self.assertEqual(bucket_key(None), "maloom_nahi")

    def test_asal_atr_basis(self):
        value, basis = atr_pct_of(
            trade(1, signal={"atr": 0.8}), "cohort_15m")
        self.assertAlmostEqual(value, 0.8)
        self.assertEqual(basis, "asal")
        value, basis = atr_pct_of(
            trade(1, atr_pct=0.3), "challenge_10_to_100")
        self.assertEqual((value, basis), (0.3, "asal"))

    def test_stop_andaza_label_saaf(self):
        # cohort stop 1.5 ATR: stop faasla 0.75% -> ATR andaza 0.5%
        value, basis = atr_pct_of(
            trade(1, stop=99.25), "cohort_60m")
        self.assertAlmostEqual(value, 0.5)
        self.assertEqual(basis, "stop_se_andaza")
        # leverage floor 0.25% par andaza nahi
        value, basis = atr_pct_of(
            trade(1, stop=99.75), "leverage_50x")
        self.assertEqual((value, basis), (None, "maloom_nahi"))
        # challenge multiplier maloom nahi
        value, basis = atr_pct_of(trade(1), "challenge_10_to_100")
        self.assertEqual((value, basis), (None, "maloom_nahi"))

    def test_report_bucket_expectancy_kharch(self):
        rows = [
            normalize_trade(trade(2.0, atr_pct=0.1), "cohort_15m"),
            normalize_trade(trade(-1.0, atr_pct=0.2), "cohort_15m"),
            normalize_trade(trade(-3.0, atr_pct=0.8), "danger_skills"),
            normalize_trade(trade(1.0), "challenge_10_to_100"),
        ]
        report = build_report(rows, {"kharab_record": 1,
                                     "mirror_duplicate_chhoray": 2,
                                     "source_files": {}})
        sust = report["buckets"]["sust_0.25_se_kam"]
        self.assertEqual((sust["band_trade"], sust["win"],
                          sust["lose"]), (2, 1, 1))
        self.assertEqual(sust["win_pct"], 50.0)
        self.assertAlmostEqual(sust["expectancy"], 0.5)
        self.assertAlmostEqual(sust["net_pnl"], 1.0)
        self.assertIn("sample chhota", sust["nishan"])
        tez = report["buckets"]["tez_0.5_1.0"]
        self.assertAlmostEqual(tez["expectancy"], -3.0)
        self.assertEqual(
            report["buckets"]["maloom_nahi"]["band_trade"], 1)
        self.assertEqual(report["kul"]["band_trade"], 4)
        self.assertEqual(
            report["sust_banam_tez"]["halat"],
            "sample_chhota_saboot_nahi")
        lines = report_lines(report)
        self.assertTrue(any("Tez ATR" in x for x in lines))
        self.assertTrue(any("mirror duplicate" in x for x in lines))

    def test_kharab_record_none(self):
        self.assertIsNone(normalize_trade({"symbol": "X"}, "wallet_20"))
        self.assertIsNone(normalize_trade("x", "wallet_20"))

    def test_snapshot_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "docs" / "library").mkdir(parents=True)
            (root / "data" / "cohorts.json").write_text(json.dumps(
                {"cohorts": {"15m": {"closed_trades": [
                    trade(1.0, atr_pct=0.1)]}}}))
            target = root / "out.json"
            report = write_snapshot(target=target, root=root)
            self.assertTrue(target.exists())
            self.assertEqual(report["kul"]["band_trade"], 1)
            saved = json.loads(target.read_text())
            self.assertTrue(saved["paper_only"])


if __name__ == "__main__":
    unittest.main()
