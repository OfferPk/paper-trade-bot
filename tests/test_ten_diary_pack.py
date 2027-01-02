import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.ten_diary_pack import (
    audit_alert, capture_open_funding,
    build_pack, duration_net_report, exposure_report,
    funding_report, missed_slot_report, report_lines,
    write_snapshot)

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 2, 10, 30, tzinfo=PKT)


def trade(pnl=2.0, **kw):
    base = {"symbol": "BTCUSDT", "direction": "long",
            "entry": 100.0, "stop": 99.0, "target": 102.0,
            "exit": 101.0, "outcome": "win" if pnl > 0 else "lose",
            "pnl": pnl, "gross_pnl": pnl + 0.14, "costs": 0.14,
            "margin": 100.0, "notional": 500.0, "leverage": 5,
            "holding_minutes": 30.0,
            "opened_at": "2027-01-02T09:00:00+05:00",
            "exit_at": "2027-01-02T09:30:00+05:00"}
    base.update(kw)
    return base


class TenDiaryPackTests(unittest.TestCase):
    def root(self, tmp):
        root = Path(tmp)
        (root / "data").mkdir()
        (root / "docs" / "library").mkdir(parents=True)
        (root / "data" / "cohorts.json").write_text(json.dumps(
            {"cohorts": {"30m": {
                "closed_trades": [trade(2.0), trade(-1.0)],
                "open_trade": {**trade(0), "symbol": "ETHUSDT",
                               "direction": "short"}}}}))
        (root / "data" / "scan_slots.json").write_text(json.dumps(
            {"slots": {
                "cohort-scan:a": {
                    "command": "cohort-scan", "status": "completed",
                    "slot_start_pkt": "2027-01-02T09:00:00+05:00",
                    "claimed_at_pkt": "2027-01-02T09:03:00+05:00",
                    "finished_at_pkt": "2027-01-02T09:03:30+05:00"},
                "cohort-scan:b": {
                    "command": "cohort-scan", "status": "failed",
                    "slot_start_pkt": "2027-01-02T10:00:00+05:00",
                    "claimed_at_pkt": "2027-01-02T10:01:00+05:00"}}}))
        (root / "data" / "slippage_diary_events.jsonl").write_text(
            json.dumps({"dedupe_key": "a", "source": "cohort_30m",
                        "symbol": "BTCUSDT", "adverse_bps": 5.0,
                        "farq_bps": 5.0, "edge_khaya_r": 0.05,
                        "signal_age_seconds": 60,
                        "delay_bucket": "on_time"}) + "\n")
        (root / "data" / "cross_exchange_diary_events.jsonl") \
            .write_text(json.dumps(
                {"dedupe_key": "s", "symbol": "BTCUSDT",
                 "spread_pct": 0.1, "passed": True}) + "\n")
        return root

    def test_pack_core(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = build_pack(self.root(tmp), now=NOW)
            self.assertTrue(pack["paper_only"])
            self.assertEqual(
                pack["expectancy_costs"]["kul"]["band_trade"], 2)
            self.assertEqual(pack["missed_slot"]["breach_120s_kul"], 1)
            self.assertEqual(pack["entry_slippage"]["kul_signal"], 1)
            self.assertEqual(pack["signal_spread"]["pass"], 1)
            self.assertEqual(pack["exposure"]["khuli_trade"], 1)
            self.assertEqual(
                pack["duration_net"]["buckets"]["15_60m"]
                ["band_trade"], 2)
            self.assertIn("stop_faasa",
                          pack["stop_distance_jama"]["jama_hai"])
            lines = report_lines(pack)
            self.assertTrue(any("Expectancy" in x for x in lines))
            self.assertTrue(any("Missed-slot" in x for x in lines))

    def test_snapshot_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp)
            write_snapshot(now=NOW, root=root)
            for name in ("ten-diary-pack.json",
                         "expectancy-after-costs-diary.json",
                         "cost-share-diary.json",
                         "missed-slot-diary.json",
                         "entry-slippage-diary.json",
                         "funding-diary.json", "exposure-diary.json",
                         "signal-spread-diary.json",
                         "duration-net-diary.json"):
                self.assertTrue((root / "docs" / "library" / name)
                                .exists(), name)

    def test_funding_estimate_flag(self):
        opened = [{**trade(0), "_source": "cohort_30m"}]
        rep = funding_report([], opened, NOW)
        self.assertEqual(rep["funding_record_wali"], 0)
        self.assertTrue(rep["khuli_running_cost"][0]["estimate"])
        self.assertIn("assumption",
                      rep["khuli_running_cost"][0]["basis"])

    def test_exposure_side(self):
        opened = [{**trade(0), "_source": "x", "_tf": 30},
                  {**trade(0), "_source": "y", "_tf": 60,
                   "direction": "short", "symbol": "ETHUSDT"}]
        rep = exposure_report(opened, NOW)
        self.assertEqual(rep["margin_exposure_kul"], 200.0)
        self.assertEqual(rep["side_wise"]["short"]["khuli"], 1)

    def test_duration_raw_and_unknown(self):
        closed = [{**trade(1), "_source": "x"},
                  {**trade(-1, holding_minutes=None,
                           opened_at=None, exit_at=None),
                   "_source": "x"}]
        rep = duration_net_report(closed, NOW)
        self.assertEqual(rep["raw_muddat_record"], 1)
        self.assertEqual(
            rep["buckets"]["maloom_nahi"]["band_trade"], 1)

    def test_missed_slot_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            rep = missed_slot_report(self.root(tmp), NOW)
            self.assertEqual(rep["cohort_gap_kul"], 1)
            self.assertEqual(
                rep["command_wise"]["cohort-scan"]["failed"], 1)

    def test_empty_root_no_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = build_pack(Path(tmp), now=NOW)
            self.assertEqual(pack["exposure"]["khuli_trade"], 0)
            self.assertEqual(pack["missed_slot"]["kul_slot"], 0)

    def test_funding_accrual_settlement_interim_alag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp)
            # root() danger open BTC long 2027-01-01? check via capture
            r1 = capture_open_funding(root, now=NOW,
                                      rates={"BTCUSDT": 0.0002})
            r2 = capture_open_funding(root, now=NOW,
                                      rates={"BTCUSDT": 0.0002})
            self.assertGreaterEqual(r1["naye_event"], 1)
            self.assertEqual(r2["naye_event"], 0)  # dedupe
            pack = build_pack(root, now=NOW)
            a = pack["funding"]["accrual"]
            self.assertIn("kabhi jama nahi", a["double_count_hifazat"])
            for row in a["khuli_tafseel"]:
                self.assertAlmostEqual(
                    row["jama_shuda_cost"],
                    row["settlement_cost_kul"]
                    + row["interim_estimate_aakhri"], places=6)

    def test_audit_alert_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            au = audit_alert(Path(tmp))
            self.assertIsNone(au["xrp_exit"])
            self.assertIsNone(au["btc_entry"])


if __name__ == "__main__":
    unittest.main()
