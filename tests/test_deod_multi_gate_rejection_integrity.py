import unittest

from paper_trade_bot.diagnostics import (
    deod_multi_gate_rejection_integrity_audit_v1 as audit)


def rec(**over):
    base = {
        "signal_id": "s-deod", "event_id": "e-deod", "symbol": "DEODUSDT",
        "score": 82.40,
        "score_components": {"trend": 25, "momentum": 14, "volume": 10,
                             "structure": 18, "volatility": 15},
        "friction_r": 0.262, "fees_r": 0.175, "slippage_r": 0.087,
        "volume_ratio": 1.022,
        "volume_baseline_as_of": "2027-01-01T08:57:00+05:00",
        "macro_pass": False, "macro_reason": "BTC/ETH macro filter fail",
        "macro_data_as_of": "2027-01-01T08:57:00+05:00",
        "signal_time": "2027-01-01T08:57:00+05:00",
        "candle_complete": True,
    }
    base.update(over)
    return base


class DeodMultiGateTest(unittest.TestCase):
    def test_deod_three_gates_proven(self):
        out = audit([rec()], now="2027-01-01T09:00:00+05:00")
        row = out["records"][0]
        self.assertEqual(sorted(row["failed_gates"]),
                         ["friction_max_0_20r", "macro",
                          "scout_volume_min_2x"])
        self.assertTrue(row["rejection_proven"])
        self.assertEqual(row["status"], "REJECTED_COUNTERFACTUAL_ONLY")
        self.assertIsNone(row["net_r"])
        self.assertEqual(out["verdict"], "REJECTION_INTEGRITY_PROVEN")
        self.assertEqual(out["rule_change"], "NONE")
        self.assertEqual(out["ledger_mutations"], 0)

    def test_friction_mismatch_not_proven(self):
        out = audit([rec(friction_r=0.19)], now="2027-01-01T09:00:00+05:00")
        self.assertIn("friction_mismatch", out["records"][0]["issues"])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_volume_baseline_after_signal_invalid(self):
        out = audit([rec(volume_baseline_as_of="2027-01-01T09:30:00+05:00")],
                    now="2027-01-01T10:00:00+05:00")
        self.assertIn("volume_baseline_after_signal",
                      out["records"][0]["issues"])

    def test_macro_reason_missing_not_proven(self):
        out = audit([rec(macro_reason=None)], now="2027-01-01T09:00:00+05:00")
        self.assertIn("macro_reason_missing", out["records"][0]["issues"])
        self.assertFalse(out["records"][0]["rejection_proven"])

    def test_duplicate_event_counted_once(self):
        out = audit([rec(), rec()], now="2027-01-01T09:00:00+05:00")
        self.assertEqual(out["counted_events"], 1)
        self.assertEqual(out["duplicates_skipped"], 1)

    def test_missing_components_insufficient(self):
        out = audit([rec(score_components=None)],
                    now="2027-01-01T09:00:00+05:00")
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_input_not_mutated(self):
        r = rec()
        audit([r], now="2027-01-01T09:00:00+05:00")
        self.assertEqual(r["friction_r"], 0.262)
        self.assertNotIn("gates", r)

    def test_all_pass_no_rejection_claim(self):
        out = audit([rec(friction_r=0.10, fees_r=0.07, slippage_r=0.03,
                         volume_ratio=2.5, macro_pass=True)],
                    now="2027-01-01T09:00:00+05:00")
        self.assertEqual(out["records"][0]["failed_gates"], [])
        self.assertEqual(out["records"][0]["status"], "NO_GATE_FAILED")


if __name__ == "__main__":
    unittest.main()
