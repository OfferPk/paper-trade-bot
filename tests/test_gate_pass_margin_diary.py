import json
import tempfile
import unittest
from pathlib import Path

from paper_trade_bot.gate_pass_margin_diary import (
    build_report, gates_of, normalize_trade, report_lines,
    weakest_bucket, write_snapshot)


def scalp(**kw):
    base = {"symbol": "BTCUSDT", "direction": "long",
            "entry": 100.0, "stop": 99.0, "target": 102.0,
            "exit": 102.0, "exit_reason": "target",
            "outcome": "win", "pnl": 1.8, "gross_pnl": 2.0,
            "costs": 0.2, "opened_at": "2026-12-26T01:00:00+05:00",
            "signal": {"momentum_5m_pct": 0.30,
                       "volume_ratio_5m": 1.65,
                       "checks": {"a": True, "b": True}}}
    base.update(kw)
    return base


class GatePassMarginDiaryTests(unittest.TestCase):
    def test_scalp_gate_margins(self):
        gates = {g["gate"]: g for g in gates_of(scalp(), "wallet_20")}
        self.assertAlmostEqual(
            gates["volume>=1.5_scalp"]["margin_pct_of_hadd"], 10.0)
        self.assertAlmostEqual(
            gates["momentum>=0.15_scalp"]["margin_pct_of_hadd"],
            100.0)
        self.assertAlmostEqual(
            gates["rr>=1.5"]["margin_pct_of_hadd"], 33.33, places=2)
        self.assertTrue(all(g["pass"] for g in gates.values()))

    def test_tang_bucket_weakest(self):
        row = normalize_trade(
            scalp(signal={"momentum_5m_pct": 0.16,
                          "volume_ratio_5m": 3.0, "checks": {}}),
            "wallet_20")
        self.assertEqual(row["margin_bucket"],
                         "tang_pass_10pct_se_kam")
        self.assertEqual(row["sab_se_kamzor_gate"],
                         "momentum>=0.15_scalp")

    def test_challenge_score_stop_margin(self):
        gates = {g["gate"]: g for g in gates_of(
            {"score": 88.0, "stop_distance_pct": 1.75,
             "entry": 100.0, "stop": 98.25, "target": 103.5},
            "challenge_10_to_100")}
        self.assertAlmostEqual(
            gates["score>=80"]["margin_pct_of_hadd"], 10.0)
        self.assertAlmostEqual(
            gates["stop<=3.5%"]["margin_pct_of_hadd"], 50.0)

    def test_cohort_volume_rsi_cost(self):
        gates = {g["gate"]: g for g in gates_of(
            {"direction": "short", "entry": 100.0, "stop": 101.0,
             "target": 98.0,
             "signal": {"volume_ratio": 6.0, "rsi": 45.0,
                        "target_distance_pct": 0.84}},
            "cohort_15m")}
        self.assertAlmostEqual(
            gates["volume>=3_cohort"]["margin_pct_of_hadd"], 100.0)
        self.assertAlmostEqual(
            gates["rsi_band_cohort"]["margin_pct_of_hadd"], 100.0)
        self.assertAlmostEqual(
            gates["cost_cap_3x_cohort"]["margin_pct_of_hadd"],
            100.0)

    def test_maloom_nahi_bucket(self):
        bucket, weakest = weakest_bucket([])
        self.assertEqual(bucket, "margin_maloom_nahi")
        self.assertIsNone(weakest)

    def test_report_buckets_gatewise_warning_snapshot(self):
        rows = [normalize_trade(scalp(), "wallet_20"),
                normalize_trade(
                    scalp(outcome="lose", pnl=-1.2, exit=99.0,
                          exit_reason="stop-loss",
                          signal={"momentum_5m_pct": 0.16,
                                  "volume_ratio_5m": 1.55,
                                  "checks": {}}),
                    "leverage_50x")]
        report = build_report(rows, {"kharab_record": 0,
                                     "mirror_duplicate_chhoray": 2,
                                     "source_files": {}})
        self.assertEqual(report["kul"]["band_trade"], 2)
        self.assertEqual(
            report["margin_buckets"]["tang_pass_10pct_se_kam"]
            ["band_trade"], 1)
        self.assertIn("volume>=1.5_scalp", report["gate_wise"])
        self.assertIsNotNone(report["kul"]["warning"])
        self.assertTrue(any("gate-pass margin" in line
                            for line in report_lines(report)))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            dest = root / "gate-pass-margin-diary.json"
            saved_report = write_snapshot(target=dest, root=root)
            self.assertEqual(saved_report["kul"]["band_trade"], 0)
            saved = json.loads(dest.read_text(encoding="utf-8"))
            self.assertTrue(saved["paper_only"])


if __name__ == "__main__":
    unittest.main()
