import copy, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.cross_audit_reconciliation import reconcile

TS = "2026-12-29T08:57:00+05:00"
def rec(**kw):
    base = dict(signal_id="s1", event_id="e1", strategy_version="v1",
                gate_config_hash="h1", diagnostic_source="volume",
                source_record_id="r1", decision_timestamp=TS,
                counterfactual_status="PENDING", gate_decision="REJECT", score=89.0)
    base.update(kw); return base

def test_duplicate_signal_one_event():
    r = reconcile([rec(), rec(diagnostic_source="macro", source_record_id="r2")])
    assert r["events"] == 1 and r["records"][0]["independent_events"] == 1

def test_original_decision_immutable():
    src = [rec()]; before = copy.deepcopy(src); reconcile(src); assert src == before

def test_gate_config_mismatch():
    r = reconcile([rec(), rec(gate_config_hash="h2", source_record_id="r2")])
    assert "gate_config_mismatch" in r["records"][0]["issues"]

def test_missing_record_unresolved():
    r = reconcile([rec()], expected_sources=("volume", "macro"))
    assert r["records"][0]["reconciliation_status"] == "UNRESOLVED"

def test_future_data_rejected():
    r = reconcile([rec(snapshot_timestamp="2026-12-29T09:57:00+05:00")])
    assert "future_data_in_snapshot" in r["records"][0]["issues"]

def test_horizons_not_independent():
    r = reconcile([rec(horizon="1H"), rec(horizon="24H", source_record_id="r2")])
    assert r["events"] == 1

def test_ledger_hypothetical_never_mixed():
    r = reconcile([rec(ledger_type="paper", hypothetical_outcome=1.0)])
    assert "ledger_hypothetical_mixed" in r["records"][0]["issues"]

def test_idempotent():
    src = [rec(), rec(diagnostic_source="dry-run", source_record_id="r2")]
    assert reconcile(src) == reconcile(src)

def test_conflicting_timestamps_quarantined_and_insufficient():
    r = reconcile([rec(), rec(decision_timestamp="2026-12-29T07:57:00+05:00", source_record_id="r2")])
    assert r["quarantined"] and r["verdict"] == "INSUFFICIENT_DATA"
    assert r["gate_change_allowed"] is False
