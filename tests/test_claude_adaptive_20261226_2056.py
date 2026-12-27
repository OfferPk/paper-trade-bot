"""Claude 2026-12-26 20:56 diagnostic tests (qaida nahi badalta)."""
import unittest
from datetime import datetime, timezone

from paper_trade_bot.diagnostics import dry_run_decision, entry_context_tags


class EntryContextTagsTest(unittest.TestCase):
    def test_qone_rsi_tag(self):
        out = entry_context_tags(rsi=90.82)
        self.assertEqual(out["tags"], ["rsi_ge_80", "rsi_ge_89"])
        self.assertTrue(out["diagnostic_only"])

    def test_tao_obv_red_tags(self):
        out = entry_context_tags(rsi=60, obv_weak=True,
                                 last_candle_red=True)
        self.assertEqual(out["tags"], ["obv_weak", "last_candle_red"])

    def test_no_tags(self):
        self.assertEqual(entry_context_tags(rsi=79.9)["tags"], [])


class DryRunDecisionTest(unittest.TestCase):
    def setUp(self):
        self.until = datetime(2026, 12, 27, 0, 0, tzinfo=timezone.utc)

    def test_cooldown_blocks_before_boundary(self):
        now = datetime(2026, 12, 26, 23, 59, 59, tzinfo=timezone.utc)
        out = dry_run_decision(now, self.until, ["QONEUSDT", "TAOUSDT"])
        self.assertEqual(out["blocked_by"], "cooldown")
        self.assertFalse(out["would_open"])
        self.assertIsNone(out["chosen"])
        self.assertEqual(len(out["others"]), 2)

    def test_allowed_at_boundary_both_shown(self):
        out = dry_run_decision(self.until, self.until,
                               ["QONEUSDT", "TAOUSDT"])
        self.assertIsNone(out["blocked_by"])
        self.assertTrue(out["would_open"])
        self.assertEqual(out["chosen"], "QONEUSDT")
        self.assertEqual(out["others"][0]["symbol"], "TAOUSDT")
        self.assertTrue(out["others"][0]["reason"])

    def test_no_gates_pass(self):
        out = dry_run_decision(self.until, None, [])
        self.assertFalse(out["would_open"])
        self.assertIsNone(out["chosen"])


if __name__ == "__main__":
    unittest.main()
