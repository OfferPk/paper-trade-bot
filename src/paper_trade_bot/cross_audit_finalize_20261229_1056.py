"""Cross-audit finalize v2 (diagnostic only, farzi paisa).

ChatGPT suggestion 2026-12-29 10:59 PKT: finalize cross_audit_reconciliation
as one source of truth — audit the dry-run pass (UNI) and the rejected 80+
(BEON/NIGHT), plus a separate stale entry-price age diagnostic. Never
executes, never changes any gate, hypothetical outcomes never enter the
paper ledger, rejected signals never get a hypothetical fill/P&L.
"""
from __future__ import annotations

import copy
import statistics
from datetime import datetime


def _parse(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def audit_passed_signal(record):
    """Dry-run pass audit: identity preserved, point-in-time, ledgers apart."""
    r = copy.deepcopy(record) if isinstance(record, dict) else {}
    issues = []
    for field in ("signal_id", "event_id", "score", "gate_config_hash"):
        if r.get(field) is None:
            issues.append(f"missing_{field}")
    decision = _parse(r.get("decision_timestamp"))
    if decision is None:
        issues.append("missing_decision_timestamp")
    for ts_field in ("input_candle_timestamp", "entry_price_timestamp",
                     "last_closed_candle_timestamp"):
        ts = _parse(r.get(ts_field))
        if ts_field in r and ts is None:
            issues.append(f"invalid_{ts_field}")
        elif ts is not None and decision is not None and ts > decision:
            issues.append(f"future_{ts_field}")
    if r.get("entry_price_source") is None:
        issues.append("missing_entry_price_source")
    if r.get("ledger_type") == "paper" and r.get("hypothetical_outcome") is not None:
        issues.append("ledger_hypothetical_mixed")
    horizons = sorted({h for h in r.get("horizons", []) if h})
    return {
        "signal_id": r.get("signal_id"), "event_id": r.get("event_id"),
        "score": r.get("score"), "gate_config_hash": r.get("gate_config_hash"),
        "horizons": horizons, "independent_events": 1 if r.get("event_id") else 0,
        "issues": sorted(set(issues)),
        "status": "UNRESOLVED" if issues else "MATCH",
        "execution": "NONE", "gate_change_allowed": False,
    }


def audit_rejected_signal(record):
    """Rejected 80+ audit: exact gate values, primary+all reasons, no fill."""
    r = copy.deepcopy(record) if isinstance(record, dict) else {}
    issues = []
    reasons = list(r.get("rejection_reasons") or [])
    if not reasons:
        issues.append("missing_rejection_reasons")
    primary = r.get("primary_rejection_reason")
    if primary is None:
        issues.append("missing_primary_rejection_reason")
    elif reasons and primary not in reasons:
        issues.append("primary_reason_not_in_all_reasons")
    if r.get("hypothetical_fill") is not None or r.get("hypothetical_pnl") is not None:
        issues.append("rejected_signal_has_hypothetical_fill_or_pnl")
    return {
        "signal_id": r.get("signal_id"), "symbol": r.get("symbol"),
        "score": r.get("score"), "friction_r": r.get("friction_r"),
        "scout_volume_ratio": r.get("scout_volume_ratio"),
        "primary_rejection_reason": primary, "rejection_reasons": reasons,
        "hypothetical_fill": None, "hypothetical_pnl": None,
        "issues": sorted(set(issues)),
        "status": "UNRESOLVED" if issues else "MATCH",
        "execution": "NONE", "gate_change_allowed": False,
    }


def price_age_diagnostic(rows):
    """Entry-price age: decision vs last closed candle vs entry-price ts.

    Diagnostic only — entry methodology/gates unchanged. Missing or invalid
    timestamps stay DATA_GAP, never zero-age.
    """
    out, ages = [], []
    for row in rows or []:
        r = copy.deepcopy(row) if isinstance(row, dict) else {}
        decision = _parse(r.get("decision_timestamp"))
        candle = _parse(r.get("last_closed_candle_timestamp"))
        entry_ts = _parse(r.get("entry_price_timestamp"))
        if decision is None or candle is None:
            out.append({"signal_id": r.get("signal_id"), "status": "DATA_GAP",
                        "price_age_minutes": None, "gate_change_allowed": False})
            continue
        age = (decision - candle).total_seconds() / 60.0
        ages.append(age)
        out.append({
            "signal_id": r.get("signal_id"), "status": "RESOLVED",
            "price_age_minutes": age,
            "entry_price_age_minutes": (
                (decision - entry_ts).total_seconds() / 60.0
                if entry_ts is not None else None),
            "counterfactual_outcome": copy.deepcopy(r.get("counterfactual_outcome")),
            "ledger_type": "hypothetical", "gate_change_allowed": False,
        })
    return {
        "records": out, "resolved": len(ages),
        "data_gap": len(out) - len(ages),
        "age_minutes": {
            "min": min(ages) if ages else None,
            "median": statistics.median(ages) if ages else None,
            "max": max(ages) if ages else None,
        },
        "verdict": "INSUFFICIENT_DATA" if len(ages) < 30 else "REVIEWABLE",
        "gate_change_allowed": False,
    }
