"""Coin repeat-offender tests — sirf report, qaida nahi badalta."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from paper_trade_bot import coin_offenders as offenders

PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 31, 23, 11, tzinfo=PKT)


def trade(symbol, pnl):
    return {"symbol": symbol, "source": "wallet_20", "direction": "long",
            "timeframe_minutes": 5,
            "outcome": "win" if pnl > 0 else "lose",
            "pnl": pnl, "gross_pnl": pnl + 0.1, "costs": 0.1}


def blocked(symbol, reasons, at="2026-12-31T23:00:00+05:00"):
    return {"symbol": symbol, "at": at, "sources": ["wallet_20"],
            "direction": "long", "timeframe_minutes": 5,
            "reasons": reasons,
            "categories": sorted({offenders.reason_category(r)
                                  for r in reasons}),
            "paper_only": True}


class CoinOffenderTests(unittest.TestCase):
    def test_reason_category(self):
        self.assertEqual(offenders.reason_category(
            "target faasla cost se kam"), "cost_fees")
        self.assertEqual(offenders.reason_category(
            "rozana trade hadd poori"), "rozana_hadd")
        self.assertEqual(offenders.reason_category(
            "scout volume kam"), "volume")
        self.assertEqual(offenders.reason_category("ajnabi"), "deegar")

    def test_ginti_score_aur_tartib(self):
        trades = [trade("AAAUSDT", -3.0), trade("AAAUSDT", -1.0),
                  trade("BBBUSDT", 2.0)]
        events = [blocked("AAAUSDT", ["rozana trade hadd poori"]),
                  blocked("AAAUSDT", ["cost zyada"],
                          "2026-12-31T23:05:00+05:00"),
                  blocked("BBBUSDT", ["volume kam"])]
        result = offenders.build_list(trades, events, now=NOW)
        self.assertEqual(result["kul"]["band"], 3)
        self.assertEqual(result["kul"]["rukay_signal_unique"], 3)
        top = result["repeat_offender_top10"][0]
        self.assertEqual(top["symbol"], "AAAUSDT")
        self.assertEqual(top["band"], 2)
        self.assertEqual(top["net_pnl"], -4.0)
        self.assertEqual(top["rukay_signal"], 2)
        # nuqsan hissa 100% + rukay hissa 66.7%
        self.assertEqual(top["offender_score"], 166.7)
        self.assertEqual(top["wajah_category_wise"]["rozana_hadd"], 1)
        self.assertEqual(result["sab_se_zyada_nuqsan_top10"][0]["symbol"],
                         "AAAUSDT")
        self.assertTrue(result["paper_only"])

    def test_duplicate_signal_ek_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data" / "wallet_20.json").write_text(json.dumps({
                "signal_log": [{
                    "symbol": "AAAUSDT", "at": "2026-12-31T23:00:00+05:00",
                    "opened": False, "direction": "long",
                    "reasons": ["rozana trade hadd poori"],
                    "candle_open_time_ms": 123}]}))
            (root / "data" / "leverage_experiment.json").write_text(
                json.dumps({"signal_log": [{
                    "symbol": "AAAUSDT", "at": "2026-12-31T23:00:01+05:00",
                    "passed": True, "direction": "long",
                    "skipped_reasons": ["liquidation ke paar"],
                    "candle_open_time_ms": 123}]}))
            rows, quality = offenders.collect_blocked(root)
            self.assertEqual(len(rows), 1)
            self.assertEqual(quality["duplicate_chhoray"], 1)
            self.assertEqual(rows[0]["sources"],
                             ["wallet_20", "leverage"])
            self.assertEqual(len(rows[0]["reasons"]), 2)

    def test_sympathy_aur_challenge_rukay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data" / "sympathy.json").write_text(json.dumps({
                "scan_log": [{"at": "2026-12-31T23:01:00+05:00",
                              "timeframe_minutes": 30,
                              "decisions": [{
                                  "symbol": "SOLUSDT", "approved": False,
                                  "reasons": ["cohort gates pass nahi"]}]}]}))
            (root / "data" / "challenge_10_to_100.json").write_text(
                json.dumps({"scout_volume_rejected_log": [{
                    "symbol": "TAOUSDT",
                    "recorded_at": "2026-12-31T22:57:00+05:00",
                    "rejection_reason": "scout volume kam",
                    "candle_open_time_ms": 456}]}))
            rows, _quality = offenders.collect_blocked(root)
            self.assertEqual({row["symbol"] for row in rows},
                             {"SOLUSDT", "TAOUSDT"})

    def test_khaali_data(self):
        result = offenders.build_list([], [], now=NOW)
        self.assertEqual(result["kul"]["coin"], 0)
        self.assertEqual(result["repeat_offender_top10"], [])
        self.assertIn("sirf report", offenders.report_lines(result)[0])

    def test_snapshot_atomic_aur_fail_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "coin-offenders.json"
            with mock.patch.dict(os.environ, {
                    "PAPER_COIN_OFFENDERS_SNAPSHOT": str(target)}):
                result = offenders.write_snapshot(now=NOW)
                self.assertTrue(target.exists())
                saved = json.loads(target.read_text())
                self.assertEqual(saved["kul"], result["kul"])
            bad = Path(tmp) / "no" / "coin.json"
            with mock.patch.dict(os.environ, {
                    "PAPER_COIN_OFFENDERS_SNAPSHOT": str(bad)}), \
                    mock.patch.object(Path, "mkdir",
                                      side_effect=OSError("band")):
                # Snapshot fail ho to bhi report banti hai, scan nahi rukta.
                self.assertIn("kul", offenders.write_snapshot(now=NOW))


if __name__ == "__main__":
    unittest.main()
