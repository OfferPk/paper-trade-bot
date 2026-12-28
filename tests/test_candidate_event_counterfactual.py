import unittest

from paper_trade_bot.candidate_event_counterfactual import (
    candidate_event_counterfactual_ledger, candidate_record,
    resolve_horizon)


def cand(cid, symbol, result, reasons=None, event="e1"):
    return {"candidate_id": cid, "signal_id": "s-" + cid,
            "event_id": event, "experiment_id": "exp1",
            "symbol": symbol, "direction": "long",
            "signal_timestamp": "2026-12-28T02:57:00+05:00",
            "raw_score": 90.0, "effective_score": 90.0,
            "gate_config_hash": "cfg", "gate_result": result,
            "primary_rejection_reason": (reasons or [None])[0],
            "all_rejection_reasons": reasons or [],
            "volume_ratio": 2.5, "friction_r": 0.1,
            "funding_rate": 0.0001, "cross_exchange_status": "ok",
            "source_data_timestamp": "2026-12-28T02:57:00+05:00",
            "candle_close_timestamp": "2026-12-28T02:00:00+05:00",
            "resolver_version": "v1"}


FIVE = [cand("c1", "BANKUSDT", "DRY_RUN_PASS"),
        cand("c2", "EVAAUSDT", "DRY_RUN_PASS"),
        cand("c3", "LITUSDT", "REJECTED", ["scout_volume"]),
        cand("c4", "PUMPUSDT", "REJECTED",
             ["funding", "poc_overextended", "hh_hl_missing"]),
        cand("c5", "ULTIMAUSDT", "REJECTED",
             ["scout_volume", "friction"])]


class CandidateEventCounterfactualTest(unittest.TestCase):
    def test_five_candidates_preserved_not_entries(self):
        out = candidate_event_counterfactual_ledger(FIVE)
        self.assertEqual(out["unique_candidates"], 5)
        self.assertEqual(out["by_gate_result"],
                         {"DRY_RUN_PASS": 2, "REJECTED": 3})
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        rec = candidate_record(FIVE[3])
        self.assertEqual(len(rec["all_rejection_reasons"]), 3)
        self.assertFalse(rec["counts_as_entry"])
        self.assertFalse(rec["counts_in_win_loss"])

    def test_missing_fields_none_not_zero(self):
        rec = candidate_record({"candidate_id": "x", "symbol": "AAA"})
        self.assertIsNone(rec["friction_r"])
        self.assertIsNone(rec["funding_rate"])

    def test_duplicate_candidate_counted_once(self):
        out = candidate_event_counterfactual_ledger(FIVE + [FIVE[0]])
        self.assertEqual(out["observations"], 6)
        self.assertEqual(out["unique_candidates"], 5)
        self.assertEqual(out["duplicate_observations"], 1)

    def test_same_event_one_independent_sample(self):
        out = candidate_event_counterfactual_ledger(FIVE)
        self.assertEqual(out["independent_events"], 1)

    def test_uncertain_clustering_not_forced(self):
        rows = [dict(FIVE[0], event_id=None)]
        out = candidate_event_counterfactual_ledger(rows)
        self.assertEqual(out["independent_events"], 0)
        self.assertEqual(out["event_cluster_uncertain"], 1)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_limit_touch_is_not_fill(self):
        rec = candidate_record(FIVE[0])
        out = resolve_horizon(rec, "1H", fill_evidence="limit_touch_only",
                              gross_r=2.0, cost_r=0.1)
        self.assertEqual(out["counterfactual_status"]["1H"], "NO_FILL")
        self.assertIsNone(out["horizon_results"]["1H"]["net_r"])
        self.assertEqual(rec["counterfactual_status"]["1H"], "PENDING")

    def test_resolver_statuses_and_idempotent(self):
        rec = candidate_record(FIVE[0])
        self.assertEqual(resolve_horizon(
            rec, "1H", horizon_complete=False
        )["counterfactual_status"]["1H"], "PENDING")
        self.assertEqual(resolve_horizon(
            rec, "1H", fetch_failed=True
        )["counterfactual_status"]["1H"], "RETRY_PENDING")
        self.assertEqual(resolve_horizon(
            rec, "1H", data_missing=True
        )["counterfactual_status"]["1H"], "DATA_GAP")
        done = resolve_horizon(rec, "4H", fill_evidence="verified",
                               gross_r=1.0, cost_r=0.2)
        self.assertAlmostEqual(done["horizon_results"]["4H"]["net_r"], 0.8)
        again = resolve_horizon(done, "4H", fill_evidence="verified",
                                gross_r=9.0, cost_r=0.2)
        self.assertEqual(again, done)


if __name__ == "__main__":
    unittest.main()
