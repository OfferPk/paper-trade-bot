"""Blocked 80+ counterfactual reconciliation v1 (diagnostic only, farzi paisa).

ChatGPT suggestion 2026-12-29 14:56 PKT report: reconcile every 80+
rejected candidate (macro / scout-volume / choppy / friction / multi-gate)
as ONE signal and ONE independent event, with primary + all rejection
reasons, counterfactual horizons kept apart from hypothetical fill P&L.
Never executes, never changes any gate; QAIDA-TABDEELI: NONE.
Missing outcomes are DATA_GAP/PENDING, never zero or a loss.
"""
from __future__ import annotations

import copy
from collections import Counter
from datetime import datetime

STATUSES = ("PENDING", "RESOLVED", "NO_FILL", "DATA_GAP", "INVALID",
            "FILL_UNVERIFIED")
HORIZONS = ("1H", "4H", "24H")


def _parse(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def _event_key(r):
    if r.get("event_id"):
        return str(r["event_id"])
    return "%s|%s|%s" % (r.get("symbol"), r.get("direction"),
                         r.get("signal_timestamp"))


def reconcile_blocked_80plus(records):
    """Reconcile rejected 80+ records; idempotent, inputs never mutated."""
    rows, seen_signals, issues = [], set(), []
    for raw in records or []:
        r = copy.deepcopy(raw) if isinstance(raw, dict) else {}
        sid = r.get("signal_id")
        if sid is not None and sid in seen_signals:
            continue  # rerun / duplicate signal: never a second sample
        if sid is not None:
            seen_signals.add(sid)
        score = r.get("score")
        reasons = list(r.get("all_rejection_reasons") or [])
        primary = r.get("primary_rejection_reason") or (reasons[0] if reasons else None)
        if primary and primary not in reasons:
            reasons = [primary] + reasons
        status = r.get("counterfactual_status") or "PENDING"
        if status not in STATUSES:
            status = "INVALID"
            issues.append("unknown_status:%s" % sid)
        sig_ts, candle_ts = _parse(r.get("signal_timestamp")), _parse(
            r.get("source_candle_timestamp"))
        if sig_ts and candle_ts and candle_ts > sig_ts:
            status = "INVALID"
            issues.append("future_candle:%s" % sid)
        horizons = {}
        for h in HORIZONS:
            horizons[h] = (r.get("horizons") or {}).get(h, "PENDING")
        verified_fill = bool(r.get("fill_verified")) and status == "RESOLVED"
        rows.append({
            "signal_id": sid,
            "event_id": _event_key(r),
            "symbol": r.get("symbol"),
            "direction": r.get("direction"),
            "score": score,  # immutable original, never adjusted
            "gate_config_hash": r.get("gate_config_hash"),
            "primary_rejection_reason": primary,
            "all_rejection_reasons": reasons,
            "macro_status": r.get("macro_status"),
            "scout_volume_ratio": r.get("scout_volume_ratio"),
            "friction_R": r.get("friction_R"),
            "choppy_status": r.get("choppy_status"),
            "signal_timestamp": r.get("signal_timestamp"),
            "source_candle_timestamp": r.get("source_candle_timestamp"),
            "counterfactual_status": status,
            "horizons": horizons,
            # Signal movement is not trade P&L: only a verified
            # hypothetical fill may carry a hypothetical result.
            "hypothetical_pnl": r.get("hypothetical_pnl") if verified_fill else None,
            "execution": "NONE",
            "gate_change_allowed": False,
        })
    events = {}
    for row in rows:
        events.setdefault(row["event_id"], []).append(row)
    primary_counts = Counter(r["primary_rejection_reason"] for r in rows
                             if r["primary_rejection_reason"])
    all_counts = Counter(reason for r in rows
                         for reason in r["all_rejection_reasons"])
    status_counts = {s: 0 for s in STATUSES}
    for r in rows:
        status_counts[r["counterfactual_status"]] += 1
    horizon_resolved_events = {
        h: len({r["event_id"] for r in rows if r["horizons"].get(h) == "RESOLVED"})
        for h in HORIZONS}
    resolved_events = len({r["event_id"] for r in rows
                           if r["counterfactual_status"] == "RESOLVED"})
    return {
        "version": "blocked_80plus_counterfactual_reconciliation_v1",
        "records": rows,
        "total_unique_80plus_signals": len(rows),
        "unique_independent_events": len(events),
        "single_gate_rejected": sum(1 for r in rows
                                    if len(r["all_rejection_reasons"]) == 1),
        "multi_gate_rejected": sum(1 for r in rows
                                   if len(r["all_rejection_reasons"]) > 1),
        "primary_rejection_counts": dict(primary_counts),
        "all_rejection_counts_overlap": dict(all_counts),
        "status_breakdown": status_counts,
        "horizon_resolved_independent_events": horizon_resolved_events,
        "resolved_independent_events": resolved_events,
        "verdict": "OK" if resolved_events >= 30 else "INSUFFICIENT_DATA",
        "issues": sorted(set(issues)),
        "execution": "NONE",
        "gate_change_allowed": False,
    }
