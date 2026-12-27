import copy
import unittest
from paper_trade_bot.dry_run_audit import (
    build_signal_audit_record, dry_run_isolation_ok, ledger_snapshot)

class DryRunAuditTests(unittest.TestCase):
    def test_audit_record_fields_and_hash(self):
        r = build_signal_audit_record({"asset": "CCUSDT", "score": 80.5})
        self.assertEqual(r["asset"], "CCUSDT")
        self.assertEqual(r["decision"], "DRY_RUN_PASS")
        self.assertIsNone(r["friction_R"])  # ghayb data andaza nahi
        self.assertEqual(len(r["record_hash"]), 64)
        r2 = build_signal_audit_record({"asset": "CCUSDT", "score": 80.5})
        self.assertEqual(r["record_hash"], r2["record_hash"])

    def test_dry_run_isolation(self):
        acct = {"cash": 9.890435, "open_trade": None,
                "closed_trades": [{"pnl": 1}] * 6}
        before = copy.deepcopy(acct)
        build_signal_audit_record({"asset": "CCUSDT"})
        self.assertTrue(dry_run_isolation_ok(before, acct))
        changed = copy.deepcopy(acct); changed["cash"] = 9.0
        self.assertFalse(dry_run_isolation_ok(before, changed))
        self.assertEqual(ledger_snapshot(acct),
                         {"balance": 9.890435, "open_count": 0, "closed_count": 6})

if __name__ == "__main__":
    unittest.main()
