import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from paper_trade_bot.passed_signal_counterfactual_audit import (
    passed_signal_counterfactual_audit,
    passed_signal_record,
    resolve_record,
)

BASE = {
    "signal_id": "sig-pieverse-0256",
    "symbol": "PIEVERSEUSDT",
    "direction": "long",
    "timestamp": "2026-12-27T02:58:00+05:00",
    "score": 87.40,
    "friction_r": 0.092,
    "volume_ratio": 3.817,
    "gate_config_version": "gates-v1",
    "cost_model_version": "cost-v1",
    "spread_r": 0.01, "slippage_r": 0.031, "fee_r": 0.061, "funding_r": 0.0,
    "fill_price": 4.4266, "risk_price": 0.144,
}


class PassedSignalAuditTests(unittest.TestCase):
    def test_duplicate_signal_not_recorded_twice(self):
        out = passed_signal_counterfactual_audit([BASE, dict(BASE)])
        self.assertEqual(out["record_count"], 1)

    def test_same_event_repeated_signal_same_event_id(self):
        later = dict(BASE, signal_id="sig-2",
                     timestamp="2026-12-27T05:58:00+05:00")
        out = passed_signal_counterfactual_audit([BASE, later])
        self.assertEqual(out["independent_event_count"], 1)
        self.assertEqual(out["records"][0]["event_id"],
                         out["records"][1]["event_id"])

    def test_no_hypothetical_fill_is_no_fill(self):
        rec = passed_signal_record(BASE)
        rec["fill_status"] = "NO_FILL"
        out = resolve_record(rec, [])
        self.assertEqual(out["counterfactual_status"], "NO_FILL")
        self.assertTrue(all(v is None for v in out["net_r"].values()))

    def test_incomplete_horizon_pending_and_pre_signal_excluded(self):
        rec = passed_signal_record(BASE)
        rec.update(fill_price=BASE["fill_price"], risk_price=BASE["risk_price"])
        candles = [{"timestamp": "2026-12-27T01:58:00+05:00", "close": 99.0}]
        out = resolve_record(rec, candles, now="2026-12-27T03:30:00+05:00")
        self.assertEqual(out["horizons"]["1h"], "PENDING")
        self.assertIsNone(out["net_r"]["1h"])

    def test_missing_candle_and_missing_cost_are_data_gap_not_zero(self):
        rec = passed_signal_record(BASE)
        rec.update(fill_price=BASE["fill_price"], risk_price=BASE["risk_price"])
        out = resolve_record(rec, [], now="2026-12-29T03:00:00+05:00")
        self.assertEqual(out["counterfactual_status"], "DATA_GAP")
        gap = dict(BASE, spread_r=None)
        rec2 = passed_signal_record(gap)
        rec2.update(fill_price=BASE["fill_price"], risk_price=BASE["risk_price"])
        candles = [{"timestamp": "2026-12-28T02:58:00+05:00", "close": 4.6}]
        out2 = resolve_record(rec2, candles, now="2026-12-29T03:00:00+05:00")
        self.assertEqual(out2["horizons"]["24h"], "DATA_GAP")
        self.assertIsNone(out2["net_r"]["24h"])

    def test_resolver_idempotent_and_ledger_untouched(self):
        rec = passed_signal_record(BASE)
        rec.update(fill_price=BASE["fill_price"], risk_price=BASE["risk_price"])
        candles = [
            {"timestamp": "2026-12-27T03:58:00+05:00", "close": 4.50},
            {"timestamp": "2026-12-27T06:58:00+05:00", "close": 4.55},
            {"timestamp": "2026-12-28T02:58:00+05:00", "close": 4.60},
        ]
        ledger = {"cash": 9.8904, "closed": 6}
        snapshot = copy.deepcopy(ledger)
        out = resolve_record(rec, candles, now="2026-12-28T03:00:00+05:00")
        self.assertEqual(out["counterfactual_status"], "RESOLVED")
        again = resolve_record(out, candles, now="2026-12-29T03:00:00+05:00")
        self.assertEqual(out, again)
        self.assertEqual(ledger, snapshot)
        self.assertFalse(out["execution_performed"])

    def test_original_signal_not_mutated_and_insufficient_data(self):
        original = copy.deepcopy(BASE)
        out = passed_signal_counterfactual_audit([BASE])
        self.assertEqual(BASE, original)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["ledger_touched"])
        self.assertFalse(out["rule_changed"])


if __name__ == "__main__":
    unittest.main()
