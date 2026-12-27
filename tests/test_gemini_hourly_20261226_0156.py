import sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.diagnostics import symbol_reentry_tags, ticker_mismatch_tag

class TestGemini0156(unittest.TestCase):
    def test_reentry_within_30m(self):
        closed=[{"symbol":"FETUSDT","exit_at":"2026-12-26T01:47:00+05:00","pnl":-0.2}]
        t=symbol_reentry_tags(closed,"FETUSDT","2026-12-26T01:49:00+05:00")
        self.assertEqual(t["minutes_since_last_symbol_sl"],2.0)
        self.assertTrue(t["is_reentry_within_30m"]); self.assertTrue(t["diagnostic_only"])
    def test_ticker_mismatch(self):
        t=ticker_mismatch_tag("LITUSDT",2.61,0.743)
        self.assertTrue(t["quarantined_ticker_mismatch"]); self.assertGreater(t["cross_diff_pct"],25)
        self.assertFalse(ticker_mismatch_tag("BTCUSDT",100,100.1)["quarantined_ticker_mismatch"])
if __name__=="__main__": unittest.main()
