import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.diagnostics import high_score_zero_pass_root_cause_audit_v1 as audit

def cand(**kw):
    base = {"symbol": "NEARUSDT", "direction": "long",
            "timestamp": "2027-01-01T12:57:00+05:00",
            "config_version": "bc4bc20", "raw_score": 85.60,
            "shadow_cap": None, "friction_r": 0.126, "volume_ratio": 1.725,
            "failed_gates": ["scout_volume"],
            "score_components": {"trend": 25}}
    base.update(kw); return base

class TestHighScoreZeroPass(unittest.TestCase):
    def test_multiple_failed_gates_preserved(self):
        r = audit([cand(failed_gates=["friction", "scout_volume", "macro"])])
        self.assertEqual(r["records"][0]["failed_gates"],
                         ["friction", "scout_volume", "macro"])
        self.assertEqual(r["gate_failure_counts_overlap"],
                         {"friction": 1, "scout_volume": 1, "macro": 1})
        self.assertEqual(r["unique_candidates"], 1)
    def test_duplicate_rescan_one_event(self):
        r = audit([cand(event_id="e1"), cand(event_id="e1")])
        self.assertEqual((r["unique_candidates"], r["duplicates_skipped"]), (1, 1))
    def test_shadow_cap_never_overwrites_raw(self):
        r = audit([cand(raw_score=91.33, shadow_cap=75.0,
                        failed_gates=["choppy", "scout_volume"])])
        row = r["records"][0]
        self.assertEqual((row["raw_score"], row["effective_score"]), (91.33, 75.0))
    def test_missing_data_never_pass(self):
        r = audit([cand(friction_r=None, failed_gates=[])])
        self.assertTrue(r["records"][0]["data_gap"])
        self.assertFalse(r["records"][0]["passed_all_gates"])
    def test_near_attribution_friction_pass_volume_fail(self):
        row = audit([cand()])["records"][0]
        self.assertTrue(row["gate_status"]["friction"])
        self.assertFalse(row["gate_status"]["scout_volume"])
    def test_deterministic_hash(self):
        self.assertEqual(audit([cand()])["audit_hash"],
                         audit([cand()])["audit_hash"])
    def test_ledger_untouched_counterfactual_separate(self):
        r = audit([cand()])
        self.assertEqual(r["ledger_mutations"], 0)
        self.assertEqual(r["records"][0]["record_kind"],
                         "counterfactual_diagnostic")
        self.assertEqual(r["execution"], "NONE")
        self.assertEqual(r["rule_change"], "NONE")
    def test_zero_pass_verdict(self):
        r = audit([cand(), cand(symbol="DEODUSDT", raw_score=88.40,
                                friction_r=0.312, volume_ratio=1.023,
                                failed_gates=["friction", "scout_volume"])])
        self.assertEqual(r["passed_all_gates"], 0)
        self.assertEqual(r["verdict"], "ZERO_PASS_GATES_HELD")

if __name__ == "__main__":
    unittest.main()
