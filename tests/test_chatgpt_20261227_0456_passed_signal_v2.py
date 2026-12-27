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


def sig(sid, symbol, ts, raw, eff):
    return {
        "signal_id": sid, "symbol": symbol, "direction": "long",
        "timestamp": ts, "score": eff, "raw_score": raw,
        "effective_score": eff, "friction_r": 0.09,
        "scout_volume_ratio": 3.0, "volume_ratio": 3.0,
        "gate_config_version": "gates-v1", "cost_model_version": "cost-v1",
        "spread_r": 0.01, "slippage_r": 0.03, "fee_r": 0.05,
        "funding_r": 0.0,
    }


LIT = sig("sig-lit-0456", "LITUSDT", "2026-12-27T04:58:00+05:00", 88.0, 88.0)
PIE = sig("sig-pie-0256", "PIEVERSEUSDT", "2026-12-27T02:58:00+05:00", 87.4, 87.4)
QONE = sig("sig-qone-0256", "QONEUSDT", "2026-12-27T02:58:00+05:00", 81.6, 81.6)


class PassedSignalV2Tests(unittest.TestCase):
    def test_lit_pieverse_qone_one_versioned_pipeline(self):
        out = passed_signal_counterfactual_audit([LIT, PIE, QONE, dict(LIT)])
        self.assertEqual(out["record_count"], 3)
        self.assertEqual(out["independent_event_count"], 3)
        self.assertEqual(out["audit_pipeline_version"],
                         "passed-signal-audit-v2")
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["execution_performed"])
        self.assertFalse(out["ledger_touched"])

    def test_raw_effective_and_scout_fields_preserved(self):
        rec = passed_signal_record(sig("s1", "XUSDT",
                                       "2026-12-27T04:58:00+05:00", 86.0, 79.0))
        self.assertEqual(rec["raw_score"], 86.0)
        self.assertEqual(rec["effective_score"], 79.0)
        self.assertEqual(rec["scout_volume_ratio"], 3.0)
        self.assertEqual(rec["fill_status"], "PENDING")
        self.assertTrue(all(v is None for v in rec["net_r"].values()))

    def test_partial_fill_status_distinct_no_fabricated_pnl(self):
        s = dict(LIT, fill_status="PARTIAL_FILL")
        rec = passed_signal_record(s)
        self.assertEqual(rec["fill_status"], "PARTIAL_FILL")
        out = resolve_record(rec, [], now="2026-12-27T05:30:00+05:00")
        self.assertEqual(out["horizons"]["1h"], "PENDING")
        self.assertIsNone(out["net_r"]["1h"])

    def test_missing_cost_explicit_data_gap(self):
        s = dict(LIT, spread_r=None, fill_price=1.0, risk_price=0.02)
        rec = passed_signal_record(s)
        rec.update(fill_price=1.0, risk_price=0.02)
        candles = [{"timestamp": "2026-12-28T04:58:00+05:00", "close": 1.1}]
        out = resolve_record(rec, candles, now="2026-12-29T05:00:00+05:00")
        self.assertEqual(out["horizons"]["24h"], "DATA_GAP")
        self.assertIsNone(out["net_r"]["24h"])

    def test_future_candle_not_in_signal_features_and_immutable(self):
        original = copy.deepcopy(LIT)
        rec = passed_signal_record(LIT)
        rec.update(fill_price=1.0, risk_price=0.02)
        candles = [{"timestamp": "2026-12-27T05:58:00+05:00", "close": 99.0}]
        out = resolve_record(rec, candles, now="2026-12-27T05:30:00+05:00")
        self.assertEqual(out["raw_score"], original["raw_score"])
        self.assertEqual(LIT, original)
        self.assertEqual(out["horizons"]["1h"], "PENDING")

    def test_acceptance_tiers_and_observation_weeks(self):
        out = passed_signal_counterfactual_audit([LIT])
        self.assertEqual(out["acceptance_tiers"]["initial"], 50)
        self.assertEqual(out["acceptance_tiers"]["stronger"], 100)
        self.assertEqual(out["observation_weeks"],
                         {"minimum": 8, "review": 12})


if __name__ == "__main__":
    unittest.main()
