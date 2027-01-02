import copy
from paper_trade_bot.high_score_rejection_lifecycle_reconciliation_v2 import (
    reconcile, verdict)

def rec(**kw):
    base = dict(signal_id="s1", event_id="e1", signal_ts=100,
                raw_score=85.33, cap=75.0, effective_score=75.0,
                volume_ratio=0.982123, friction_r=0.13, regime="choppy",
                macro_state="fail", config_version="v1",
                gate_results={"choppy": False, "macro": False,
                              "scout_volume": False, "friction": True},
                fill_status="PENDING", ledger="challenge")
    base.update(kw); return base

def test_light_lifecycle_rejected_not_executed():
    r = reconcile([rec()])
    row = r["rows"][0]
    assert row["rejected"] and not row["executed"]
    assert row["failed_gates"] == ["choppy", "macro", "scout_volume"]
    assert row["volume_ratio_exact"] == 0.982123  # unrounded preserved
    assert row["net_after_costs"] is None  # pending, not classified

def test_below_80_excluded_and_duplicate_once():
    r = reconcile([rec(), rec(), rec(signal_id="s2", raw_score=79.99)])
    assert r["total_candidates"] == 1

def test_overlapping_signals_one_independent_event():
    r = reconcile([rec(), rec(signal_id="s2")])
    assert r["total_candidates"] == 2 and r["independent_events"] == 1

def test_no_fill_net_none_and_costs_once_when_resolved():
    done = dict(fill_status="FILLED", gross=2.0, costs=0.3,
                horizons={"1H": "done", "4H": "done", "24H": "done"})
    assert reconcile([rec(**done)])["rows"][0]["net_after_costs"] == 1.7
    nf = dict(done, fill_status="NO_FILL")
    assert reconcile([rec(**nf)])["rows"][0]["net_after_costs"] is None

def test_mismatches_block_acceptance():
    r = reconcile([rec(effective_score=90.0)])
    assert r["unexplained_mismatches"] == 1 and not r["accepted"]
    r2 = reconcile([rec(macro_ts=101)])
    assert "macro_lookahead" in r2["rows"][0]["mismatches"]

def test_missing_data_none_not_zero_and_ledger_untouched():
    ledger = {"balance": 9.8904}
    before = copy.deepcopy(ledger)
    r = reconcile([rec(volume_ratio=None)], ledger=ledger)
    assert r["rows"][0]["volume_ratio_exact"] is None
    assert not r["rows"][0]["complete"] and ledger == before
    assert not r["ledger_mutated"]

def test_verdict_tiers():
    assert verdict(100, 94.9) == "DATA_INSUFFICIENT"
    assert verdict(25, 100) == "EXPLORATORY_ONLY"
    assert verdict(40, 100) == "PRELIMINARY"
    assert verdict(50, 100) == "RESEARCH_READY"
    assert verdict(100, 100) == "STRONGER_EVIDENCE"

def test_deterministic_hash():
    assert reconcile([rec()])["hash"] == reconcile([rec()])["hash"]
