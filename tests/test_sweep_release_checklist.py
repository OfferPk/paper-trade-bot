import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.diagnostics import sweep_release_checklist_v1

def ok(**kw):
    base = dict(start_ms=1733011200000, end_ms=1764547200000,
        timezone="UTC", candle_interval="15m", boundary="end_exclusive",
        symbols=["BTCUSDT", "ETHUSDT"], incomplete_candles_rejected=True,
        future_leakage=False, missing_candles=0, duplicate_candles=0,
        invalid_ohlcv=0, timestamp_mismatches=0, api_failures=0,
        config_hash="abc", rule_versions={"score": "80+"},
        dry_run_input_hash="h1", dry_run_repeat_hash="h1",
        experiment_id="exp1", idempotency_key="k1", read_only=True,
        ledger_mutations=0, raw_signals=10, unique_events=8,
        rejected_signals=2, resolved_counterfactuals=5, data_gap=1,
        pending=1, no_fill=1, rollback_plan="discard output folder")
    base.update(kw); return base

class SweepReleaseChecklistTest(unittest.TestCase):
    def test_all_pass_go(self):
        out = sweep_release_checklist_v1(ok())
        self.assertEqual(out["release"], "GO"); self.assertEqual(out["failed"], [])
    def test_missing_field_no_go_not_guessed(self):
        out = sweep_release_checklist_v1(ok(config_hash=None))
        self.assertEqual(out["release"], "NO_GO")
        self.assertIn("config_freeze", out["failed"])
    def test_future_leakage_blocks(self):
        out = sweep_release_checklist_v1(ok(future_leakage=True))
        self.assertIn("point_in_time", out["failed"])
    def test_duplicate_symbol_blocks(self):
        out = sweep_release_checklist_v1(ok(symbols=["BTCUSDT", "BTCUSDT"]))
        self.assertIn("universe_lock", out["failed"])
    def test_ledger_mutation_blocks_and_no_execution(self):
        out = sweep_release_checklist_v1(ok(ledger_mutations=1))
        self.assertIn("one_shot_safety", out["failed"])
        self.assertEqual(out["execution"], "NONE")
        self.assertEqual(out["rule_change"], "NONE")
    def test_empty_preflight_no_go(self):
        self.assertEqual(sweep_release_checklist_v1(None)["release"], "NO_GO")

if __name__ == "__main__":
    unittest.main()
