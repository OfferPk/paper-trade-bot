import copy, unittest
from src.paper_trade_bot.diagnostics import (
    gate_pass_candidate_execution_reconciliation_v1 as audit)

def cand(symbol, status, reason, note=False, passed=True):
    return {"signal_id": symbol + "-1", "event_id": symbol + "-e",
            "symbol": symbol, "timestamp": "2027-01-01T17:03+05:00",
            "raw_score": 84.0, "gates_pass": passed,
            "gate_trace": ["friction:PASS", "scout_volume:PASS"],
            "final_status": status, "final_reason": reason,
            "dry_run_execute_note": note, "actual_execution": False}

class TestGatePassReconciliation(unittest.TestCase):
    def three(self):
        return [cand("NEARUSDT", "DRY_RUN_PASS", "execute note", True),
                cand("FILUSDT", "OBSERVATION", "observation only"),
                cand("XUSDT", "CAPACITY_BLOCKED", "capacity")]
    def test_three_pass_stays_three(self):
        r = audit(self.three(), expected_gates_pass=3)
        self.assertEqual(r["gates_pass_count"], 3)
        self.assertEqual(r["verdict"], "RECONCILED")
    def test_only_near_execute_note(self):
        r = audit(self.three(), 3)
        self.assertEqual(r["dry_run_execute_note_count"], 1)
        self.assertEqual(sorted(r["gates_pass_without_execute_note"]),
                         ["FILUSDT", "XUSDT"])
    def test_pass_is_not_executed(self):
        r = audit(self.three(), 3)
        self.assertEqual(r["actual_execution_count"], 0)
        self.assertEqual(r["ledger_mutations"], 0)
    def test_missing_status_flagged(self):
        rows = self.three(); rows[1]["final_status"] = None
        r = audit(rows, 3)
        self.assertEqual(r["verdict"], "UNEXPLAINED_MISMATCH")
    def test_missing_reason_flagged(self):
        rows = self.three(); rows[2]["final_reason"] = None
        self.assertGreater(audit(rows, 3)["unexplained_mismatch_count"], 0)
    def test_duplicate_skipped_once(self):
        rows = self.three() + [self.three()[0]]
        r = audit(rows, 3)
        self.assertEqual((r["unique_candidates"], r["duplicates_skipped"]), (3, 1))
    def test_count_mismatch_flagged(self):
        self.assertEqual(audit(self.three(), 2)["verdict"],
                         "UNEXPLAINED_MISMATCH")
    def test_input_unchanged_and_deterministic(self):
        rows = self.three(); before = copy.deepcopy(rows)
        a, b = audit(rows, 3), audit(rows, 3)
        self.assertEqual(rows, before)
        self.assertEqual(a["audit_hash"], b["audit_hash"])
        self.assertEqual(a["rule_change"], "NONE")

if __name__ == "__main__":
    unittest.main()
