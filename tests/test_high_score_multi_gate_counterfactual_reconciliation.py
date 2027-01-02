import copy, unittest
from paper_trade_bot.high_score_multi_gate_counterfactual_reconciliation import reconcile, volume_band, cohort, verdict

def rec(**kw):
    base = dict(signal_id="s1", event_id="e1", raw_score=89.6, effective_score=89.6,
                volume_ratio=1.018, friction_r=0.134,
                gate_pass={"volume": False, "macro": False, "friction": True},
                fill_status="PENDING", horizons={"1H": "PENDING", "4H": "PENDING", "24H": "PENDING"},
                signal_ts="2027-01-02T12:00:00+05:00", macro_ts="2027-01-02T11:59:00+05:00")
    base.update(kw); return base

class T(unittest.TestCase):
    def test_light_cohort_volume_macro(self): self.assertEqual(cohort(rec()["gate_pass"]), "volume+macro")
    def test_friction_pass_no_override(self):
        r = reconcile([rec()]); self.assertNotEqual(r["rows"][0]["cohort"], "all_pass_dry_run")
    def test_volume_bands(self):
        self.assertEqual(volume_band(1.018), "1.0-1.49"); self.assertEqual(volume_band(3.5), "3x+")
        self.assertEqual(volume_band(None), None)
    def test_exact_volume_kept(self): self.assertEqual(reconcile([rec()])["rows"][0]["volume_ratio_exact"], 1.018)
    def test_pending_net_none(self): self.assertIsNone(reconcile([rec()])["rows"][0]["net"])
    def test_no_fill_net_none(self): self.assertIsNone(reconcile([rec(fill_status="NO_FILL", gross=5, costs=1)])["rows"][0]["net"])
    def test_data_gap_net_none(self): self.assertIsNone(reconcile([rec(fill_status="DATA_GAP", gross=5, costs=1)])["rows"][0]["net"])
    def test_costs_once(self):
        r = reconcile([rec(fill_status="FILLED", gross=5.0, costs=1.0)]); self.assertEqual(r["rows"][0]["net"], 4.0)
    def test_duplicate_signal_once(self): self.assertEqual(reconcile([rec(), rec()])["records"], 1)
    def test_overlapping_one_event(self):
        r = reconcile([rec(), rec(signal_id="s2")]); self.assertEqual(r["independent_events"], 1)
    def test_lookahead_macro_mismatch(self):
        r = reconcile([rec(macro_ts="2027-01-02T12:01:00+05:00")]); self.assertEqual(r["unexplained_mismatches"], 1)
    def test_ledger_not_mutated(self):
        led = {"balance": 1000.3782, "closed": 2}; orig = copy.deepcopy(led)
        r = reconcile([rec()], ledger=led); self.assertEqual(led, orig); self.assertFalse(r["ledger_mutated"])
    def test_not_executed(self): self.assertFalse(reconcile([rec()])["rows"][0]["executed"])
    def test_verdict_tiers(self):
        self.assertEqual(verdict(10, 100), "INSUFFICIENT_DATA"); self.assertEqual(verdict(25, 100), "EXPLORATORY_ONLY")
        self.assertEqual(verdict(60, 100), "RESEARCH_READY"); self.assertEqual(verdict(60, 90), "DATA_INSUFFICIENT")
    def test_deterministic(self): self.assertEqual(reconcile([rec()])["dataset_hash"], reconcile([rec()])["dataset_hash"])

if __name__ == "__main__": unittest.main()
