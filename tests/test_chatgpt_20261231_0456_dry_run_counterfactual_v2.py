import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.passed_signal_counterfactual_audit import (
    dry_run_pass_counterfactual_integrity_audit_v2 as audit)

BASE = dict(symbol="ENAUSDT", direction="long", score=84.15,
            gate_result="PASSED", gate_config_hash="cfg1",
            scout_volume_ratio=2.317, spread_r=0.0, slippage_r=0.04,
            fee_r=0.08, funding_r=0.0)

def sig(sid, ts="2026-12-31T04:59:00+05:00", **kw):
    d = dict(BASE, signal_id=sid, signal_ts=ts); d.update(kw); return d

def test_ena_counterfactual_only_no_execution():
    r = audit([sig("ena1")])
    assert r["execution_performed"] is False and r["ledger_touched"] is False
    assert r["records"][0]["dry_run_only"] is True
    assert r["verdict"] == "INSUFFICIENT_DATA"

def test_duplicate_signal_once():
    assert audit([sig("a"), sig("a")])["record_count"] == 1

def test_incomplete_or_future_candle_invalid():
    assert audit([sig("a", candle_complete=False)])["records"][0]["resolver_status"] == "INVALID"
    assert audit([sig("b", future_candle=True)])["records"][0]["resolver_status"] == "INVALID"

def test_no_fill_pending_data_gap_no_pnl():
    for kw, st in [(dict(fill_status="NO_FILL"), "NO_FILL"),
                   (dict(horizons_complete=False), "PENDING"),
                   (dict(candles_missing=True), "DATA_GAP")]:
        rec = audit([sig("x", **kw)])["records"][0]
        assert rec["resolver_status"] == st and rec["net_r"] is None

def test_unverified_fill():
    rec = audit([sig("x", filled=True, fill_verified=False)])["records"][0]
    assert rec["resolver_status"] == "FILL_UNVERIFIED"

def test_same_episode_one_event_multi_gate_one_signal():
    r = audit([sig("a", failed_gates=["friction", "scout"]),
               sig("b", ts="2026-12-31T06:00:00+05:00")])
    assert r["record_count"] == 2 and r["independent_event_count"] == 1

def test_config_mismatch_warning():
    r = audit([sig("a")], expected_config_hash="other")
    assert r["warnings"] == ["CONFIG_MISMATCH:a"]
    assert r["records"][0]["config_warning"] == "CONFIG_MISMATCH"

def test_missing_cost_completeness_not_zero():
    r = audit([sig("a", fee_r=None)])
    assert r["records"][0]["total_friction_r"] is None
    assert r["completeness_pct"] == 0.0
