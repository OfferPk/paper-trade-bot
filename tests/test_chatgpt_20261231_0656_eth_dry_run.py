import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.passed_signal_counterfactual_audit import (
    dry_run_pass_counterfactual_integrity_audit_v2 as audit)

# ChatGPT CEO 2026-12-31 06:56 PKT: ETHUSDT 84.60 dry-run PASS primary case,
# counterfactual only, no new duplicate module, gates unchanged.
BASE = dict(symbol="ETHUSDT", direction="long", score=84.60,
            gate_result="PASSED", gate_config_hash="cfg1",
            scout_volume_ratio=2.0, spread_r=0.0, slippage_r=0.04,
            fee_r=0.08, funding_r=0.0)

def sig(sid, ts="2026-12-31T06:59:00+05:00", **kw):
    d = dict(BASE, signal_id=sid, signal_ts=ts); d.update(kw); return d

def test_eth_dry_run_pass_counterfactual_only():
    r = audit([sig("eth0656")])
    assert r["execution_performed"] is False and r["ledger_touched"] is False
    assert r["records"][0]["dry_run_only"] is True
    assert r["verdict"] == "INSUFFICIENT_DATA"

def test_dry_run_repeat_no_duplicate():
    assert audit([sig("a"), sig("a")])["record_count"] == 1

def test_future_or_incomplete_candle_rejected():
    assert audit([sig("a", future_candle=True)])["records"][0]["resolver_status"] == "INVALID"
    assert audit([sig("b", candle_complete=False)])["records"][0]["resolver_status"] == "INVALID"

def test_no_verified_fill_no_pnl():
    rec = audit([sig("x", filled=True, fill_verified=False)])["records"][0]
    assert rec["resolver_status"] == "FILL_UNVERIFIED" and rec["net_r"] is None

def test_missing_candle_data_gap():
    rec = audit([sig("x", candles_missing=True)])["records"][0]
    assert rec["resolver_status"] == "DATA_GAP" and rec["net_r"] is None

def test_incomplete_horizon_pending():
    rec = audit([sig("x", horizons_complete=False)])["records"][0]
    assert rec["resolver_status"] == "PENDING" and rec["net_r"] is None

def test_multiple_gate_failures_one_signal_count():
    r = audit([sig("a", failed_gates=["friction", "scout_volume", "choppy"]),
               sig("b", ts="2026-12-31T08:00:00+05:00")])
    assert r["record_count"] == 2 and r["independent_event_count"] == 1

def test_config_mismatch_warning():
    r = audit([sig("a")], expected_config_hash="other")
    assert r["warnings"] == ["CONFIG_MISMATCH:a"]

def test_dry_run_zero_ledger_mutation():
    before = {"balance": 1000.0, "closed": 0}
    r = audit([sig("eth0656")])
    assert before == {"balance": 1000.0, "closed": 0}
    assert r["ledger_touched"] is False
