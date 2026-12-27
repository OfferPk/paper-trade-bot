"""Gemini Agent 1 2026-12-25 13:56 diagnostic: risk_cap_reason
label (RUNE intended 0.0991 actual 0.0466). Sizing qaida nahi
badalta, sirf wajah record hoti hai."""
import unittest

from paper_trade_bot.dream import risk_cap_reason


class RiskCapReasonTests(unittest.TestCase):
    def test_none_when_risk_qty_smallest(self):
        self.assertEqual(risk_cap_reason(5.0, 100.0, 50.0), "none")

    def test_position_cap_tier_half(self):
        # RUNE jaisi candidate trade: cap sab se chhota
        self.assertEqual(
            risk_cap_reason(12.0, 15.0, 5.1, "candidate"),
            "position_cap_tier_half")

    def test_position_cap_plain(self):
        self.assertEqual(
            risk_cap_reason(12.0, 15.0, 5.1, "tier1"), "position_cap")

    def test_cash_cap(self):
        self.assertEqual(
            risk_cap_reason(12.0, 3.0, 5.1, "tier1"), "cash_cap")


if __name__ == "__main__":
    unittest.main()
