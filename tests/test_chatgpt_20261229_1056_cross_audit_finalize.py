import copy, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.cross_audit_finalize_20261229_1056 import (
    audit_passed_signal, audit_rejected_signal, price_age_diagnostic)

DECISION = "2026-12-29T10:57:00+05:00"

def uni(**kw):
    base = dict(signal_id="uni-1056", event_id="evt-uni", score=88.60,
                gate_config_hash="h1", decision_timestamp=DECISION,
                input_candle_timestamp="2026-12-29T10:00:00+05:00",
                last_closed_candle_timestamp="2026-12-29T10:00:00+05:00",
                entry_price_timestamp="2026-12-29T10:00:00+05:00",
                entry_price_source="mexc 1h last closed candle close",
                horizons=["1H", "4H", "24H"], ledger_type="hypothetical")
    base.update(kw); return base

def test_uni_pass_match_horizons_one_event():
    r = audit_passed_signal(uni())
    assert r["status"] == "MATCH" and r["independent_events"] == 1
    assert r["horizons"] == ["1H", "24H", "4H"] and r["execution"] == "NONE"

def test_pass_future_input_rejected():
    r = audit_passed_signal(uni(input_candle_timestamp="2026-12-29T11:00:00+05:00"))
    assert "future_input_candle_timestamp" in r["issues"] and r["status"] == "UNRESOLVED"

def test_pass_missing_identity_unresolved_not_success():
    r = audit_passed_signal(uni(signal_id=None, gate_config_hash=None))
    assert r["status"] == "UNRESOLVED" and "missing_signal_id" in r["issues"]

def test_pass_ledger_hypothetical_never_mixed():
    r = audit_passed_signal(uni(ledger_type="paper", hypothetical_outcome=1.0))
    assert "ledger_hypothetical_mixed" in r["issues"]

def test_beon_rejection_exact_values_no_fill():
    r = audit_rejected_signal(dict(
        signal_id="beon-1056", symbol="BEONUSDT", score=81.80,
        friction_r=0.269, scout_volume_ratio=1.119,
        primary_rejection_reason="friction",
        rejection_reasons=["friction", "scout_volume"]))
    assert r["status"] == "MATCH" and r["friction_r"] == 0.269
    assert r["hypothetical_fill"] is None and r["hypothetical_pnl"] is None

def test_rejected_with_pnl_flagged_and_primary_checked():
    r = audit_rejected_signal(dict(
        signal_id="night-1056", symbol="NIGHTUSDT", score=80.60,
        friction_r=0.116, scout_volume_ratio=0.592,
        primary_rejection_reason="choppy",
        rejection_reasons=["scout_volume", "shadow_cap"], hypothetical_pnl=0.5))
    assert "rejected_signal_has_hypothetical_fill_or_pnl" in r["issues"]
    assert "primary_reason_not_in_all_reasons" in r["issues"]

def test_price_age_57_minutes_and_gap_not_zero():
    r = price_age_diagnostic([
        dict(signal_id="s1", decision_timestamp=DECISION,
             last_closed_candle_timestamp="2026-12-29T10:00:00+05:00",
             entry_price_timestamp="2026-12-29T10:00:00+05:00"),
        dict(signal_id="s2", decision_timestamp=DECISION)])
    assert r["records"][0]["price_age_minutes"] == 57.0
    assert r["records"][1]["status"] == "DATA_GAP"
    assert r["records"][1]["price_age_minutes"] is None
    assert r["verdict"] == "INSUFFICIENT_DATA" and r["gate_change_allowed"] is False

def test_inputs_immutable():
    src = uni(); before = copy.deepcopy(src); audit_passed_signal(src)
    assert src == before
