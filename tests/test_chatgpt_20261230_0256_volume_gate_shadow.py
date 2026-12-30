import copy, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.diagnostics import volume_gate_shadow_validation_v1 as audit

def rec(sid, **kw):
    base = {"signal_id": sid, "event_id": "ev-" + sid, "volume_ratio": 3.70,
            "macro_status": "FAIL", "friction_r": 0.105,
            "stop_cap_status": "PASS", "rejection_reasons": ["macro"],
            "signal_timestamp": "2026-12-30T02:57:00+05:00",
            "candle_complete": True,
            "horizons": {"1h": {"status": "PENDING", "fill_status": None}}}
    base.update(kw); return base

class TestVolumeGateShadow(unittest.TestCase):
    def test_boundary_299_vs_300(self):
        out = audit([rec("a", volume_ratio=2.99), rec("b", volume_ratio=3.00)])
        self.assertEqual(out["records"][0]["volume_band"], "2.00-2.99")
        self.assertEqual(out["records"][1]["volume_band"], "3.00-3.99")
    def test_macro_fail_high_volume_still_rejected(self):
        out = audit([rec("folks", volume_ratio=4.50)])
        self.assertEqual(out["records"][0]["decision"], "REJECTED")
        self.assertIn("macro", out["records"][0]["rejection_reasons"])
    def test_friction_and_stop_cap_enforced(self):
        out = audit([rec("wfi", friction_r=0.547, macro_status="PASS",
                         rejection_reasons=[]),
                     rec("based", stop_cap_status="FAIL", macro_status="PASS",
                         rejection_reasons=[])])
        self.assertIn("friction", out["records"][0]["rejection_reasons"])
        self.assertIn("stop_cap", out["records"][1]["rejection_reasons"])
    def test_duplicate_signal_and_event_not_independent(self):
        out = audit([rec("a"), rec("a"), rec("b", event_id="ev-a")])
        self.assertEqual(out["records"][1]["status"], "DUPLICATE_SIGNAL")
        self.assertEqual(out["volume_bands"]["3.00-3.99"], 1)
    def test_future_and_incomplete_rejected(self):
        out = audit([rec("a", signal_timestamp="2026-12-30T04:00:00+05:00"),
                     rec("b", candle_complete=False)],
                    now="2026-12-30T03:00:00+05:00")
        self.assertEqual(out["records"][0]["status"], "REJECTED_FUTURE")
        self.assertEqual(out["records"][1]["status"],
                         "REJECTED_INCOMPLETE_CANDLE")
    def test_no_fill_no_mfe_mae_and_horizons_separate(self):
        out = audit([rec("a", horizons={
            "1h": {"status": "RESOLVED", "fill_status": "NO_FILL",
                   "net_r": 1.0, "mfe_r": 2.0, "mae_r": -1.0},
            "4h": {"status": "PENDING", "fill_status": None}})])
        h = out["records"][0]["horizons"]
        self.assertIsNone(h["1h"]["net_r"]); self.assertIsNone(h["1h"]["mfe_r"])
        self.assertEqual(h["4h"]["status"], "PENDING")
    def test_insufficient_data_and_no_gate_change(self):
        rows = [rec("a")]; snap = copy.deepcopy(rows)
        out = audit(rows)
        self.assertEqual(rows, snap)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["gate_change_allowed"])
        self.assertEqual(out["execution"], "NONE")

if __name__ == "__main__":
    unittest.main()
