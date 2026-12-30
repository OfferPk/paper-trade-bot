import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.diagnostics import macro_scout_joint_rejection_reconciliation_v3 as audit

def rec(sid, **kw):
    base = {"signal_id": sid, "event_id": "ev-" + sid, "score": 85.75,
            "macro_status": "FAIL", "volume_ratio": 0.872, "friction_r": 0.399,
            "rejection_reasons": ["macro", "scout_volume", "friction"],
            "signal_timestamp": "2026-12-30T08:57:00+05:00", "candle_complete": True,
            "gate_trace": {"macro": "FAIL"},
            "horizons": {"1h": {"status": "PENDING"}, "4h": {"status": "DATA_GAP", "net_r": 1.0},
                         "24h": {"status": "RESOLVED", "fill_status": "NO_FILL", "net_r": 2.0}}}
    base.update(kw); return base

class TestV3(unittest.TestCase):
    def test_labels_and_statuses(self):
        out = audit([rec("ozo"), rec("near", event_id="ev-ozo")])
        self.assertTrue(out["records"][0]["labels"]["combined_macro_scout"])
        self.assertEqual(out["joint_macro_scout_events"], 1)
        h = out["records"][0]["horizons"]
        self.assertEqual(h["4h"]["counterfactual_status"], "INCOMPLETE_DATA")
        self.assertIsNone(h["4h"]["net_r"]); self.assertIsNone(h["24h"]["net_r"])
        self.assertEqual(out["acceptance"]["false_resolutions_incomplete_candles"], 0)
    def test_open_aero_separate_and_ledger(self):
        out = audit([rec("ozo")], closed_trades=[{"status": "OPEN", "symbol": "AEROUSDT", "pnl": 5.0}],
                    paper_ledger={"closed": 0})
        self.assertEqual(out["closed_trade_stats"]["open_excluded"], 1)
        self.assertTrue(out["acceptance"]["ledger_reconciled"])
    def test_no_gate_change(self):
        out = audit([rec("ozo")])
        self.assertEqual((out["qaida_tabdeeli"], out["execution"]), ("NONE", "NONE"))
        self.assertFalse(out["gate_change_allowed"])

if __name__ == "__main__":
    unittest.main()
