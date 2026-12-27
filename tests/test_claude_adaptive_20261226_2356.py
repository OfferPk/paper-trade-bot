"""Claude 2026-12-26 23:56 diagnostic tests (qaida nahi badalta)."""
import unittest

from paper_trade_bot.diagnostics import (entry_context_tags,
                                         learning_gate_shadow_record)


class RsiGe89TagTest(unittest.TestCase):
    def test_qone_rsi_89_36_both_tags(self):
        out = entry_context_tags(rsi=89.35737592099916)
        self.assertEqual(out["tags"], ["rsi_ge_80", "rsi_ge_89"])
        self.assertTrue(out["diagnostic_only"])

    def test_rsi_85_only_80_tag(self):
        self.assertEqual(entry_context_tags(rsi=85)["tags"], ["rsi_ge_80"])

    def test_rsi_none_no_tags(self):
        self.assertEqual(entry_context_tags()["tags"], [])


class LearningGateShadowTest(unittest.TestCase):
    def test_blocked_needs_virtual_resolve(self):
        out = learning_gate_shadow_record("block")
        self.assertTrue(out["valid"])
        self.assertTrue(out["virtual_resolve_required"])
        self.assertFalse(out["resolved"])
        self.assertIsNone(out["full_size_r"])

    def test_half_size_full_size_r_kept(self):
        out = learning_gate_shadow_record("half_size", realized_r=-1.0,
                                          size_fraction=0.5)
        self.assertEqual(out["full_size_r"], -1.0)
        self.assertEqual(out["usdt_effect_fraction_of_full"], 0.5)
        self.assertFalse(out["virtual_resolve_required"])

    def test_unknown_action_invalid(self):
        self.assertFalse(learning_gate_shadow_record("skip")["valid"])


if __name__ == "__main__":
    unittest.main()
