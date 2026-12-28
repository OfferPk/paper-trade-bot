import unittest

from paper_trade_bot.gate_rejection_attribution import (
    gate_rejection_attribution)


def sig(sid, symbol="SOLUSDT", reasons=("friction",), friction=0.289,
        ts="2026-12-28T00:59:00+05:00", **kw):
    d = {"signal_id": sid, "symbol": symbol, "direction": "long",
         "signal_ts": ts, "source_data_ts": ts, "raw_score": 96.25,
         "effective_score": 96.25, "regime": "ranging",
         "gate_config_hash": "abc", "all_rejection_reasons": list(reasons),
         "primary_rejection_reason": reasons[0] if reasons else None,
         "friction_r": friction, "volume_ratio": 1.562,
         "cross_exchange_difference_pct": 0.562,
         "confirmation_status": "REJECTED_OVER_0.5PCT"}
    d.update(kw)
    return d


class GateRejectionAttributionTests(unittest.TestCase):
    def test_overlap_primary_all_and_no_double_total(self):
        out = gate_rejection_attribution([
            sig("s1", reasons=("friction", "scout_volume")),
            sig("s2", symbol="LINKUSDT", friction=0.273)])
        self.assertEqual(out["rejected_count"], 2)
        self.assertEqual(out["all_reason_counts"],
                         {"friction": 2, "scout_volume": 1})
        self.assertFalse(out["overlap_counts_summed_into_total"])
        self.assertEqual(out["friction_distribution"]["0.25-0.30"], 2)

    def test_volume_blocked_independent_events_clustered(self):
        out = gate_rejection_attribution([
            sig("s1", reasons=("volume_ge_3",)),
            sig("s2", reasons=("volume_ge_3",),
                ts="2026-12-28T02:59:00+05:00")])
        self.assertEqual(out["volume_blocked_count"], 2)
        self.assertEqual(
            out["volume_blocked_independent_event_count"], 1)

    def test_missing_data_none_never_zero(self):
        out = gate_rejection_attribution([sig(
            "s1", friction=None, cross_exchange_difference_pct=None,
            confirmation_status=None)])
        rec = out["records"][0]
        self.assertIsNone(rec["cross_exchange_difference_pct"])
        self.assertIsNone(rec["net_r"])
        self.assertFalse(rec["missing_data_treated_as_zero"])
        self.assertEqual(out["friction_distribution"]["missing"], 1)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_cross_exchange_and_counterfactual_preserved(self):
        out = gate_rejection_attribution([sig("s1")])
        rec = out["records"][0]
        self.assertEqual(rec["cross_exchange_difference_pct"], 0.562)
        self.assertEqual(rec["confirmation_status"],
                         "REJECTED_OVER_0.5PCT")
        self.assertEqual(rec["counterfactual_1h"]["resolver_status"],
                         "PENDING")
        self.assertFalse(rec["counterfactual_24h"]["limit_touch_is_fill"])
        self.assertFalse(rec["rejected_is_trade"])
        self.assertFalse(out["rule_changed"])
        self.assertFalse(out["execution_performed"])

    def test_duplicate_signal_counted_once(self):
        out = gate_rejection_attribution([sig("s1"), sig("s1")])
        self.assertEqual(out["record_count"], 1)

    def test_verdict_tiers(self):
        def batch(n):
            return [sig("s%d" % i, symbol="C%dUSDT" % i, horizons={
                "1h": {"resolver_status": "RESOLVED", "net_r": 0.1}})
                for i in range(n)]
        self.assertEqual(gate_rejection_attribution(batch(29))["verdict"],
                         "INSUFFICIENT_DATA")
        self.assertEqual(gate_rejection_attribution(batch(30))["verdict"],
                         "COLLECTING")
        self.assertEqual(gate_rejection_attribution(batch(50))["verdict"],
                         "INITIAL_COMPARISON_ONLY")
        self.assertEqual(gate_rejection_attribution(batch(100))["verdict"],
                         "STRONGER_VALIDATION_ONLY")


if __name__ == "__main__":
    unittest.main()
