import unittest
from paper_trade_bot.gate_interaction_attribution import (
    candidate_record, cost_reconciliation, gate_interaction_attribution,
    interaction_label)

BASE = dict(signal_ts="2026-12-27T11:58:00+00:00", direction="long",
            regime="ranging", gate_config_hash="h1",
            source_data_ts="2026-12-27T11:58:00+00:00")


def cand(sid, symbol, raw, eff, reasons, **kw):
    return dict(BASE, signal_id=sid, symbol=symbol, raw_score=raw,
                effective_score=eff, all_rejection_reasons=reasons, **kw)


# 2026-12-27 16:58 PKT scan shape: raw 14, effective 12, pass 2, rejected 12
# (choppy 2, friction 6, funding 1, scout-volume 9, stop-cap 1, overlap).
TODAY = [
    cand("p1", "ENAUSDT", 83.05, 83.05, []),
    cand("p2", "PASS2USDT", 84.00, 84.00, []),
    cand("r1", "EVAUSDT", 96.25, 96.25, ["friction", "scout_volume"],
         friction_r=0.34, scout_volume_ratio=1.587),
    cand("r2", "LITUSDT", 90.12, 90.12, ["choppy", "scout_volume"]),
    cand("r3", "LTCUSDT", 85.45, 85.45, ["scout_volume"]),
    cand("r4", "BANKUSDT", 85.45, 85.45, ["friction", "scout_volume"]),
    cand("r5", "PENDLEUSDT", 82.45, 82.45, ["scout_volume"]),
    cand("r6", "BTCMTUSDT", 81.80, 81.80, ["friction", "scout_volume"]),
    cand("r7", "RUNEUSDT", 83.12, 83.12, ["funding", "choppy"]),
    cand("r8", "AUSDT", 88.00, 88.00, ["friction"]),
    cand("r9", "BUSDT", 87.00, 87.00, ["friction", "stop_cap"]),
    cand("r10", "CUSDT", 86.00, 86.00, ["scout_volume"]),
    cand("r11", "DUSDT", 85.00, 79.00, ["scout_volume"]),
    cand("r12", "EUSDT", 84.00, 75.00, ["friction", "scout_volume"]),
]


class GateInteractionV2(unittest.TestCase):
    def test_today_scan_reconciles_14_12_2_2pass(self):
        out = gate_interaction_attribution(TODAY)
        self.assertEqual(out["raw_80plus_count"], 14)
        self.assertEqual(out["effective_80plus_count"], 12)
        self.assertEqual(out["shadow_capped_count"], 2)
        self.assertTrue(out["reconciliation_ok"])
        self.assertEqual(out["dry_run_pass_count"], 2)
        self.assertEqual(out["rejected_count"], 12)
        self.assertEqual(out["all_reason_counts"],
                         {"friction": 6, "scout_volume": 9, "choppy": 2,
                          "funding": 1, "stop_cap": 1})
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["execution_performed"])
        self.assertFalse(out["ledger_touched"])
        self.assertFalse(out["rule_changed"])

    def test_interaction_labels_single_and_multi(self):
        self.assertEqual(interaction_label([]), "PASS")
        self.assertEqual(interaction_label(["friction"]), "FRICTION_ONLY")
        self.assertEqual(interaction_label(["scout_volume", "friction"]),
                         "FRICTION+SCOUT_VOLUME")
        out = gate_interaction_attribution(TODAY)
        self.assertEqual(
            out["interaction_counts"]["FRICTION+SCOUT_VOLUME"], 4)
        self.assertEqual(out["interaction_counts"]["SCOUT_VOLUME_ONLY"], 4)

    def test_eva_attributed_separately_no_gate_removal_assumption(self):
        rec = candidate_record(TODAY[2])
        self.assertEqual(rec["interaction"], "FRICTION+SCOUT_VOLUME")
        self.assertEqual(rec["friction_r"], 0.34)
        self.assertFalse(rec["dry_run_pass"])

    def test_missing_cost_is_null_not_zero(self):
        c = cost_reconciliation({"gross_r": 1.0, "entry_fee_r": 0.05})
        self.assertIsNone(c["total_cost_r"])
        self.assertIsNone(c["net_r"])
        self.assertEqual(c["cost_status"], "DATA_GAP")
        self.assertFalse(c["missing_cost_treated_as_zero"])
        full = cost_reconciliation(dict(
            gross_r=1.0, spread_r=0.01, slippage_r=0.02, entry_fee_r=0.03,
            exit_fee_r=0.03, funding_cost_r=0.0, other_cost_r=0.0))
        self.assertAlmostEqual(full["total_cost_r"], 0.09)
        self.assertAlmostEqual(full["net_r"], 0.91)

    def test_duplicate_and_same_symbol_24h_one_event(self):
        out = gate_interaction_attribution(TODAY + [dict(TODAY[0])])
        self.assertEqual(out["record_count"], 14)
        later = dict(TODAY[2], signal_id="r99",
                     signal_ts="2026-12-27T20:00:00+00:00")
        out2 = gate_interaction_attribution([TODAY[2], later])
        self.assertEqual(out2["independent_event_count"], 1)

    def test_resolver_integrity_no_fill_data_gap_pending(self):
        sig = dict(TODAY[0], horizons={
            "1h": {"resolver_status": "NO_FILL", "net_r": 5.0},
            "4h": {"resolver_status": "DATA_GAP", "net_r": 5.0,
                   "data_gap_reason": "missing candle"},
            "24h": {"resolver_status": "PENDING", "net_r": 5.0}})
        rec = candidate_record(sig)
        for h in ("1h", "4h", "24h"):
            self.assertIsNone(rec["horizons"][h]["net_r"])
            self.assertFalse(rec["horizons"][h]["limit_touch_is_fill"])
            self.assertFalse(rec["horizons"][h]["incomplete_candle_used"])

    def test_snapshot_hash_stable_immutable_and_completeness(self):
        sig = dict(TODAY[2])
        rec = candidate_record(sig)
        self.assertEqual(rec["snapshot_hash"],
                         candidate_record(dict(sig))["snapshot_hash"])
        sig["raw_score"] = 1
        self.assertEqual(rec["raw_score"], 96.25)
        out = gate_interaction_attribution(TODAY)
        self.assertEqual(out["completeness_pct"], 100.0)
        self.assertEqual(out["horizon_status_counts"]["1h"], {"PENDING": 14})


if __name__ == "__main__":
    unittest.main()
