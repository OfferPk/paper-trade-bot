import unittest

from paper_trade_bot.candidate_trace_audit import (
    candidate_trace_matrix, scout_volume_cohort)


class CandidateTraceAuditTests(unittest.TestCase):
    def test_scout_cohorts_gate_unchanged(self):
        self.assertEqual(scout_volume_cohort(0.4), "very_low_below_0.5x")
        self.assertEqual(scout_volume_cohort(0.925), "low_0.5_0.99x")
        self.assertEqual(scout_volume_cohort(1.471), "moderate_1.0_1.49x")
        self.assertEqual(scout_volume_cohort(1.9),
                         "near_threshold_1.5_below_2x")
        self.assertEqual(scout_volume_cohort(2.0), "control_2x_plus")
        self.assertIsNone(scout_volume_cohort(None))

    def test_matrix_raw_effective_overlap_and_missing(self):
        out = candidate_trace_matrix([
            {"symbol": "WUSDT", "raw_score": 80.88,
             "effective_score": 75.0, "shadow_cap": 75.0,
             "regime": "choppy", "scout_volume_ratio": 1.471,
             "all_rejection_reasons": ["choppy", "scout_volume"],
             "event_id": "e1", "direction": "long"},
            {"symbol": "STARUSDT", "raw_score": 82.25,
             "effective_score": 82.25, "scout_volume_ratio": 0.925,
             "all_rejection_reasons": ["scout_volume"],
             "event_id": "e2", "direction": "long"},
            {},  # chautha candidate ghayb tafseel: guess nahi
        ])
        self.assertEqual(out["candidate_count"], 3)
        w = out["candidates"][0]
        self.assertEqual(w["raw_minus_effective"], 5.88)
        self.assertEqual(w["gates"]["choppy"], "fail")
        self.assertEqual(w["gates"]["scout_volume"], "fail")
        self.assertEqual(w["gates"]["friction"], "pass")
        missing = out["candidates"][2]
        self.assertIsNone(missing["symbol"])
        self.assertIsNone(missing["raw_minus_effective"])
        self.assertIsNone(missing["gates"]["choppy"])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(out["scout_gate_unchanged"], 2.0)
        self.assertIsNone(out["rule_change"])

    def test_event_clustering_counts_once(self):
        cand = {"symbol": "BANKUSDT", "raw_score": 83.05,
                "effective_score": 83.05, "event_id": "same",
                "direction": "long", "all_rejection_reasons": []}
        out = candidate_trace_matrix([dict(cand), dict(cand)])
        self.assertEqual(out["candidate_count"], 2)
        self.assertEqual(out["independent_events"], 1)


if __name__ == "__main__":
    unittest.main()
