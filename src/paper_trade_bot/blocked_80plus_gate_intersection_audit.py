"""Blocked 80+ gate intersection audit v1 (diagnostic only, farzi paisa).

ChatGPT suggestion 2026-12-29 16:56 PKT report: measure how macro and
scout-volume jointly block 80+ candidates, reusing
blocked_80plus_counterfactual_reconciliation_v1 records (no new resolver,
no duplicate ledger). Groups: A macro+scout both fail, B only macro,
C only scout-volume, D macro/scout pass but another gate fails,
E all gates pass. Unknown macro/scout state is DATA_GAP, never guessed.
Never executes, never changes any gate; QAIDA-TABDEELI: NONE. The
volume>=3 shadow proposal stays pending Chief's decision; this audit is
not a test or approval of that threshold. Signal movement is not P&L.
"""
from __future__ import annotations

from .blocked_80plus_counterfactual_reconciliation import (
    HORIZONS, reconcile_blocked_80plus)

GROUPS = ("A", "B", "C", "D", "E")
REQUIRED = ("signal_id", "symbol", "direction", "score",
            "gate_config_hash", "macro_status", "scout_volume_ratio",
            "signal_timestamp", "source_candle_timestamp")
SCOUT_GATE = 2.0  # existing gate, read-only here; never changed


def _macro_fail(row):
    status = row.get("macro_status")
    if isinstance(status, bool):
        return not status
    if isinstance(status, str):
        if status.strip().upper() in ("FAIL", "FAILED", "REJECT"):
            return True
        if status.strip().upper() in ("PASS", "PASSED", "OK"):
            return False
    reasons = row.get("all_rejection_reasons") or []
    if "macro" in reasons:
        return True
    return None  # unknown: DATA_GAP, do not guess a pass


def _scout_fail(row):
    ratio = row.get("scout_volume_ratio")
    if isinstance(ratio, (int, float)) and not isinstance(ratio, bool):
        return ratio < SCOUT_GATE
    if "scout_volume" in (row.get("all_rejection_reasons") or []):
        return True
    return None


def _group(row):
    macro, scout = _macro_fail(row), _scout_fail(row)
    if macro is None or scout is None:
        return None
    if macro and scout:
        return "A"
    if macro:
        return "B"
    if scout:
        return "C"
    other = [r for r in (row.get("all_rejection_reasons") or [])
             if r not in ("macro", "scout_volume")]
    return "D" if other else "E"


def gate_intersection_audit(records):
    """Group reconciled 80+ records; idempotent, inputs never mutated."""
    base = reconcile_blocked_80plus(records)
    rows = []
    for row in base["records"]:
        grouped = dict(row)
        grouped["intersection_group"] = _group(row)
        rows.append(grouped)
    groups = {}
    for name in GROUPS:
        members = [r for r in rows if r["intersection_group"] == name]
        events = {r["event_id"] for r in members}
        resolved = {r["event_id"] for r in members
                    if r["counterfactual_status"] == "RESOLVED"}
        groups[name] = {
            "signals": len(members),
            "independent_events": len(events),
            "resolved_independent_events": len(resolved),
            "horizon_resolved_independent_events": {
                h: len({r["event_id"] for r in members
                        if r["horizons"].get(h) == "RESOLVED"})
                for h in HORIZONS},
            "no_fill_events": len({r["event_id"] for r in members
                                   if r["counterfactual_status"] == "NO_FILL"}),
            # Only verified fills carry P&L (enforced by reconciliation).
            "hypothetical_pnl_verified_only": [
                r["hypothetical_pnl"] for r in members
                if r["hypothetical_pnl"] is not None],
            "verdict": ("OK" if len(resolved) >= 30
                        else "INSUFFICIENT_DATA"),
        }
    total_fields = len(rows) * len(REQUIRED)
    present = sum(1 for r in rows for f in REQUIRED if r.get(f) is not None)
    completeness = (present / total_fields) if total_fields else None
    return {
        "version": "blocked_80plus_gate_intersection_audit_v1",
        "records": rows,
        "groups": groups,
        "data_gap_group_signals": sum(
            1 for r in rows if r["intersection_group"] is None),
        "total_unique_80plus_signals": base["total_unique_80plus_signals"],
        "unique_independent_events": base["unique_independent_events"],
        "completeness": completeness,
        "completeness_ok": bool(completeness is not None
                                and completeness >= 0.95),
        # Clustering accuracy needs labelled ground truth; never invent it.
        "event_clustering_accuracy": None,
        "issues": base["issues"],
        "execution": "NONE",
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
    }
