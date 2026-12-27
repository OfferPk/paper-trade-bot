import sys, os, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.recurring_gate_failure_research import (
    recurring_gate_failure_research_v1 as research, _net_r,
    friction_cohort, scout_cohort, funding_cohort)

def rec(**kw):
    d = {"signal_id": "s1", "event_id": "e1", "experiment_id": "x1",
         "symbol": "LTCUSDT", "signal_ts": "2026-12-27T20:58:00+05:00",
         "candle_close_ts": "2026-12-27T20:00:00+05:00",
         "source_data_ts": "2026-12-27T20:58:00+05:00",
         "raw_score": 93.25, "effective_score": 93.25,
         "shadow_cap_applied": False, "shadow_cap_reason": "none",
         "gate_config_hash": "h1", "primary_rejection_reason": "friction",
         "all_rejection_reasons": ["friction", "scout_volume"],
         "spread_r": 0.01, "slippage_r": 0.05, "fee_r": 0.10,
         "other_cost_r": 0.0, "total_friction_r": 0.16,
         "scout_volume_ratio": 1.596, "volume_baseline": 1000,
         "volume_source_ts": "2026-12-27T20:58:00+05:00",
         "funding_rate": 0.0001, "funding_interval": "8h",
         "funding_timestamp": "2026-12-27T16:00:00+05:00",
         "fill_status": "PENDING", "gross_r": None, "net_r": None,
         "resolver_status": "PENDING", "resolver_version": "v1",
         "data_gap_reason": "counterfactual pending",
         "strategy_version": "v0.10.0"}
    d.update(kw); return d

def test_reconcile_raw_effective_capped():
    r = research([rec(), rec(signal_id="s2", event_id="e2", raw_score=85.75,
                             effective_score=79.0, shadow_cap_applied=True)], "h1")
    assert r["raw_80plus"] == 2 and r["effective_80plus"] == 1
    assert r["shadow_capped"] == 1 and r["reconciles"]

def test_duplicate_signal_counted_once():
    r = research([rec(), rec()], "h1")
    assert r["records"] == 1 and r["duplicate_signals_ignored"] == 1

def test_missing_cost_net_none_not_zero():
    assert _net_r(rec(gross_r=1.0, spread_r=None, fill_status="FILLED")) is None
    assert _net_r(rec(gross_r=1.0, fill_status="NO_FILL")) is None
    assert abs(_net_r(rec(gross_r=1.0, fill_status="FILLED")) - 0.84) < 1e-9

def test_cohorts_and_funding():
    assert friction_cohort(0.20) == "<=0.20" and friction_cohort(0.31) == ">0.30"
    assert friction_cohort(None) is None
    assert scout_cohort(1.596) == "1.5-<2.0" and scout_cohort(2.0) == "2.0+"
    assert funding_cohort(rec(funding_rate=None)) == "unavailable"
    assert funding_cohort(rec(funding_timestamp=None)) == "invalid_timestamp"

def test_config_mismatch_and_gap_reason():
    r = research([rec(gate_config_hash="h2", spread_r=None,
                      data_gap_reason=None)], "h1")
    kinds = {i["issue"] for i in r["issues"]}
    assert "GATE_CONFIG_MISMATCH" in kinds
    assert "MISSING_FIELDS_NO_GAP_REASON" in kinds

def test_insufficient_data_verdict_and_diagnostic_only():
    r = research([rec()], "h1")
    assert r["verdict"] == "INSUFFICIENT_DATA"
    assert r["diagnostic_only"] and not r["blocks_entry"]
    assert r["rejection_reason_counts_overlap"] == {"friction": 1, "scout_volume": 1}

def test_raw_score_preserved():
    c = rec(raw_score=85.75, effective_score=79.0, shadow_cap_applied=True)
    research([c], "h1"); assert c["raw_score"] == 85.75

class T(unittest.TestCase):
    def test_reconcile(self): test_reconcile_raw_effective_capped()
    def test_duplicate(self): test_duplicate_signal_counted_once()
    def test_missing_cost(self): test_missing_cost_net_none_not_zero()
    def test_cohorts(self): test_cohorts_and_funding()
    def test_config_mismatch(self): test_config_mismatch_and_gap_reason()
    def test_verdict(self): test_insufficient_data_verdict_and_diagnostic_only()
    def test_raw_preserved(self): test_raw_score_preserved()
