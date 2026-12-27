import sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.diagnostics import (
    resolver_run_invariants, challenge_parity_rows)


class TestResolverRunInvariants(unittest.TestCase):
    def test_ok_run(self):
        r = resolver_run_invariants(
            due_before_ids=[1, 2, 3], attempted_ids=[1, 2],
            run_resolved=1, run_retryable=1, run_permanent=0,
            run_quarantine=0, resolved_total_before=10,
            resolved_total_after=11, total=20, pending=5,
            retryable=3, permanent=1, quarantine=0, due_after=2)
        self.assertTrue(r["ok"], r)

    def test_attempted_bahar_violation(self):
        r = resolver_run_invariants(
            due_before_ids=[1], attempted_ids=[1, 9],
            run_resolved=2, run_retryable=0, run_permanent=0,
            run_quarantine=0, resolved_total_before=0,
            resolved_total_after=2, total=2, pending=0,
            retryable=0, permanent=0, quarantine=0, due_after=-1)
        self.assertFalse(r["ok"])


class TestChallengeParity(unittest.TestCase):
    def test_parity_row(self):
        rows = challenge_parity_rows([{
            "symbol": "XUSDT", "exit_at": "t",
            "exit_reason": "stop-loss", "pnl": -0.1,
            "r_multiple": -1.0, "actual_risk": 0.1,
            "partial_exits": [{"pnl": -0.1}]}])
        self.assertTrue(rows[0]["ok"])

    def test_parity_farq_pakra(self):
        rows = challenge_parity_rows([{
            "symbol": "XUSDT", "exit_at": "t",
            "exit_reason": "stop-loss", "pnl": -0.1,
            "r_multiple": -1.0, "actual_risk": 0.1,
            "partial_exits": [{"pnl": -0.05}]}])
        self.assertFalse(rows[0]["ok"])


if __name__ == "__main__":
    unittest.main()
