import copy, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.diagnostics import (
    direction_and_gate_precedence_integrity_audit_v1 as audit)

def cand(**kw):
    base = {"symbol": "BSBUSDT", "direction": "short",
            "timestamp": "2027-01-01T14:57:00+05:00",
            "raw_score": 81.45, "shadow_cap": None, "failed_gates": []}
    base.update(kw); return base

class TestDirectionGatePrecedence(unittest.TestCase):
    def test_short_not_eligible_in_long_only(self):
        row = audit([cand()])["records"][0]
        self.assertFalse(row["direction_eligible"])
        self.assertFalse(row["eligible"])
        self.assertEqual(row["rejection_reason"],
                         "direction_ineligible_long_only")
    def test_high_score_never_bypasses_direction(self):
        row = audit([cand(raw_score=99.0, volume_ratio=5.195)])["records"][0]
        self.assertFalse(row["eligible"])
        self.assertIn("direction", row["failed_gates"])
    def test_shadow_cap_preserves_raw_and_buckets(self):
        row = audit([cand(symbol="WUSDT", direction="long", raw_score=88.67,
                          shadow_cap=75.0,
                          failed_gates=["choppy", "scout_volume"])])["records"][0]
        self.assertEqual((row["raw_score"], row["effective_score"]), (88.67, 75.0))
        self.assertEqual((row["raw_score_bucket"],
                          row["effective_score_bucket"]), ("85-89", "70-79"))
        self.assertFalse(row["eligible"])
    def test_multiple_failed_gates_preserved_one_candidate(self):
        r = audit([cand(symbol="XEFUSDT", direction="long",
                        failed_gates=["friction", "scout_volume", "macro"])])
        self.assertEqual(r["records"][0]["failed_gates"],
                         ["friction", "scout_volume", "macro"])
        self.assertEqual(r["unique_candidates"], 1)
        self.assertEqual(r["gate_failure_counts_overlap"],
                         {"friction": 1, "scout_volume": 1, "macro": 1})
    def test_duplicate_signal_no_duplicate_event(self):
        r = audit([cand(event_id="e1"), cand(event_id="e1")])
        self.assertEqual((r["unique_candidates"], r["duplicates_skipped"],
                          r["independent_events"]), (1, 1, 1))
    def test_overlap_clustering_deterministic(self):
        rows = [cand(event_id="a", cluster_id="c1"),
                cand(event_id="b", cluster_id="c1"),
                cand(event_id="c", symbol="NEARUSDT", direction="long",
                     cluster_id="c2", failed_gates=["scout_volume"])]
        r1, r2 = audit(rows), audit(list(reversed(rows)))
        self.assertEqual(r1["independent_events"], 2)
        self.assertEqual(sorted(x["cluster_id"] for x in r1["records"]),
                         sorted(x["cluster_id"] for x in r2["records"]))
    def test_input_and_ledger_unchanged(self):
        rows = [cand()]
        before = copy.deepcopy(rows)
        r = audit(rows)
        self.assertEqual(rows, before)
        self.assertEqual(r["ledger_mutations"], 0)
        self.assertEqual(r["execution"], "NONE")
        self.assertEqual(r["rule_change"], "NONE")
    def test_rerun_same_result_and_zero_unexplained(self):
        rows = [cand(claimed_eligible=False),
                cand(symbol="NEARUSDT", direction="long", raw_score=81.20,
                     failed_gates=["scout_volume"], claimed_eligible=False)]
        r1, r2 = audit(rows), audit(rows)
        self.assertEqual(r1["audit_hash"], r2["audit_hash"])
        self.assertEqual(r1["unexplained_mismatch_count"], 0)
        self.assertEqual(r1["verdict"], "DIRECTION_GATE_PRECEDENCE_OK")

if __name__ == "__main__":
    unittest.main()
