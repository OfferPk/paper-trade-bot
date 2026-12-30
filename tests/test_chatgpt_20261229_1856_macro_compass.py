import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.macro_compass_point_in_time_consistency import (
    audit_macro_compass_consistency)


def rec(sid, **kw):
    base = {"signal_id": sid, "symbol": sid + "USDT", "direction": "long",
            "score": 90.20, "macro_status": "FAIL",
            "signal_timestamp": "2026-12-29T18:57:00+05:00",
            "compass_timestamp": "2026-12-29T18:57:00+05:00",
            "candidate_gate_timestamp": "2026-12-29T18:57:00+05:00",
            "compass_bullish_count": 0, "btc_eth_confirmation": "0/2",
            "compass_config_version": "macro-v1",
            "candidate_config_version": "macro-v1",
            "replay_macro_status": "FAIL",
            "friction_r": 0.152, "scout_volume_ratio": 1.45}
    base.update(kw)
    return base


AGT = rec("agt")
FARTCOIN = rec("fartcoin", score=88.25, friction_r=None,
               scout_volume_ratio=0.562)
PENDLE = rec("pendle", score=80.00, friction_r=None,
             scout_volume_ratio=0.228)


class TestMacroCompassConsistency(unittest.TestCase):
    def test_today_three_consistent_macro_fail(self):
        out = audit_macro_compass_consistency([AGT, FARTCOIN, PENDLE])
        self.assertEqual(out["consistent"], 3)
        self.assertEqual(out["quarantined"], 0)

    def test_missing_friction_not_recorded_not_invented(self):
        out = audit_macro_compass_consistency([FARTCOIN, PENDLE])
        for row in out["records"]:
            self.assertEqual(row["friction_r"], "NOT_RECORDED")

    def test_future_compass_or_gate_mismatch_quarantined(self):
        out = audit_macro_compass_consistency([
            rec("a", compass_timestamp="2026-12-29T19:00:00+05:00"),
            rec("b", candidate_gate_timestamp="2026-12-29T19:00:00+05:00")])
        self.assertEqual(out["gate_decision_mismatch"], 2)
        self.assertEqual(out["quarantined"], 2)

    def test_config_version_mismatch(self):
        out = audit_macro_compass_consistency(
            [rec("a", candidate_config_version="macro-v2")])
        self.assertEqual(out["records"][0]["macro_consistency_verdict"],
                         "GATE_DECISION_MISMATCH")

    def test_missing_confirmation_never_bullish_pass(self):
        out = audit_macro_compass_consistency([rec(
            "a", macro_status="PASS", replay_macro_status="PASS",
            btc_eth_confirmation=None)])
        self.assertEqual(out["gate_decision_mismatch"], 1)

    def test_compass_unavailable_data_insufficient(self):
        out = audit_macro_compass_consistency(
            [rec("a", compass_timestamp=None, compass_bullish_count=None)])
        self.assertEqual(out["data_insufficient"], 1)
        self.assertEqual(out["quarantined"], 0)

    def test_replay_mismatch_and_retroactive_ignored(self):
        out = audit_macro_compass_consistency([
            rec("a", replay_macro_status="PASS"),
            rec("b", revised_macro_status="PASS")])
        self.assertEqual(out["gate_decision_mismatch"], 1)
        self.assertEqual(
            out["records"][1]["original_macro_status_preserved"], "FAIL")
        self.assertEqual(out["records"][1]["macro_status"], "FAIL")

    def test_input_immutable_no_gate_change(self):
        rows = [copy.deepcopy(AGT)]
        snapshot = copy.deepcopy(rows)
        out = audit_macro_compass_consistency(rows)
        self.assertEqual(rows, snapshot)
        self.assertEqual(out["execution"], "NONE")
        self.assertFalse(out["gate_change_allowed"])
        self.assertEqual(out["qaida_tabdeeli"], "NONE")


if __name__ == "__main__":
    unittest.main()
