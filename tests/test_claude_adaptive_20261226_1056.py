import unittest
from paper_trade_bot.diagnostics import parity_verdict

ROW = {"trade_id": "T1",
       "ledger": {"exit_reason": "target", "exit_at": "2026-12-26T00:00:00+00:00",
                  "exit_price": 110.0, "pnl": 0.5},
       "replay": {"state": "resolved", "exit_reason": "target",
                  "exit_at": "2026-12-26T00:00:00+00:00",
                  "exit": 110.0, "pnl": 0.5},
       "entry_raw": 100.0, "entry_candle": {"low": 99.0, "high": 101.0}}

class ParityVerdictTest(unittest.TestCase):
    def test_pass_sirf_tamam_match(self):
        out = parity_verdict([ROW], ledger_cash=10.5)
        self.assertTrue(out["pass"]); self.assertEqual(out["matched"], 1)
    def test_data_gap_pass_nahi(self):
        row = {**ROW, "replay": {"state": "data_gap"}}
        out = parity_verdict([row], ledger_cash=10.5)
        self.assertFalse(out["pass"])
        self.assertIn("data_gap", out["rows"][0]["mismatch_reasons"])
    def test_entry_candle_se_bahar(self):
        out = parity_verdict([{**ROW, "entry_raw": 102.0}], ledger_cash=10.5)
        self.assertFalse(out["pass"])
    def test_cash_barbari_lazmi(self):
        out = parity_verdict([ROW], ledger_cash=9.890435)
        self.assertFalse(out["pass"]); self.assertFalse(out["cash_ok"])

if __name__ == "__main__":
    unittest.main()
