"""ChatGPT 2026-12-31 12:56 diagnostic: PASS vs rejected quality audit."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.dry_run_pass_vs_rejected_signal_quality_audit import (
    audit_record, summarize)


def base(**over):
    rec = {
        "signal_id": "GRVT:1", "event_id": "evt-grvt-1", "symbol": "GRVTUSDT",
        "signal_timestamp": "2026-12-31T12:58:00+05:00", "group": "pass",
        "score_components": {"trend": 19, "momentum": 20},
        "rejection_reasons": ["none"], "config_version": "v1",
        "horizons": {"24H": {"status": "PENDING"}},
    }
    rec.update(over)
    return rec


def test_pass_never_executes_or_mutates_input():
    raw = base()
    snapshot = copy.deepcopy(raw)
    rec = audit_record(raw, expected_config="v1")
    assert raw == snapshot
    assert rec["execution"] == "NONE" and rec["ledger_mutation"] == "NONE"
    assert rec["gate_change_allowed"] is False and rec["complete"]


def test_no_fill_has_no_pnl():
    rec = audit_record(base(horizons={"24H": {
        "status": "RESOLVED", "fill_status": "NO_FILL",
        "net_R_after_costs": 2.0}}))
    assert rec["horizons"]["24H"] == {"status": "NO_FILL",
                                      "net_R_after_costs": None}


def test_incomplete_future_candle_rejected_and_missing_is_gap():
    rec = audit_record(base(horizons={
        "1H": {"status": "RESOLVED", "complete": False,
               "candle_timestamp": "2026-12-31T14:00:00+05:00",
               "net_R_after_costs": 1.0},
        "4H": {"status": "RESOLVED", "candles_missing": True,
               "net_R_after_costs": 1.0}}))
    assert rec["horizons"]["1H"]["status"] == "PENDING"
    assert rec["horizons"]["4H"] == {"status": "DATA_GAP",
                                     "net_R_after_costs": None}
    assert "1H_incomplete_candle" in rec["issues"]


def test_cost_double_count_and_config_mismatch_flagged():
    rec = audit_record(base(
        cost_components_R={"fees_R": 0.1, "spread_R": 0.05,
                           "slippage_R": 0.05, "total_R": 0.3}),
        expected_config="v2")
    assert "cost_double_count_or_mismatch" in rec["issues"]
    assert "config_mismatch" in rec["issues"] and not rec["complete"]


def test_duplicate_episode_counts_once_and_delayed_excluded():
    resolved = {"24H": {"status": "RESOLVED", "net_R_after_costs": 1.5}}
    rows = [audit_record(base(horizons=resolved)),
            audit_record(base(signal_id="GRVT:2", horizons=resolved)),
            audit_record(base(signal_id="XEF:1", event_id="evt-xef-1",
                              symbol="XEFUSDT", group="scout_volume",
                              evidence_bucket="delayed_signal",
                              horizons=resolved))]
    out = summarize(rows, clustering_accuracy=1.0)
    assert out["events"] == 2 and out["duplicates_skipped"] == 1
    assert out["groups"]["pass"]["resolved_on_time"] == 1
    assert out["groups"]["scout_volume"]["resolved_on_time"] == 0
    assert out["verdict"] == "REVIEWABLE"


def test_insufficient_data_below_95_percent():
    out = summarize([audit_record(base(score_components={}))],
                    clustering_accuracy=1.0)
    assert out["completeness"] == 0.0 and out["verdict"] == "INSUFFICIENT_DATA"
    out2 = summarize([audit_record(base())])  # clustering unknown
    assert out2["verdict"] == "INSUFFICIENT_DATA"


def test_idempotent_rerun_same_hash():
    assert audit_record(base())["record_hash"] == \
        audit_record(base())["record_hash"]
