import unittest
from paper_trade_bot.rejected_80plus_gate_attribution import (
    rejected_80plus_gate_attribution, rejected_80plus_record)

BASE = dict(signal_ts="2026-12-27T09:57:00+00:00", direction="long",
            regime="ranging", strategy_version="dream-v1",
            gate_config_hash="h1",
            source_data_ts="2026-12-27T09:57:00+00:00")


def cand(sid, symbol, raw, eff, reasons, friction=None, vol=None, **kw):
    return dict(BASE, signal_id=sid, symbol=symbol, raw_score=raw,
                effective_score=eff, all_rejection_reasons=reasons,
                primary_rejection_reason=reasons[0],
                friction_r=friction, scout_volume_ratio=vol, **kw)


TODAY = [
    cand("s1", "BTCUSDT", 87.85, 87.85, ["friction"], 0.363, 1.704),
    cand("s2", "ETHUSDT", 85.45, 85.45, ["friction"], 0.357, 2.468),
    cand("s3", "BNBUSDT", 96.25, 96.25, ["friction"], 0.456, 2.704),
    cand("s4", "XRPUSDT", 86.53, 75.00, ["choppy", "friction"], 0.335, 1.452,
         regime="choppy"),
    cand("s5", "INJUSDT", 87.85, 87.85, ["friction"], 0.214, 3.085),
    cand("s6", "TAOUSDT", 82.00, 82.00, ["scout_volume"], 0.147, 1.543),
    cand("s7", "PIEVERSEUSDT", 80.20, 80.20, ["scout_volume"], 0.097, 1.45),
    cand("s8", "CTUSDT", 83.60, 79.00, ["scout_volume"], 0.17, 0.422),
    cand("s9", "RUNEUSDT", 96.25, 96.25, ["funding"], 0.178, 15.806,
         funding_rate=-0.000705),
    cand("s10", "BCHUSDT", 84.65, 84.65, ["friction", "scout_volume"],
         0.315, 1.402),
    cand("s11", "ARIAUSDT", 82.75, 79.00, ["funding", "scout_volume"],
         0.177, 0.546, funding_rate=0.000569),
    cand("s12", "PENDLEUSDT", 96.25, 96.25, ["scout_volume"], 0.18, 1.579),
]


class Rejected80Attribution(unittest.TestCase):
    def test_today_scan_reconciles_12_9_3(self):
        out = rejected_80plus_gate_attribution(TODAY)
        self.assertEqual(out["raw_80plus_count"], 12)
        self.assertEqual(out["effective_80plus_count"], 9)
        self.assertEqual(out["shadow_capped_count"], 3)
        self.assertTrue(out["reconciliation_ok"])
        self.assertEqual(out["independent_event_count"], 12)
        self.assertEqual(out["all_reason_counts"],
                         {"friction": 6, "choppy": 1, "scout_volume": 6,
                          "funding": 2})
        self.assertEqual(out["group_counts"]["MULTI_GATE_REJECTED"], 3)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["ledger_touched"])
        self.assertFalse(out["rule_changed"])
        self.assertFalse(out["execution_performed"])

    def test_snapshot_hash_stable_and_immutable_input(self):
        sig = dict(TODAY[2])
        rec = rejected_80plus_record(sig)
        self.assertEqual(rec["snapshot_hash"],
                         rejected_80plus_record(dict(sig))["snapshot_hash"])
        sig["raw_score"] = 1
        self.assertEqual(rec["raw_score"], 96.25)

    def test_funding_missing_is_null_gap_not_benefit(self):
        rec = rejected_80plus_record(TODAY[8])  # RUNE, rate only
        self.assertEqual(rec["funding"]["funding_rate"], -0.000705)
        self.assertIsNone(rec["funding"]["funding_cost_r"])
        self.assertEqual(rec["funding_data_status"], "DATA_GAP")
        self.assertIn("funding_cost_r", rec["funding_gap_reason"])
        self.assertFalse(rec["negative_funding_assumed_benefit"])

    def test_duplicate_signal_ingested_once(self):
        out = rejected_80plus_gate_attribution(TODAY + [dict(TODAY[0])])
        self.assertEqual(out["record_count"], 12)

    def test_no_fill_and_data_gap_carry_no_pnl(self):
        sig = dict(TODAY[0], horizons={
            "1h": {"resolver_status": "NO_FILL", "net_r": 5.0},
            "4h": {"resolver_status": "DATA_GAP", "net_r": 5.0,
                   "data_gap_reason": "missing candle"},
            "24h": {"resolver_status": "RESOLVED", "net_r": -0.2,
                    "gross_r": -0.1}})
        rec = rejected_80plus_record(sig)
        self.assertIsNone(rec["horizons"]["1h"]["net_r"])
        self.assertIsNone(rec["horizons"]["4h"]["net_r"])
        self.assertEqual(rec["horizons"]["24h"]["net_r"], -0.2)
        self.assertFalse(rec["horizons"]["1h"]["limit_touch_is_fill"])

    def test_same_symbol_24h_one_event(self):
        later = dict(TODAY[2], signal_id="s99",
                     signal_ts="2026-12-27T20:00:00+00:00")
        out = rejected_80plus_gate_attribution([TODAY[2], later])
        self.assertEqual(out["record_count"], 2)
        self.assertEqual(out["independent_event_count"], 1)
        self.assertEqual(
            out["group_independent_event_counts"]["FRICTION_REJECTED"], 1)

    def test_completeness_and_pending_horizons(self):
        out = rejected_80plus_gate_attribution(TODAY)
        self.assertEqual(out["completeness_pct"], 100.0)
        self.assertEqual(out["horizon_status_counts"]["1h"],
                         {"PENDING": 12})
        self.assertEqual(out["resolved_independent_event_count"], 0)


if __name__ == "__main__":
    unittest.main()
