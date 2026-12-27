import unittest
from paper_trade_bot.diagnostics import (
    gate_attribution_audit, resolver_failure_breakdown,
    cohort_evidence_label)

class ChatGpt20261226Tests(unittest.TestCase):
    def test_gate_audit_one_signal_many_reasons(self):
        out = gate_attribution_audit([
            {"signal_id": "s1", "event_id": "e1", "symbol": "USELESSUSDT",
             "score": 83.72, "regime": "choppy",
             "rejection_reasons": ["choppy", "friction"]},
            {"signal_id": "s1", "event_id": "e1", "symbol": "USELESSUSDT",
             "score": 83.72, "rejection_reasons": ["choppy"]},
            {"signal_id": "s2", "event_id": "e1", "symbol": "SIRENUSDT",
             "score": 80.25, "scout_ratio": 1.438,
             "rejection_reasons": ["scout_volume"]}])
        self.assertEqual(out["signals"], 2)
        self.assertEqual(out["independent_events"], 1)
        self.assertEqual(len(out["violations"]), 1)
        self.assertEqual(out["rows"][0]["primary_rejection"], "choppy")
        self.assertEqual(out["rows"][1]["counterfactual_status"]["24H"],
                         "PENDING")

    def test_resolver_breakdown_insufficient_below_95(self):
        recs = ([{"status": "resolved"}] * 8
                + [{"seq_status": "data_gap_retry",
                    "gap_code": "empty_response",
                    "timestamp": "2026-12-25T00:00", "signal_id": "a",
                    "source": "mexc"},
                   {"seq_status": "data_gap_retry",
                    "gap_code": "range_not_covered",
                    "timestamp": "2026-12-26T00:00", "signal_id": "b"}])
        out = resolver_failure_breakdown(recs)
        self.assertEqual(out["data_gap"], 2)
        self.assertEqual(out["completeness_pct"], 80.0)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(out["representatives"]["oldest"], "a")
        self.assertEqual(out["representatives"]["source_likely"], "a")

    def test_cohort_labels(self):
        self.assertEqual(cohort_evidence_label(5)["label"],
                         "INSUFFICIENT_DATA")
        self.assertEqual(cohort_evidence_label(25, weeks=12)["label"],
                         "INSUFFICIENT_DATA")
        self.assertEqual(cohort_evidence_label(100)["label"],
                         "stronger_validation")
        self.assertTrue(cohort_evidence_label(300)
                        ["chief_approval_still_required"])

if __name__ == "__main__":
    unittest.main()
