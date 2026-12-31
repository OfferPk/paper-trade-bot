import unittest
from paper_trade_bot.diagnostics import (
    dry_run_pass_rejection_transition_audit_v1 as audit)

NOW = "2026-12-30T15:00:00+05:00"
def rec(**kw):
    base = {"event_id": "e1", "symbol": "ARTXUSDT",
            "signal_time": "2026-12-30T14:57:00+05:00",
            "candle_complete": True, "score": 89.40, "rsi": 77.27,
            "volume_ratio": 2.309, "friction_r": 0.102,
            "macro_status": "PASS", "gate_config_version": "v1",
            "gates": {"scout_volume": "PASS", "friction": "PASS"}}
    base.update(kw); return base

class TestAudit(unittest.TestCase):
    def test_pass_unexecuted_no_ledger(self):
        row = audit([rec()], now=NOW)["records"][0]
        self.assertEqual(row["status"], "DRY_RUN_PASS_UNEXECUTED")
        self.assertEqual(row["execution"], "NONE")
        self.assertIsNone(row["ledger_pnl"])
    def test_near_transition_trace_preserves_previous(self):
        row = audit([rec(symbol="NEARUSDT", previous_status="DRY_RUN_PASS",
                         volume_ratio=1.214,
                         gates={"scout_volume": "FAIL"})], now=NOW)["records"][0]
        self.assertEqual(row["status"], "REJECTED")
        self.assertEqual(row["transition_from"], "DRY_RUN_PASS")
        self.assertEqual(row["gate_fail"], ["scout_volume"])
    def test_duplicate_event_counted_once_snapshot_immutable(self):
        r = rec(); out = audit([r, dict(r)], now=NOW)
        self.assertEqual(out["counted"], 1)
        self.assertEqual(out["records"][1]["status"], "DUPLICATE")
        out["records"][0]["snapshot"]["score"] = 0
        self.assertEqual(r["score"], 89.40)
    def test_no_fill_and_delayed_bucket_separate(self):
        out = audit([rec(status="NO_FILL", counterfactual_net_r=5.0),
                     rec(event_id="e2", symbol="AEROUSDT",
                         delayed_tag="delayed_signal",
                         counterfactual_net_r=4.576311)], now=NOW)
        self.assertIsNone(out["records"][0]["counterfactual_net_r"])
        self.assertEqual(out["records"][1]["evidence_bucket"], "delayed_signal")
    def test_future_incomplete_rejected_and_verdict(self):
        out = audit([rec(signal_time="2027-01-01T00:00:00+05:00"),
                     rec(event_id="e2", candle_complete=False)], now=NOW)
        self.assertEqual(out["counted"], 0)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(out["rule_change"], "NONE")

if __name__ == "__main__":
    unittest.main()
