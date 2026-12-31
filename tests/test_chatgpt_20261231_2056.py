"""ChatGPT 2026-12-31 20:56 diagnostic tests (qaida nahi badalta)."""
import unittest

from paper_trade_bot.candidate_trace_audit import (
    scout_volume_rejection_vs_pass_quality_audit as audit)


def _rec(eid, ratio, net24, decision="rejected", **kw):
    rec = {
        "event_id": eid, "episode_id": eid, "symbol": "SOLUSDT",
        "direction": "long", "regime": "trending",
        "scout_volume_ratio": ratio,
        "hypothetical_fill_status": "FILLED",
        "net_r_1h": net24, "net_r_4h": net24, "net_r_24h": net24,
        "final_decision": decision,
    }
    rec.update(kw)
    return rec


class VsPassAuditTest(unittest.TestCase):
    def test_pass_group_separate_from_bands(self):
        out = audit([_rec("a", 1.2, -0.5),
                     _rec("b", 2.5, 1.0, decision="dry_run_pass")])
        self.assertEqual(
            out["groups"]["moderate_1.0_1.49x"]["independent_events"], 1)
        self.assertEqual(
            out["groups"]["all_gates_pass"]["independent_events"], 1)
        self.assertEqual(
            out["groups"]["all_gates_pass"]["horizons"]["24h"]
            ["expectancy_net_r"], 1.0)
        self.assertIsNone(out["rule_change"])
        self.assertEqual(out["scout_gate_unchanged"], 2.0)

    def test_duplicate_and_clustered_counted_once(self):
        out = audit([_rec("a", 0.3, 0.2), _rec("a", 0.3, 0.2),
                     _rec("c", 0.3, 0.9, episode_id="a")])
        self.assertEqual(out["duplicate_events_skipped"], 1)
        self.assertEqual(out["clustered_overlaps_skipped"], 1)
        self.assertEqual(out["unique_events"], 1)

    def test_no_fill_and_delayed_not_timely_evidence(self):
        out = audit([
            _rec("a", 1.7, 5.0, hypothetical_fill_status="NO_FILL"),
            _rec("b", 1.7, 5.0, delayed=True)])
        group = out["groups"]["near_threshold_1.5_below_2x"]
        self.assertEqual(group["horizons"]["24h"]["resolved"], 0)
        self.assertIsNone(group["horizons"]["24h"]["expectancy_net_r"])
        self.assertEqual(out["delayed_excluded_from_timely"], 1)

    def test_missing_horizon_none_and_insufficient(self):
        out = audit([_rec("a", 0.8, None, net_r_1h=None)])
        group = out["groups"]["low_0.5_0.99x"]
        self.assertIsNone(group["horizons"]["1h"]["expectancy_net_r"])
        self.assertEqual(group["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(group["exploratory_target"], 50)


if __name__ == "__main__":
    unittest.main()
