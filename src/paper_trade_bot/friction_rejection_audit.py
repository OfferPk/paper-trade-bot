"""Friction-rejection diagnostic audit (paper/shadow only, no execution).

ChatGPT suggestion 2026-12-27: preserve every 80+ friction-rejected signal
with its cost components so the cost model itself can be audited. Missing
cost data stays None (DATA_GAP), never zero. A candle touch is not a fill.
This module never opens a trade and never changes any gate/rule.
"""
import copy

FRICTION_LIMIT_R = 0.20
COST_FIELDS = ("spread_r", "slippage_r", "fee_r", "funding_r")
HORIZONS = ("1h", "4h", "24h")


def friction_rejection_record(signal):
    """Immutable diagnostic record for one signal; input is not mutated."""
    s = copy.deepcopy(signal)
    friction = s.get("estimated_friction_r")
    score = s.get("raw_score", s.get("score"))
    rejected = (
        friction is not None and friction > FRICTION_LIMIT_R
        and score is not None and score >= 80
    )
    costs = {f: s.get(f) for f in COST_FIELDS}
    if friction is None or any(v is None for v in costs.values()):
        reconciliation = "DATA_GAP"
        component_sum = None
    else:
        component_sum = round(sum(costs.values()), 10)
        reconciliation = (
            "RECONCILED" if abs(component_sum - friction) < 1e-9
            else "MISMATCH"
        )
    return {
        "signal_id": s.get("signal_id"),
        "event_id": s.get("event_id"),
        "symbol": s.get("symbol"),
        "timestamp": s.get("timestamp"),
        "regime": s.get("regime"),
        "raw_score": score,
        "effective_score": s.get("effective_score"),
        "estimated_friction_r": friction,
        "friction_limit_r": FRICTION_LIMIT_R,
        "cost_components_r": costs,
        "component_sum_r": component_sum,
        "cost_reconciliation": reconciliation,
        "cost_model_version": s.get("cost_model_version"),
        "observed_costs_r": s.get("observed_costs_r"),
        "rejection_reasons": list(s.get("rejection_reasons") or []),
        "gate_result": "REJECTED" if rejected else s.get("gate_result"),
        "execution": "NONE",
        "execution_performed": False,
        "rule_changed": False,
        "counterfactual": {
            "status": s.get("counterfactual_status", "PENDING"),
            "fill_status": s.get("fill_status", "PENDING"),
            "net_r": {h: None for h in HORIZONS},
        },
    }


def friction_rejection_audit(signals):
    """Audit a batch: dedupe signal_id, completeness, verdict.

    Fewer than 30 independent resolved events is INSUFFICIENT_DATA;
    no gate conclusion may be drawn from it.
    """
    seen = set()
    records = []
    for sig in signals:
        sid = sig.get("signal_id")
        if sid is not None:
            if sid in seen:
                continue
            seen.add(sid)
        records.append(friction_rejection_record(sig))
    total = len(records)
    reconciled = sum(1 for r in records
                     if r["cost_reconciliation"] == "RECONCILED")
    data_gap = sum(1 for r in records
                   if r["cost_reconciliation"] == "DATA_GAP")
    mismatch = sum(1 for r in records
                   if r["cost_reconciliation"] == "MISMATCH")
    complete = sum(1 for r in records if all(
        r[k] is not None for k in
        ("signal_id", "event_id", "symbol", "timestamp",
         "raw_score", "estimated_friction_r", "cost_model_version")))
    completeness_pct = round(100.0 * complete / total, 2) if total else None
    events = {r["event_id"] for r in records if r["event_id"] is not None}
    resolved_events = {
        r["event_id"] for r in records
        if r["event_id"] is not None
        and r["counterfactual"]["status"] == "RESOLVED"
    }
    verdict = ("INSUFFICIENT_DATA" if len(resolved_events) < 30
               else "REVIEWABLE")
    return {
        "records": records,
        "record_count": total,
        "independent_event_count": len(events) if events else None,
        "resolved_independent_events": len(resolved_events),
        "reconciled": reconciled,
        "data_gap": data_gap,
        "mismatch": mismatch,
        "completeness_pct": completeness_pct,
        "verdict": verdict,
        "execution_performed": False,
        "rule_changed": False,
    }
