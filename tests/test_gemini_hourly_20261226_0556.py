import sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.diagnostics import session_block_tag, summarize_resolved_buckets
class TestGemini0556(unittest.TestCase):
    def test_session_block_pkt(self):
        self.assertEqual(session_block_tag("2026-12-26T05:09:53+05:00")["session_block_pkt"], "00-06")
        self.assertEqual(session_block_tag("2026-12-26T13:00:00+05:00")["session_block_pkt"], "12-18")
        self.assertIsNone(session_block_tag("bad")["session_block_pkt"])
    def test_summarize_dedupe_and_data_gap(self):
        recs=[{"bucket":"rejected","symbol":"TIAUSDT","status":"resolved","resolved_at":"2026-12-26T01:00:00+05:00","net_r":1.0},
              {"bucket":"rejected","symbol":"TIAUSDT","status":"resolved","resolved_at":"2026-12-26T02:00:00+05:00","net_r":-1.0},
              {"bucket":"rejected","symbol":"TAOUSDT","status":"data_gap","resolved_at":"2026-12-26T03:00:00+05:00","net_r":5.0}]
        b=summarize_resolved_buckets(recs)["buckets"]["rejected"]
        self.assertEqual((b["resolved_count"],b["independent_count"],b["data_gap"],b["win_rate"]),(2,1,1,1.0))
if __name__=="__main__": unittest.main()
