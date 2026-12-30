"""Cross-audit 2026-12-29 12:56 (diagnostic only, farzi paisa).

ChatGPT suggestion: reconcile the NEAR dry-run pass as counterfactual-only,
audit the approved live entry-price policy (Chief 2026-12-29 10:26 PKT:
signal from closed candles, entry from live public ticker with source and
timestamp, old closed 1H close is never a substitute, live unavailable
means entry blocked -- no fallback), and summarise scout-volume cohorts
with the 2x gate unchanged. Never executes, never changes any gate.
"""
from __future__ import annotations

import copy
from datetime import datetime

from .cross_audit_finalize_20261229_1056 import (
    audit_passed_signal,
    audit_rejected_signal,
)


def _parse(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def audit_near_counterfactual(record):
    """NEAR dry-run pass: one event, horizons not independent, no ledger."""
    base = audit_passed_signal(record)
    issues = list(base["issues"])
    r = record if isinstance(record, dict) else {}
    if r.get("ledger_type") == "paper":
        issues.append("counterfactual_in_paper_ledger")
    if r.get("execution") not in (None, "NONE", "DRY_RUN"):
        issues.append("dry_run_pass_executed")
    horizons = base["horizons"]
    return {
        **base,
        "symbol": r.get("symbol"),
        "horizon_status": {h: "PENDING" for h in horizons},
        "hypothetical_fill": None,
        "hypothetical_pnl": None,
        "issues": sorted(set(issues)),
        "status": "UNRESOLVED" if issues else "MATCH",
        "execution": "NONE",
        "gate_change_allowed": False,
    }


def audit_entry_price_policy(record):
    """Approved live-entry policy audit; missing live ticker = blocked."""
    r = copy.deepcopy(record) if isinstance(record, dict) else {}
    issues = []
    if r.get("signal_basis") != "closed_candles":
        issues.append("signal_not_closed_candles")
    if r.get("entry_price_kind") == "closed_1h_close":
        issues.append("closed_1h_close_used_as_entry")
    source = r.get("entry_price_source")
    entry_ts = _parse(r.get("entry_price_timestamp"))
    decision = _parse(r.get("decision_timestamp"))
    if not source:
        issues.append("missing_live_ticker_source")
    if entry_ts is None:
        issues.append("missing_live_ticker_timestamp")
    if decision is not None and entry_ts is not None and entry_ts > decision:
        issues.append("live_ticker_from_future")
    blocked = bool({"missing_live_ticker_source",
                    "missing_live_ticker_timestamp",
                    "closed_1h_close_used_as_entry"} & set(issues))
    return {
        "signal_id": r.get("signal_id"),
        "entry_status": "ENTRY_BLOCKED" if blocked else "ENTRY_PRICE_OK",
        "fallback_allowed": False,
        "ticker_age_seconds": (
            (decision - entry_ts).total_seconds()
            if decision is not None and entry_ts is not None else None),
        "issues": sorted(set(issues)),
        "gate_change_allowed": False,
    }


def scout_volume_cohorts(rows):
    """Cohort counts only; repeated event_id counts once, 2x gate intact."""
    bands = {"0.5-0.99": set(), "1.0-1.49": set(),
             "1.5-<2.0": set(), "2.0+_control": set(), "below_0.5": set()}
    unresolved = 0
    for row in rows or []:
        r = row if isinstance(row, dict) else {}
        ratio, event = r.get("scout_volume_ratio"), r.get("event_id")
        if ratio is None or not event:
            unresolved += 1
            continue
        if ratio < 0.5:
            band = "below_0.5"
        elif ratio < 1.0:
            band = "0.5-0.99"
        elif ratio < 1.5:
            band = "1.0-1.49"
        elif ratio < 2.0:
            band = "1.5-<2.0"
        else:
            band = "2.0+_control"
        bands[band].add(event)
    counts = {k: len(v) for k, v in bands.items()}
    return {
        "independent_events_by_cohort": counts,
        "unresolved": unresolved,
        "verdict": "INSUFFICIENT_DATA",
        "scout_volume_gate": 2.0,
        "gate_change_allowed": False,
    }


def audit_scan_1256(passed, rejected, entry_records):
    return {
        "passed": audit_near_counterfactual(passed),
        "rejected": [audit_rejected_signal(r) for r in rejected or []],
        "entry_price": [audit_entry_price_policy(r)
                        for r in entry_records or []],
        "execution": "NONE",
        "gate_change_allowed": False,
    }
