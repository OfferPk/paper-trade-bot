import copy
import unittest

from paper_trade_bot.macro_scout_consolidated_audit import (
    macro_scout_consolidated_audit,
)


def rec(cid="mpon", symbol="MPONUSDT", ts="2026-12-28T14:58:00+05:00",
        score=87.80, friction=0.158):
    return {
        "signal_id": cid, "event_id": cid, "experiment_id": "exp1",
        "symbol": symbol, "direction": "long",
        "signal_timestamp": ts, "candle_close_timestamp": ts,
        "source_data_timestamp": ts,
        "raw_score": score, "effective_score": score,
        "volume_ratio": 1.068, "volume_baseline": "20d",
        "macro_inputs": {"btc": "bearish", "eth": "bearish",
                         "timestamp": ts},
        "macro_status": "bullish_0_of_2", "friction_r": friction,
        "primary_rejection_reason": "macro",
        "all_rejection_reasons": ["macro", "scout_volume"],
        "gate_config_hash": "abc", "strategy_version": "v1",
    }


class ConsolidatedAuditTests(unittest.TestCase):
    def test_mpon_jdon_same_episode_one_independent_event(self):
        out = macro_scout_consolidated_audit([
            rec(), rec("jdon", "JDONUSDT", score=87.20, friction=0.173)])
        self.assertEqual(out["independent_events"], 1)
        self.assertEqual(len(out["episode_clusters"]), 1)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["gate_change_allowed"])
        self.assertFalse(out["counterfactual_positive_proves_gate_wrong"])

    def test_primary_and_all_attribution_kept(self):
        out = macro_scout_consolidated_audit([
            rec(), rec("jdon", "JDONUSDT")])
        self.assertEqual(out["rejection_attribution"]["macro"],
                         {"primary": 2, "all": 2})
        self.assertEqual(out["rejection_attribution"]["scout_volume"],
                         {"primary": 0, "all": 2})

    def test_far_apart_signals_separate_events(self):
        out = macro_scout_consolidated_audit([
            rec(), rec("later", "JDONUSDT",
                       ts="2026-12-29T14:58:00+05:00")])
        self.assertEqual(out["independent_events"], 2)

    def test_missing_timestamp_never_merged_on_guess(self):
        bad = rec("jdon", "JDONUSDT")
        bad["signal_timestamp"] = None
        out = macro_scout_consolidated_audit([rec(), bad])
        self.assertEqual(out["independent_events"], 2)
        self.assertIn("jdon", out["uncertain_clustering_records"])
        self.assertTrue(out["unresolved_records"])

    def test_metrics_none_until_resolved_verified_fill(self):
        out = macro_scout_consolidated_audit([rec()])
        self.assertTrue(all(v is None for v in out["metrics"].values()))
        self.assertEqual(out["resolved_independent_events"], 0)

    def test_twelve_weeks_under_30_resolved_insufficient(self):
        out = macro_scout_consolidated_audit([rec()],
                                             observation_weeks=12)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_input_not_mutated(self):
        rows = [rec(), rec("jdon", "JDONUSDT")]
        snapshot = copy.deepcopy(rows)
        macro_scout_consolidated_audit(rows)
        self.assertEqual(rows, snapshot)


if __name__ == "__main__":
    unittest.main()
