"""Cross-audit reconciliation v1 (diagnostic only, farzi paisa).

ChatGPT suggestion 2026-12-29 09:00 PKT: verify consistency across existing
diagnostic records (volume, macro, price-integrity, dry-run) instead of a new
strategy/rejection diagnostic. Never executes, never mixes the paper ledger
with hypothetical outcomes, never changes any gate. Missing record is
UNRESOLVED (never success); conflicting timestamps are quarantined;
completeness/clustering below 95% or too few events = INSUFFICIENT_DATA.
"""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime

REQUIRED_FIELDS = (
    "signal_id", "event_id", "strategy_version", "gate_config_hash",
    "diagnostic_source", "source_record_id", "decision_timestamp",
    "counterfactual_status", "data_quality_status", "reconciliation_status",
)
STATUSES = ("PENDING", "NO_FILL", "RESOLVED", "DATA_GAP")
RECONCILIATION = ("MATCH", "MISMATCH", "UNRESOLVED")


def _parse(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def reconcile(records, expected_sources=()):
    """Reconcile diagnostic records; inputs never mutated, idempotent."""
    srcs = [copy.deepcopy(r) if isinstance(r, dict) else {} for r in records]
    by_signal = {}
    for r in srcs:
        by_signal.setdefault(r.get("signal_id"), []).append(r)

    out, quarantined = [], []
    for signal_id, group in by_signal.items():
        # One signal in many diagnostics = one independent event.
        event_ids = {r.get("event_id") for r in group if r.get("event_id")}
        timestamps = {_parse(r.get("decision_timestamp")) for r in group}
        timestamps.discard(None)
        hashes = {r.get("gate_config_hash") for r in group if r.get("gate_config_hash")}
        present = {r.get("diagnostic_source") for r in group}
        missing = [s for s in expected_sources if s not in present]
        issues = []
        if len(event_ids) > 1:
            issues.append("multiple_event_ids_for_signal")
        if len(hashes) > 1:
            issues.append("gate_config_mismatch")
        if len(timestamps) > 1:
            issues.append("conflicting_timestamps")
        if missing:
            issues.append("missing_diagnostic_record")
        for r in group:
            if _parse(r.get("snapshot_timestamp")) and _parse(r.get("decision_timestamp")) \
                    and _parse(r["snapshot_timestamp"]) > _parse(r["decision_timestamp"]):
                issues.append("future_data_in_snapshot")
            if r.get("ledger_type") == "paper" and r.get("counterfactual_status") in STATUSES \
                    and r.get("hypothetical_outcome") is not None:
                issues.append("ledger_hypothetical_mixed")
        # Horizons of one event are not independent events.
        horizons = {r.get("horizon") for r in group if r.get("horizon")}
        rec = {
            "signal_id": signal_id,
            "event_id": next(iter(event_ids)) if len(event_ids) == 1 else None,
            "independent_events": 1 if event_ids else 0,
            "diagnostic_sources": sorted(p for p in present if p),
            "missing_sources": missing,
            "horizons": sorted(horizons),
            "issues": sorted(set(issues)),
            "gate_change_allowed": False,
            "execution": "NONE",
        }
        if "conflicting_timestamps" in rec["issues"]:
            rec["reconciliation_status"] = "UNRESOLVED"
            quarantined.append(rec)
        elif rec["issues"]:
            rec["reconciliation_status"] = "MISMATCH" if "missing_diagnostic_record" not in rec["issues"] else "UNRESOLVED"
        else:
            rec["reconciliation_status"] = "MATCH"
        # Original gate decision/score are copied immutably, never rewritten.
        rec["original_decisions"] = [
            {"source_record_id": r.get("source_record_id"),
             "gate_decision": copy.deepcopy(r.get("gate_decision")),
             "score": r.get("score")} for r in group]
        rec["record_hash"] = hashlib.sha256(json.dumps(
            {k: rec[k] for k in ("signal_id", "event_id", "diagnostic_sources", "issues")},
            sort_keys=True, default=str).encode()).hexdigest()
        out.append(rec)

    total = len(out)
    matched = sum(1 for r in out if r["reconciliation_status"] == "MATCH")
    completeness = (matched / total) if total else 0.0
    clustered = sum(1 for r in out if r["independent_events"] == 1)
    clustering = (clustered / total) if total else 0.0
    verdict = "INSUFFICIENT_DATA" if total < 30 or completeness < 0.95 or clustering < 0.95 else "REVIEWABLE"
    return {"records": out, "quarantined": quarantined, "events": total,
            "completeness": completeness, "clustering_accuracy": clustering,
            "unresolved": [r["signal_id"] for r in out if r["reconciliation_status"] == "UNRESOLVED"],
            "verdict": verdict, "gate_change_allowed": False}
