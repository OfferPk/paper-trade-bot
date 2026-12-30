import copy, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.diagnostics import macro_scout_joint_bottleneck_validation_v1 as audit

def rec(sid, **kw):
    base = {"signal_id": sid, "event_id": "ev-" + sid, "score": 84.55,
            "macro_status": "FAIL", "volume_ratio": 1.22, "friction_r": 0.141,
            "stop_cap_status": "PASS", "rejection_reasons": ["macro", "scout_volume"],
            "signal_timestamp": "2026-12-30T04:57:00+05:00", "candle_complete": True,
            "horizons": {"1h": {"status": "PENDING", "fill_status": None}}}
    base.update(kw); return base

class TestMacroScoutJoint(unittest.TestCase):
    def test_joint_counts_one_event_labels_separate(self):
        out = audit([rec("near"), rec("zec", event_id="ev-near")])
        self.assertEqual(out["joint_macro_scout_events"], 1)
        self.assertEqual(out["records"][0]["rejection_reasons"],
                         ["macro", "scout_volume"])
    def test_macro_fail_good_volume_still_rejected(self):
        out = audit([rec("a", volume_ratio=4.5, rejection_reasons=[])])
        self.assertEqual(out["records"][0]["decision"], "REJECTED")
        self.assertFalse(out["records"][0]["joint_macro_scout"])
    def test_future_incomplete_rejected(self):
        out = audit([rec("a", signal_timestamp="2026-12-30T06:00:00+05:00"),
                     rec("b", candle_complete=False)],
                    now="2026-12-30T05:00:00+05:00")
        self.assertEqual(out["records"][0]["status"], "REJECTED_FUTURE")
        self.assertEqual(out["records"][1]["status"], "REJECTED_INCOMPLETE_CANDLE")
    def test_no_fill_no_pnl_horizons_separate(self):
        out = audit([rec("a", horizons={
            "1h": {"status": "RESOLVED", "fill_status": "NO_FILL",
                   "net_r": 1.0, "mfe_r": 2.0, "mae_r": -1.0},
            "24h": {"status": "PENDING", "fill_status": None}})])
        h = out["records"][0]["horizons"]
        self.assertIsNone(h["1h"]["net_r"]); self.assertIsNone(h["1h"]["mfe_r"])
        self.assertEqual(h["24h"]["status"], "PENDING")
    def test_duplicate_signal_no_double_pnl(self):
        out = audit([rec("a"), rec("a")])
        self.assertEqual(out["records"][1]["status"], "DUPLICATE_SIGNAL")
        self.assertEqual(out["joint_macro_scout_events"], 1)
    def test_cost_mismatch_blocks_net(self):
        out = audit([rec("a", costs={"entry_fee_r": 0.1, "exit_fee_r": 0.1,
                                      "slippage_r": 0.05, "spread_r": 0.0,
                                      "total_r": 0.5},
                         horizons={"1h": {"status": "RESOLVED",
                                          "fill_status": "FILLED",
                                          "net_r": 1.0}})])
        self.assertFalse(out["records"][0]["cost_reconciliation_ok"])
        self.assertIsNone(out["records"][0]["horizons"]["1h"]["net_r"])
    def test_insufficient_and_no_gate_change_input_unchanged(self):
        rows = [rec("a", event_id=None)]; snap = copy.deepcopy(rows)
        out = audit(rows)
        self.assertEqual(rows, snap)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["gate_change_allowed"])
        self.assertEqual(out["execution"], "NONE")

if __name__ == "__main__":
    unittest.main()
