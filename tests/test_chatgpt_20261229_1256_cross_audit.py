import unittest

from paper_trade_bot.cross_audit_20261229_1256 import (
    audit_entry_price_policy,
    audit_near_counterfactual,
    audit_scan_1256,
    scout_volume_cohorts,
)

NEAR = {
    "signal_id": "near-1256", "event_id": "near-event", "symbol": "NEARUSDT",
    "score": 85.95, "gate_config_hash": "cfg",
    "decision_timestamp": "2026-12-29T12:58:00+05:00",
    "entry_price_source": "mexc-public", "ledger_type": "hypothetical",
    "execution": "DRY_RUN", "horizons": ["1H", "4H", "24H"],
}


class CrossAudit1256Tests(unittest.TestCase):
    def test_near_counterfactual_one_event_pending_horizons(self):
        out = audit_near_counterfactual(NEAR)
        self.assertEqual(out["status"], "MATCH")
        self.assertEqual(out["independent_events"], 1)
        self.assertEqual(set(out["horizon_status"].values()), {"PENDING"})
        self.assertIsNone(out["hypothetical_pnl"])

    def test_near_in_paper_ledger_flagged(self):
        out = audit_near_counterfactual({**NEAR, "ledger_type": "paper"})
        self.assertIn("counterfactual_in_paper_ledger", out["issues"])

    def test_live_entry_ok(self):
        out = audit_entry_price_policy({
            "signal_id": "s1", "signal_basis": "closed_candles",
            "entry_price_kind": "live_ticker",
            "entry_price_source": "mexc-public",
            "entry_price_timestamp": "2026-12-29T12:58:00+05:00",
            "decision_timestamp": "2026-12-29T12:58:05+05:00"})
        self.assertEqual(out["entry_status"], "ENTRY_PRICE_OK")
        self.assertEqual(out["ticker_age_seconds"], 5.0)
        self.assertFalse(out["fallback_allowed"])

    def test_missing_live_ticker_blocks_no_fallback(self):
        out = audit_entry_price_policy({
            "signal_id": "s2", "signal_basis": "closed_candles",
            "entry_price_kind": "live_ticker"})
        self.assertEqual(out["entry_status"], "ENTRY_BLOCKED")
        self.assertFalse(out["fallback_allowed"])

    def test_closed_1h_close_substitute_blocked(self):
        out = audit_entry_price_policy({
            "signal_id": "s3", "signal_basis": "closed_candles",
            "entry_price_kind": "closed_1h_close",
            "entry_price_source": "mexc-public",
            "entry_price_timestamp": "2026-12-29T12:00:00+05:00",
            "decision_timestamp": "2026-12-29T12:58:00+05:00"})
        self.assertEqual(out["entry_status"], "ENTRY_BLOCKED")
        self.assertIn("closed_1h_close_used_as_entry", out["issues"])

    def test_future_ticker_flagged(self):
        out = audit_entry_price_policy({
            "signal_id": "s4", "signal_basis": "closed_candles",
            "entry_price_kind": "live_ticker",
            "entry_price_source": "mexc-public",
            "entry_price_timestamp": "2026-12-29T13:00:00+05:00",
            "decision_timestamp": "2026-12-29T12:58:00+05:00"})
        self.assertIn("live_ticker_from_future", out["issues"])

    def test_scout_cohorts_dedupe_events_gate_intact(self):
        out = scout_volume_cohorts([
            {"event_id": "a", "scout_volume_ratio": 1.506},
            {"event_id": "a", "scout_volume_ratio": 1.506},
            {"event_id": "b", "scout_volume_ratio": 0.953},
            {"event_id": "c", "scout_volume_ratio": 0.161},
            {"event_id": "d", "scout_volume_ratio": 1.658},
            {"event_id": "e", "scout_volume_ratio": 2.485},
            {"scout_volume_ratio": 1.2},
        ])
        counts = out["independent_events_by_cohort"]
        self.assertEqual(counts["1.5-<2.0"], 2)
        self.assertEqual(counts["0.5-0.99"], 1)
        self.assertEqual(counts["below_0.5"], 1)
        self.assertEqual(counts["2.0+_control"], 1)
        self.assertEqual(out["unresolved"], 1)
        self.assertEqual(out["scout_volume_gate"], 2.0)
        self.assertFalse(out["gate_change_allowed"])

    def test_scan_audit_rejected_no_fill(self):
        out = audit_scan_1256(NEAR, [{
            "signal_id": "pump", "symbol": "PUMPUSDT", "score": 85.00,
            "scout_volume_ratio": 1.506,
            "primary_rejection_reason": "scout_volume",
            "rejection_reasons": ["scout_volume"]}], [])
        self.assertEqual(out["rejected"][0]["status"], "MATCH")
        self.assertIsNone(out["rejected"][0]["hypothetical_fill"])
        self.assertEqual(out["execution"], "NONE")


if __name__ == "__main__":
    unittest.main()
