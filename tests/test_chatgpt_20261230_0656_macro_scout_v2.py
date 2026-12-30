import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.diagnostics import macro_scout_joint_bottleneck_validation_v2 as audit

def rec(sid, **kw):
    base = {"signal_id": sid, "event_id": "ev-" + sid, "score": 86.0,
            "macro_status": "FAIL", "volume_ratio": 0.572, "friction_r": 0.135,
            "funding_status": "FAIL", "rejection_reasons": ["macro", "scout_volume"],
            "signal_timestamp": "2026-12-30T06:57:00+05:00", "candle_complete": True,
            "horizons": {"1h": {"status": "PENDING", "fill_status": None}}}
    base.update(kw); return base

class TestV2(unittest.TestCase):
    def test_funding_label_and_one_event(self):
        out = audit([rec("pha"), rec("brl", event_id="ev-pha")])
        self.assertIn("funding", out["records"][0]["rejection_reasons"])
        self.assertEqual(out["joint_macro_scout_events"], 1)
        self.assertEqual(out["funding_label_events"], 1)
    def test_open_aero_excluded_from_closed_stats(self):
        out = audit([rec("pha")], closed_trades=[
            {"symbol": "ETHUSDT", "status": "CLOSED", "pnl": 1.0},
            {"symbol": "AEROUSDT", "status": "OPEN", "pnl": 5.0}])
        self.assertEqual(out["closed_trade_stats"],
                         {"closed": 1, "win": 1, "lose": 0, "open_excluded": 1})
    def test_duplicate_resolver_no_double_pnl(self):
        h = {"1h": {"status": "RESOLVED", "fill_status": "FILLED", "net_r": 1.0}}
        out = audit([rec("a", horizons=h), rec("a", horizons=h)])
        self.assertEqual(out["records"][1]["status"], "DUPLICATE_SIGNAL")
    def test_no_gate_change(self):
        out = audit([rec("pha")])
        self.assertEqual(out["qaida_tabdeeli"], "NONE")
        self.assertFalse(out["gate_change_allowed"])
        self.assertEqual(out["execution"], "NONE")

if __name__ == "__main__":
    unittest.main()
