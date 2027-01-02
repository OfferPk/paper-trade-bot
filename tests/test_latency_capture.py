"""Latency capture tests — sirf report, qaida nahi badalta."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.latency_capture import (
    build_event, build_report, latency_bucket, read_events,
    record_event, report_lines, write_snapshot)

PKT = timezone(timedelta(hours=5))


def _event(**kw):
    base = datetime(2027, 1, 2, 14, 0, tzinfo=PKT)
    args = dict(
        symbol="BTCUSDT", timeframe_minutes=15,
        candle_open_time_ms=int(
            datetime(2027, 1, 2, 13, 45, tzinfo=PKT).timestamp()
            * 1000),
        candle_close_price=100.0,
        scan_started_at=base + timedelta(seconds=60),
        fetch_started_at=base + timedelta(seconds=61),
        fetch_finished_at=base + timedelta(seconds=63),
        live_started_at=base + timedelta(seconds=63),
        live_finished_at=base + timedelta(seconds=64),
        live_price=100.10, live_source="mexc",
        gate_decided_at=base + timedelta(seconds=65),
        direction="long", signal_hui=True, entry=100.10)
    args.update(kw)
    return build_event(**args)


class LatencyCaptureTests(unittest.TestCase):
    def test_stage_aur_harkat(self):
        ev = _event()
        self.assertEqual(ev["decision_age_seconds"], 65.0)
        self.assertFalse(ev["hard_limit_breach"])
        self.assertEqual(ev["hard_limit_bacha_seconds"], 55.0)
        self.assertEqual(ev["stage_seconds"]["candle_fetch"], 2.0)
        self.assertEqual(ev["stage_seconds"]["live_fetch"], 1.0)
        self.assertEqual(ev["stage_seconds"]["live_se_gate_faisla"],
                         1.0)
        self.assertAlmostEqual(ev["qeemat_harkat_bps"], 10.0)
        self.assertAlmostEqual(ev["adverse_bps"], 10.0)
        self.assertEqual(ev["bucket"], "darmiyan_60_120s")

    def test_short_adverse_ulta(self):
        ev = _event(direction="short", live_price=99.90)
        self.assertAlmostEqual(ev["qeemat_harkat_bps"], -10.0)
        self.assertAlmostEqual(ev["adverse_bps"], 10.0)

    def test_breach_bucket(self):
        base = datetime(2027, 1, 2, 14, 0, tzinfo=PKT)
        ev = _event(gate_decided_at=base + timedelta(seconds=150))
        self.assertTrue(ev["hard_limit_breach"])
        self.assertEqual(ev["bucket"], "der_120s_plus")
        self.assertEqual(latency_bucket(30), "tez_60s")
        self.assertEqual(latency_bucket(None), "maloom_nahi")

    def test_record_dedupe(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertTrue(record_event(_event(), root=root))
            self.assertFalse(record_event(_event(), root=root))
            rows, kharab = read_events(root)
            self.assertEqual(len(rows), 1)
            self.assertEqual(kharab, 0)

    def test_report_khaali_sample_warning(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "data").mkdir()
            report = build_report(root=root)
            self.assertEqual(report["capture"]["kul_check"], 0)
            self.assertEqual(
                report["band_natija"]["halat"],
                "sample_chhota_saboot_nahi")
            self.assertTrue(report_lines(report))

    def test_snapshot_atomic(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "data").mkdir()
            record_event(_event(), root=root)
            report = write_snapshot(root=root)
            dest = root / "docs/library/latency-capture.json"
            saved = json.loads(dest.read_text(encoding="utf-8"))
            self.assertEqual(saved["capture"]["kul_check"], 1)
            self.assertEqual(saved["capture"]["signal_check"], 1)
            self.assertEqual(report["capture"]["hard_limit_breach"],
                             0)
            self.assertFalse(list(dest.parent.glob("*.tmp")))

    def test_embedded_join(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "data").mkdir()
            # Band trade embedded latency ke saath danger ledger mein
            trade = {
                "symbol": "BTCUSDT", "direction": "long",
                "outcome": "win", "pnl": 2.0, "gross_pnl": 2.2,
                "costs": 0.2, "entry": 100.10,
                "opened_at": "2027-01-02T14:01:05+05:00",
                "latency_capture": _event(),
            }
            (root / "data/danger_skills.json").write_text(
                json.dumps({"closed_trades": [trade],
                            "open_trade": None}),
                encoding="utf-8")
            report = build_report(root=root)
            band = report["band_natija"]
            self.assertEqual(band["latency_juri_band"], 1)
            self.assertEqual(band["join_quality"]["embedded"], 1)
            self.assertEqual(
                band["buckets"]["darmiyan_60_120s"]["band_trade"], 1)


if __name__ == "__main__":
    unittest.main()
