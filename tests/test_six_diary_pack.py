import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from paper_trade_bot.reset import candidate_diagnostics
from paper_trade_bot.six_diary_pack import (
    PKT, build_pack, normalize_trade, read_events,
    record_scan_event, report_lines, stop_bucket, volume_bucket,
    write_snapshot)

NOW = datetime(2027, 1, 2, 12, 0, tzinfo=PKT)


def trade(pnl, **kw):
    base = {"symbol": "TESTUSDT", "direction": "long",
            "entry": 100.0, "stop": 99.0, "pnl": pnl,
            "gross_pnl": pnl + 0.7,
            "costs": {"entry_fee": 0.25, "exit_fee": 0.25,
                      "slippage_cost": 0.2, "funding_cost": 0.0,
                      "total_cost": 0.7},
            "margin": 100.0, "notional": 500.0,
            "opened_at": "2027-01-01T10:00:00+05:00"}
    base.update(kw)
    return base


def event(symbol="AAAUSDT", at=NOW, ratio=2.5, failed=("volume",),
          price=100.0, age=60.0):
    return {"kind": "cohort_check", "paper_only": True,
            "slot_pkt": at.replace(minute=0).isoformat(),
            "at_pkt": at.isoformat(), "symbol": symbol,
            "timeframe_minutes": 15, "volume_ratio": ratio,
            "live_price": price, "live_source": "mexc",
            "candle_age_seconds": age,
            "live_minus_candle_close_seconds": age,
            "entry_hui": False,
            "candidates": [{
                "direction": "long", "failed_gates": list(failed),
                "failed_labels": list(failed),
                "volume_ratio": ratio, "volume_faasa": 3 - ratio,
                "entry": 100.0, "stop": 99.0, "target": 102.0}]}


class SixDiaryPackTests(unittest.TestCase):
    def test_bucket_haddain(self):
        self.assertEqual(stop_bucket(0.24), "stop_025_se_kam")
        self.assertEqual(stop_bucket(0.25), "stop_025_05")
        self.assertEqual(stop_bucket(1.0), "stop_1_2")
        self.assertEqual(stop_bucket(2.0), "stop_2_plus")
        self.assertEqual(stop_bucket(None), "maloom_nahi")
        self.assertEqual(volume_bucket(0.9), "vol_1_se_kam")
        self.assertEqual(volume_bucket(2.0), "vol_2_3")
        self.assertEqual(volume_bucket(3.0), "vol_3_plus")
        self.assertEqual(volume_bucket(None), "maloom_nahi")

    def test_cost_killer_hissay_aur_jeet_khayi(self):
        rows = [normalize_trade(trade(2.0), "cohort_15m"),
                normalize_trade(trade(-0.3), "cohort_15m"),
                normalize_trade(trade(-1.0, costs=0.14,
                                      gross_pnl=-0.86), "wallet_20")]
        pack = build_pack(rows, {"aakhri_entry_at": None}, [],
                          now=NOW)
        ck = pack["cost_killer"]
        self.assertEqual(ck["kul"]["band_trade"], 3)
        self.assertAlmostEqual(ck["hissay"]["fee"]["kul"], 1.0)
        self.assertAlmostEqual(ck["hissay"]["slippage"]["kul"], 0.4)
        self.assertAlmostEqual(
            ck["hissay"]["hissa_maloom_nahi_kul"], 0.14)
        # gross +0.4 magar net -0.3: cost ne jeet khayi
        self.assertEqual(ck["cost_ne_jeet_khayi"]["band_trade"], 1)
        sf = pack["stop_faasa"]
        self.assertEqual(sf["buckets"]["stop_1_2"]["band_trade"], 3)

    def test_near_miss_shadow_target(self):
        ev1 = event()
        ev2 = event(at=NOW + timedelta(hours=1), price=102.5)
        ev2["candidates"] = []
        pack = build_pack([], {"aakhri_entry_at": None},
                          [ev1, ev2], now=NOW + timedelta(hours=2))
        nm = pack["near_miss"]
        self.assertEqual(nm["kul"]["near_miss"], 1)
        self.assertEqual(nm["kul"]["band"], 1)
        self.assertEqual(nm["kul"]["win"], 1)
        # gross 500*2% = 10, cost 0.7, net 9.3
        self.assertAlmostEqual(nm["kul"]["net_pnl"], 9.3)
        self.assertEqual(nm["gate_wise"]["volume"]["band"], 1)

    def test_volume_freshness_zero_entry(self):
        events = [event(ratio=0.5), event("BBBUSDT", ratio=3.5,
                                          failed=(), age=400)]
        pack = build_pack([], {"aakhri_entry_at":
                               "2027-01-01T10:00:00+05:00"},
                          events, now=NOW)
        vh = pack["volume_histogram"]
        self.assertEqual(vh["kul_check"], 2)
        self.assertEqual(vh["buckets"]["vol_3_plus"]["check"], 1)
        self.assertEqual(vh["gate_pass_hissa_pct"], 50.0)
        df = pack["data_freshness"]
        self.assertEqual(df["umar_buckets"]["120s_andar"], 1)
        self.assertEqual(df["umar_buckets"]["300s_se_zyada"], 1)
        ze = pack["zero_entry"]
        self.assertAlmostEqual(ze["streak_ghantay"], 26.0)
        self.assertEqual(ze["nearest_candidate"]["symbol"],
                         "BBBUSDT")
        self.assertIn("Zero-entry streak", ze["ek_satar"])
        lines = report_lines(pack)
        self.assertTrue(any("Volume histogram" in x for x in lines))
        self.assertTrue(any("Data freshness" in x for x in lines))

    def test_event_dedupe_aur_kharab(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ev = event()
            self.assertTrue(record_scan_event(ev, root))
            self.assertTrue(record_scan_event(ev, root))
            with (root / "data" / "six_diary_events.jsonl").open(
                    "a") as fh:
                fh.write("kharab\n")
            rows, kharab = read_events(root)
            self.assertEqual(len(rows), 1)
            self.assertEqual(kharab, 1)

    def test_snapshot_atomic_saat_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            pack = write_snapshot(now=NOW, root=root)
            lib = root / "docs" / "library"
            for name in ("six-diary-pack.json", "near-miss-diary.json",
                         "cost-killer-report.json",
                         "stop-faasa-bucket.json",
                         "volume-histogram.json",
                         "data-freshness-diary.json",
                         "zero-entry-board.json"):
                data = json.loads((lib / name).read_text())
                self.assertTrue(data["paper_only"], name)
            self.assertTrue(pack["dashboard_lines"])

    def test_candidate_diagnostics_sirf_ek_gate(self):
        # 220 band candles: seedha oopar trend, volume kam rakha
        # taake sirf volume gate rukay (baqi shartein jaanchi
        # jati hain, natija jo bhi ho failed list sach bataye).
        candles = []
        price = 100.0
        for i in range(230):
            price *= 1.001
            candles.append({"open": price, "high": price * 1.001,
                            "low": price * 0.999, "close": price,
                            "volume": 100.0,
                            "open_time_ms": i * 900_000})
        from paper_trade_bot.reset import _indicators
        indicators = _indicators(candles)
        out = candidate_diagnostics(candles, indicators, 229, 15,
                                    {}, entry_override=price)
        self.assertEqual(len(out), 2)
        for cand in out:
            self.assertIn("failed_gates", cand)
            self.assertEqual(cand["volume_hadd"], 3.0)
        # volume ratio 1.0 hai, hadd 3 se neechay: volume fail lazmi
        self.assertIn("volume", out[0]["failed_gates"])


if __name__ == "__main__":
    unittest.main()
