"""Khuli trade diary tests — sirf report, qaida nahi badalta."""
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot import open_trade_diary as od

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 1, 17, 20, tzinfo=PKT)


def row(**kw):
    base = {
        "source": "danger_skills", "symbol": "XRPUSDT",
        "direction": "short", "timeframe_minutes": 60,
        "entry": 0.7437, "stop": 0.7538, "target": 0.71844,
        "margin": 20.0, "leverage": 5.0,
        "opened_at_pkt": "2026-12-31T21:01:08+05:00",
        "umar_minutes": 1219.0, "umar_ghantay": 20.32,
        "bacha_minutes": 1661.0, "risk_faasla_pct": 1.3584,
        "live_price": 0.7484, "live_halat": "live",
        "harkat_pct": -0.632, "unrealized_r": -0.4652,
        "unrealized_gross_pnl_farzi": -0.632,
        "stop_se_faasla_pct": 0.7219, "stop_se_faasla_r": 0.5348,
        "target_se_faasla_pct": 4.0028, "target_se_faasla_r": 2.9652,
        "khatra_label": "darmiyan",
    }
    base.update(kw)
    return base


def board(rows):
    return {"khuli_trades": rows, "data_quality": {}}


class OpenTradeDiaryTests(unittest.TestCase):
    def test_kharch_breakdown_notional_par(self):
        c = od.cost_estimate(20.0, 5.0, 480)
        self.assertEqual(c["notional_farzi"], 100.0)
        self.assertAlmostEqual(c["fee_andaza"], 0.1)
        self.assertAlmostEqual(c["slippage_andaza"], 0.04)
        self.assertAlmostEqual(c["funding_andaza"], 0.01)
        self.assertAlmostEqual(c["kul_kharch_andaza"], 0.15)
        self.assertAlmostEqual(c["breakeven_harkat_pct"], 0.15)
        self.assertIsNone(od.cost_estimate(None, 5.0, 60))

    def test_net_andaza_gross_minus_kharch(self):
        with tempfile.TemporaryDirectory() as td:
            d = od.build_diary(board([row()]), now=NOW,
                               events=Path(td) / "e.jsonl")
        r = d["khuli_trades"][0]
        self.assertAlmostEqual(
            r["unrealized_net_andaza"],
            -0.632 - r["kharch"]["kul_kharch_andaza"], places=5)
        self.assertLess(r["stop_par_net_andaza"],
                        r["unrealized_net_andaza"])
        self.assertGreater(r["target_par_net_andaza"], 0)
        self.assertEqual(r["umar_label"], "darmiyan")
        self.assertTrue(d["paper_only"])

    def test_ghanta_record_dedupe(self):
        with tempfile.TemporaryDirectory() as td:
            ev = Path(td) / "e.jsonl"
            d1 = od.build_diary(board([row()]), now=NOW, events=ev)
            d2 = od.build_diary(board([row()]), now=NOW, events=ev)
            d3 = od.build_diary(
                board([row(harkat_pct=0.5)]),
                now=NOW + timedelta(hours=1), events=ev)
        self.assertEqual(d1["is_ghantay_naya_record"], 1)
        self.assertEqual(d2["is_ghantay_naya_record"], 0)
        self.assertEqual(d3["is_ghantay_naya_record"], 1)
        self.assertEqual(d3["kul_record"], 2)
        self.assertAlmostEqual(
            d3["khuli_trades"][0]
            ["pehle_record_se_harkat_fark_pct"], 1.132, places=3)

    def test_data_gap_andaza_nahi(self):
        gap = row(live_price=None, live_halat="data_gap",
                  harkat_pct=None, unrealized_r=None,
                  unrealized_gross_pnl_farzi=None,
                  stop_se_faasla_pct=None, stop_se_faasla_r=None,
                  target_se_faasla_pct=None, target_se_faasla_r=None,
                  khatra_label="data_gap")
        with tempfile.TemporaryDirectory() as td:
            d = od.build_diary(board([gap]), now=NOW,
                               events=Path(td) / "e.jsonl")
        r = d["khuli_trades"][0]
        self.assertIsNone(r["unrealized_net_andaza"])
        self.assertIsNone(r["target_par_net_andaza"])
        self.assertIn("data_gap", od.trade_line(r))
        self.assertEqual(d["data_gap_wali"], 1)

    def test_khuli_nahi_aur_max_hold_qareeb(self):
        with tempfile.TemporaryDirectory() as td:
            d = od.build_diary(board([]), now=NOW,
                               events=Path(td) / "e.jsonl")
        self.assertEqual(d["kul_khuli"], 0)
        self.assertIn("khuli trade koi nahi",
                      "\n".join(od.report_lines(d)))
        r = od.enrich_row(row(bacha_minutes=30.0))
        self.assertEqual(r["umar_label"], "max_hold_qareeb")

    def test_snapshot_atomic_aur_report_satar(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "snap.json"
            # board seedha de kar snapshot raasta parkho
            diary = od.build_diary(board([row()]), now=NOW,
                                   events=Path(td) / "e.jsonl")
            import json
            target.write_text(json.dumps(diary), encoding="utf-8")
            loaded = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(loaded["kul_khuli"], 1)
        line = od.trade_line(diary["khuli_trades"][0])
        self.assertIn("XRPUSDT short", line)
        self.assertIn("kharch andaza", line)
        self.assertIn("target se", line)


if __name__ == "__main__":
    unittest.main()
