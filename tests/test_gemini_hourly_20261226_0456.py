import sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.diagnostics import (summarize_resolved_buckets,
    cross_ex_reason, quarantined_ticker_mismatch)
class TestGemini0456(unittest.TestCase):
    def test_same_symbol_duplicates_within_4h_count_once(self):
        recs=[{"bucket":"rejected","symbol":"TIAUSDT","status":"resolved","net_r":1.0,"resolved_at":"2026-12-26T01:00:00+05:00"},
              {"bucket":"rejected","symbol":"TIAUSDT","status":"resolved","net_r":1.0,"resolved_at":"2026-12-26T02:00:00+05:00"},
              {"bucket":"rejected","symbol":"TIAUSDT","status":"resolved","net_r":-1.0,"resolved_at":"2026-12-26T06:00:00+05:00"}]
        r=summarize_resolved_buckets(recs)["buckets"]["rejected"]
        self.assertEqual((r["resolved_count"],r["independent_count"]),(3,2))
    def test_data_gap_excluded_from_denominator(self):
        recs=[{"bucket":"scout","symbol":"A","status":"data_gap"},
              {"bucket":"scout","symbol":"B","status":"resolved","net_r":2.0,"resolved_at":"2026-12-26T01:00:00+05:00"}]
        r=summarize_resolved_buckets(recs)["buckets"]["scout"]
        self.assertEqual((r["data_gap"],r["independent_count"],r["win_rate"]),(1,1,1.0))
    def test_ticker_mismatch_and_cross_ex_reason(self):
        self.assertTrue(quarantined_ticker_mismatch(2.65,0.50)["quarantined_ticker_mismatch"])
        self.assertFalse(quarantined_ticker_mismatch(100,99)["quarantined_ticker_mismatch"])
        self.assertEqual(cross_ex_reason({"reason":"okx instrument nahi"}),"not_listed_external")
        self.assertEqual(cross_ex_reason({"confirm_price":1.1,"spread_pct":2.0}),"signal_disagreed")
if __name__=="__main__": unittest.main()
