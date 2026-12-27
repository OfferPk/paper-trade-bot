"""Claude adaptive 2026-12-25 16:56 diagnostic tests.

Count reconciliation do khate (kul aur is-run) barabari,
attempted<due par wajah lazmi, timestamp tartib/boundary.
Qaida koi nahi badalta (80+, scout 2x, friction 0.20R).
"""
import unittest

from paper_trade_bot.diagnostics import (
    resolver_count_reconciliation, trade_timestamp_check)


class CountReconciliation(unittest.TestCase):
    def test_kul_barabar(self):
        r = resolver_count_reconciliation(
            total=138, resolved_total=1, pending=63,
            retryable=74, permanent=0)
        self.assertTrue(r["ok"])

    def test_kul_farq_pakra(self):
        # Claude ki misaal: 87 due, resolved 1 + gap 74 = 75,
        # 12 ka hisaab nahi — farq chhupta nahi.
        r = resolver_count_reconciliation(
            total=87, resolved_total=1, pending=0,
            retryable=74, permanent=0)
        self.assertFalse(r["ok"])
        self.assertIn("farq 12", r["violations"][0])

    def test_run_khata_barabar(self):
        r = resolver_count_reconciliation(
            total=50, resolved_total=14, pending=26,
            retryable=6, permanent=4, run_attempted=15,
            run_resolved=9, run_retryable=6, due=10)
        self.assertTrue(r["ok"])

    def test_attempted_due_se_kam_wajah_lazmi(self):
        r = resolver_count_reconciliation(
            total=138, resolved_total=1, pending=63,
            retryable=74, permanent=0, run_attempted=15,
            run_resolved=1, run_retryable=14, due=87)
        self.assertFalse(r["ok"])
        r2 = resolver_count_reconciliation(
            total=138, resolved_total=1, pending=63,
            retryable=74, permanent=0, run_attempted=15,
            run_resolved=1, run_retryable=14, due=87,
            shortfall_reason="batch_limit")
        self.assertTrue(r2["ok"])


class TimestampCheck(unittest.TestCase):
    def test_aero_tartib_saaf(self):
        r = trade_timestamp_check({
            "symbol": "AEROUSDT",
            "signal_at": "2026-12-25T16:00:00+05:00",
            "entry_at": "2026-12-25T16:57:52.602964+05:00",
            "created_at": "2026-12-25T16:57:52.602964+05:00"})
        self.assertTrue(r["ok"])

    def test_signal_boundary_na_ho_to_flag(self):
        r = trade_timestamp_check({
            "symbol": "X",
            "signal_at": "2026-12-25T16:57:31+05:00",
            "entry_at": "2026-12-25T16:57:52+05:00",
            "created_at": "2026-12-25T16:57:52+05:00"})
        self.assertFalse(r["ok"])


if __name__ == "__main__":
    unittest.main()
