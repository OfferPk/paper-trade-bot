import json
import tempfile
import unittest
from pathlib import Path

from paper_trade_bot.mae_mfe_diary import (
    build_report, mae_mfe_of, normalize_trade, report_lines,
    write_snapshot)


def trade(**kw):
    base = {"symbol": "BTCUSDT", "direction": "long", "entry": 100.0,
            "stop": 98.0, "target": 103.0, "exit": 103.0,
            "exit_reason": "target", "outcome": "win", "pnl": 2.8,
            "gross_pnl": 3.0, "costs": 0.2}
    base.update(kw)
    return base


class MaeMfeDiaryTests(unittest.TestCase):
    def test_asal_record_mae_mfe(self):
        row = normalize_trade(trade(mae_r=0.84, mfe_r=0.59,
                                    r_multiple=0.48,
                                    exit_reason="time-stop",
                                    exit=101.0), "challenge_10_to_100")
        self.assertEqual(row["mae_basis"], "asal_record")
        self.assertEqual(row["mfe_basis"], "asal_record")
        self.assertAlmostEqual(row["giveback_r"], 0.11, places=4)

    def test_stop_exit_mae_hadd_1r(self):
        mae, basis, mfe, mfe_basis, target_r, exit_r = mae_mfe_of(
            trade(exit=98.0, exit_reason="stop-loss",
                  outcome="lose", pnl=-2.2))
        self.assertEqual((mae, basis), (1.0, "hadd_kam_az_kam"))
        self.assertIsNone(mfe)
        self.assertEqual(mfe_basis, "maloom_nahi")
        self.assertAlmostEqual(target_r, 1.5)

    def test_target_exit_mfe_hadd_target_r(self):
        mae, basis, mfe, mfe_basis, _, _ = mae_mfe_of(trade())
        self.assertAlmostEqual(mfe, 1.5)
        self.assertEqual(mfe_basis, "hadd_kam_az_kam")
        self.assertIsNone(mae)

    def test_short_time_exit_hadd(self):
        row = normalize_trade(
            trade(direction="short", stop=102.0, target=97.0,
                  exit=101.0, exit_reason="time-stop",
                  outcome="lose", pnl=-1.2), "cohort_60m")
        self.assertAlmostEqual(row["mae_r"], 0.5)
        self.assertEqual(row["mae_basis"], "hadd_kam_az_kam")
        self.assertIsNone(row["mfe_r"])

    def test_report_groups_buckets_warning(self):
        rows = [normalize_trade(trade(), "cohort_15m"),
                normalize_trade(trade(exit=98.0,
                                      exit_reason="stop-loss",
                                      outcome="lose", pnl=-2.2),
                                "wallet_20")]
        report = build_report(rows, {"kharab_record": 0,
                                     "mirror_duplicate_chhoray": 2,
                                     "source_files": {}})
        self.assertEqual(report["groups"]["kul"]["band_trade"], 2)
        self.assertEqual(report["groups"]["stop_exit"]["band_trade"], 1)
        self.assertEqual(
            report["mae_buckets"]["mae_1r_plus"]["band_trade"], 1)
        self.assertIsNotNone(report["groups"]["kul"]["warning"])
        self.assertTrue(any("MAE/MFE diary" in line
                            for line in report_lines(report)))

    def test_snapshot_atomic_khaali_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            dest = root / "mae-mfe-diary.json"
            report = write_snapshot(target=dest, root=root)
            self.assertEqual(report["groups"]["kul"]["band_trade"], 0)
            saved = json.loads(dest.read_text(encoding="utf-8"))
            self.assertTrue(saved["paper_only"])


if __name__ == "__main__":
    unittest.main()
