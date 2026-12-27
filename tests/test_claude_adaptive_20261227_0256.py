"""Claude 2026-12-27 02:56 diagnostic tests (qaida nahi badalta)."""
import unittest

from paper_trade_bot.diagnostics import (canonical_r_consistency,
                                         extension_context_record,
                                         signal_level_record,
                                         sleeve_execution_record)


class SignalLevelRecordTest(unittest.TestCase):
    def test_me_one_signal_one_win_wallet_skip_not_outcome(self):
        rec = signal_level_record(
            "MEUSDT:1798323000000", "volume_lt_2:half_size",
            canonical_r=1.5,
            sleeves=[
                sleeve_execution_record("50x", True, size=18.617315,
                                        pnl_usdt=0.17277),
                sleeve_execution_record(
                    "wallet20", False,
                    skip_reason="fixed_ticket_cannot_half"),
            ])
        self.assertEqual(rec["outcome"], "win")
        self.assertTrue(rec["wallet_half_size_becomes_skip"])
        self.assertFalse(rec["combined_sleeve_net_reportable"])
        self.assertFalse(rec["sleeves"][1]["counts_as_outcome"])
        self.assertEqual(rec["sleeves"][1]["skip_reason"],
                         "fixed_ticket_cannot_half")

    def test_unresolved_no_outcome(self):
        rec = signal_level_record("X:1", "full")
        self.assertIsNone(rec["outcome"])


class CanonicalRConsistencyTest(unittest.TestCase):
    def test_same_signal_same_r_valid(self):
        out = canonical_r_consistency([
            signal_level_record("A:1", "full", canonical_r=-1.0),
            signal_level_record("A:1", "full", canonical_r=-1.0),
            signal_level_record("B:1", "full", canonical_r=None),
        ])
        self.assertTrue(out["valid"])
        self.assertEqual(out["signals_checked"], 1)

    def test_same_signal_two_r_invalid(self):
        out = canonical_r_consistency([
            signal_level_record("A:1", "full", canonical_r=-1.0),
            signal_level_record("A:1", "full", canonical_r=1.5),
        ])
        self.assertFalse(out["valid"])
        self.assertEqual(len(out["conflicts"]), 1)


class ExtensionContextTest(unittest.TestCase):
    def test_passive_bucket_never_blocks(self):
        out = extension_context_record(1.4)
        self.assertEqual(out["bucket"], "1.0-2.0")
        self.assertFalse(out["blocks_entry"])
        self.assertTrue(out["descriptive_only"])

    def test_none_no_bucket(self):
        self.assertIsNone(extension_context_record()["bucket"])


if __name__ == "__main__":
    unittest.main()
