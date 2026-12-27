import unittest
from paper_trade_bot.passed_signal_counterfactual_audit import (
    effective_80plus_audit, effective_signal_record, resolve_effective_record)

BASE = dict(signal_id="s1", experiment_id="e1", symbol="MEYUSDT",
            direction="short", signal_ts="2026-12-27T03:00:00+00:00",
            score=80.25, score_bucket="80-84", regime="trending",
            gate_config_hash="h1", passed_gates=["friction"],
            failed_gates=[], gate_result="PASSED",
            spread_r=0.01, slippage_r=0.02, fee_r=0.03, other_cost_r=0.0,
            scout_volume_ratio=10.0, scout_volume_status="PASS",
            hypothetical_fill_price=0.03, risk_price=0.001)

class Effective80(unittest.TestCase):
    def test_pass_and_rejected_both_audited(self):
        rej = dict(BASE, signal_id="s2", symbol="BTCMTUSDT",
                   gate_result="REJECTED", failed_gates=["friction"],
                   primary_rejection_reason="friction")
        out = effective_80plus_audit([BASE, rej])
        self.assertEqual((out["passed_count"], out["rejected_count"]), (1, 1))
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["ledger_touched"])

    def test_duplicate_signal_no_second_record(self):
        out = effective_80plus_audit([BASE, dict(BASE)])
        self.assertEqual(out["record_count"], 1)

    def test_same_event_repeated_signal(self):
        later = dict(BASE, signal_id="s9",
                     signal_ts="2026-12-27T05:00:00+00:00")
        out = effective_80plus_audit([BASE, later])
        self.assertEqual(out["independent_event_count"], 1)

    def test_missing_cost_total_and_net_none(self):
        rec = effective_signal_record(dict(BASE, spread_r=None))
        self.assertIsNone(rec["total_friction_r"])
        candles = [{"timestamp": "2026-12-28T03:00:00+00:00",
                    "close": 0.029, "complete": True}]
        done = resolve_effective_record(
            dict(rec, risk_price=0.001), candles,
            now="2026-12-28T04:00:00+00:00")
        self.assertIsNone(done["net_r"]["24h"])

    def test_future_timestamp_invalid(self):
        rec = effective_signal_record(
            BASE, now="2026-12-27T02:00:00+00:00")
        self.assertEqual(rec["resolver_status"], "INVALID")

    def test_limit_touch_without_price_not_fill(self):
        rec = effective_signal_record(
            dict(BASE, fill_status="FILLED", hypothetical_fill_price=None))
        self.assertEqual(rec["fill_status"], "PENDING")

    def test_partial_horizons_and_retry(self):
        rec = dict(effective_signal_record(BASE), risk_price=0.001)
        retry = resolve_effective_record(rec, [], api_error="rate_limit")
        self.assertEqual(retry["resolver_status"], "RETRY_PENDING")
        self.assertEqual(retry["data_gap_reason"], "GAP_RATE_LIMIT")
        candles = [{"timestamp": "2026-12-27T04:00:00+00:00",
                    "close": 0.0295, "complete": True}]
        part = resolve_effective_record(
            rec, candles, now="2026-12-27T04:30:00+00:00")
        self.assertEqual(part["horizons"]["1h"], "RESOLVED")
        self.assertEqual(part["horizons"]["4h"], "PENDING")
        self.assertEqual(part["data_gap_reason"], "GAP_HORIZON_NOT_COMPLETE")

    def test_missing_candle_data_gap_and_no_fill(self):
        rec = dict(effective_signal_record(BASE), risk_price=0.001)
        gap = resolve_effective_record(rec, [], now="2026-12-29T00:00:00+00:00")
        self.assertEqual(gap["resolver_status"], "DATA_GAP")
        nf = resolve_effective_record(
            dict(rec, fill_status="NO_FILL"), [],
            now="2026-12-29T00:00:00+00:00")
        self.assertEqual(nf["resolver_status"], "NO_FILL")
        self.assertFalse(nf["ledger_touched"])

if __name__ == "__main__":
    unittest.main()
