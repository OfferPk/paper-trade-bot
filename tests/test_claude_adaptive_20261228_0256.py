import unittest
from paper_trade_bot.diagnostics import trade_list_reconciliation

ROWS = [
    {"symbol": "BTCUSDT", "gross_pnl": 1.5, "costs": 0.5},
    {"symbol": "BTCUSDT", "gross_pnl": -1.0, "costs": 0.5},
    {"symbol": "ETHUSDT", "gross_pnl": 2.0, "costs": 0.5},
]

class TradeListReconciliationTest(unittest.TestCase):
    def test_match_allows_aa(self):
        r = trade_list_reconciliation(
            ROWS, {"closed": 3, "win": 2, "lose": 1, "gross_pnl": 2.5},
            {"BTCUSDT": {"closed": 2, "win": 1, "lose": 1, "gross_pnl": 0.5}})
        self.assertTrue(r["reconciles"]); self.assertTrue(r["aa_may_proceed"])

    def test_coin_mismatch_named_and_blocks_aa(self):
        r = trade_list_reconciliation(
            ROWS, {"closed": 597, "win": 225, "lose": 372},
            {"ETHUSDT": {"closed": 68, "win": 21}})
        self.assertFalse(r["aa_may_proceed"])
        self.assertTrue(any(m["scope"] == "ETHUSDT" for m in r["mismatches"]))

    def test_empty_rows_do_not_reconcile(self):
        r = trade_list_reconciliation([], {"closed": 597})
        self.assertFalse(r["reconciles"])

if __name__ == "__main__":
    unittest.main()
