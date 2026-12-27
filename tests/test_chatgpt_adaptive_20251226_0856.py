import unittest
from paper_trade_bot.diagnostics import rejection_opportunity_attribution

class TestAttribution(unittest.TestCase):
    def test_cohorts_overlap_and_events(self):
        recs=[
         {"symbol":"AAA","event_id":"scan:1","status":"resolved","reject_reasons":["regime choppy","friction 0.24R"]},
         {"symbol":"AAA","event_id":"scan:1","status":"tracking","reject_reasons":["scout shart: volume 2 guna se kam"]},
         {"symbol":"BBB","recorded_at":"2026-12-26T08:57:00+05:00","status":"tracking","seq_status":"resolved","block_reasons":["stop_cap"]},
        ]
        out=rejection_opportunity_attribution(recs,[{"status":"closed"},{"status":"expired_no_fill"},{"status":"tracking"}])
        self.assertEqual(out["total"],3); self.assertEqual(out["resolved"],2)
        self.assertEqual(out["independent_events"],2)
        self.assertEqual(out["cohorts"]["multiple"]["records"],1)
        self.assertEqual(out["cohorts"]["scout_volume"]["records"],1)
        self.assertEqual(out["friction_pullback"]["other"],1)
        self.assertEqual(out["verdict"],"INSUFFICIENT_DATA")
        self.assertTrue(out["diagnostic_only"])
    def test_empty(self):
        out=rejection_opportunity_attribution([])
        self.assertEqual(out["total"],0); self.assertIsNone(out["resolution_pct"])
if __name__=="__main__": unittest.main()
