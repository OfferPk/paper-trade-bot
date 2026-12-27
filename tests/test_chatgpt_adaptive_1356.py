"""ChatGPT 2026-12-25 13:56 diagnostic: DATA_GAP trace/state
machine + RUNE gate-consistency audit. Koi gate/risk qaida nahi
badalta, entry/stop/target retrospective tabdeel nahi hotay."""
import unittest
from datetime import datetime, timezone

from paper_trade_bot.dream import (
    build_data_gap_trace, gate_consistency_audit,
    resolver_state_transition, select_gap_representatives)

NOW = datetime(2026, 12, 25, 13, 56, tzinfo=timezone.utc)
REC = {"symbol": "ETHUSDT", "recorded_at": NOW.isoformat(),
       "signal_id": "sig1", "event_id": "ev1",
       "data_gap_reason": "missing_bars"}


class ChatGpt1356Tests(unittest.TestCase):
    def test_trace_fields_and_no_fake_values(self):
        trace = build_data_gap_trace(REC, 4, timeframe="1m",
                                     returned_candle_count=0)
        self.assertEqual(trace["failure_code"], "GAP_NO_CANDLE_DATA")
        self.assertEqual(trace["expected_candle_count"], 240)
        self.assertEqual(trace["missing_candle_count"], 240)
        # jo data record mein nahi, woh None — andaza nahi
        self.assertIsNone(trace["api_response_status"])
        self.assertIsNone(trace["first_candle_ts"])
        self.assertFalse(trace["bulk_retry_allowed"])
        self.assertFalse(trace["gate_change_allowed"])

    def test_state_machine(self):
        self.assertEqual(resolver_state_transition(
            "PENDING", "horizon_incomplete"), "PENDING")
        self.assertEqual(resolver_state_transition(
            "PENDING", "api_failure"), "RETRY_PENDING")
        self.assertEqual(resolver_state_transition(
            "RETRY_PENDING", "api_failure",
            retries_exhausted=True), "DATA_GAP")
        self.assertEqual(resolver_state_transition(
            "VALIDATE", "invalid_ohlcv"), "INVALID")
        self.assertEqual(resolver_state_transition(
            "VALIDATE", "valid_complete"), "RESOLVED")
        # resolved dobara resolve nahi hota (duplicate rok)
        self.assertEqual(resolver_state_transition(
            "RESOLVED", "valid_complete"), "RESOLVED")

    def test_representatives(self):
        old = {**REC, "signal_id": "old",
               "recorded_at": "2026-12-24T00:00:00+00:00"}
        new = {**REC, "signal_id": "new"}
        reps = select_gap_representatives([new, old])
        self.assertEqual(reps["oldest"]["signal_id"], "old")
        self.assertEqual(reps["newest"]["signal_id"], "new")
        self.assertFalse(reps["bulk_retry_allowed"])

    def test_rune_gate_audit(self):
        rune = {"symbol": "RUNEUSDT", "score": 88.5,
                "signal_ts": NOW.isoformat(),
                "macd_histogram": -0.00011,
                "macd_histogram_candle_ts": NOW.isoformat(),
                "hh_hl_status": "absent", "gate_passed": True}
        # MACD/HH-HL sirf scoring features hon to pass consistent
        # magar missing confirmation note hoga
        audit = gate_consistency_audit(
            rune, hard_gates={"score_80", "friction_0.20R",
                              "scout_volume_2x", "regime_not_choppy"})
        self.assertEqual(audit["verdict"],
                         "PASS_WITH_MISSING_CONFIRMATION")
        self.assertFalse(audit["entry_modified"])
        # agar MACD hard gate hota to yehi pass mismatch hai
        audit2 = gate_consistency_audit(
            rune, hard_gates={"macd_positive", "hh_hl"})
        self.assertEqual(audit2["verdict"], "GATE_CONFIG_MISMATCH")
        self.assertFalse(audit2["gate_change_allowed"])
        # signal ke baad ka MACD timestamp = look-ahead mismatch
        late = {**rune, "macd_histogram_candle_ts":
                "2026-12-25T14:56:00+00:00"}
        self.assertEqual(gate_consistency_audit(
            late, hard_gates=set())["verdict"],
            "GATE_CONFIG_MISMATCH")


if __name__ == "__main__":
    unittest.main()
