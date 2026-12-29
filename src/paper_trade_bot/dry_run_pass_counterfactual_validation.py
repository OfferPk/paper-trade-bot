"""Dry-run PASS counterfactual validation v1 (diagnostic only, farzi paisa).

ChatGPT suggestion 2026-12-29 07:00 PKT: validate that dry-run PASS
candidates (e.g. PENDLE 89.40) stay observation/counterfactual only.
Never executes, never updates a trade ledger, never changes any gate
(volume/entry-price rules unchanged, Chief decision pending). A candle
touch is not a fill; missing data is DATA_GAP, never zero/guessed.
Consolidates entry_price_integrity_audit linkage via reference_price /
price_source fields instead of duplicating that audit.
"""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime

REQUIRED_FIELDS = (
    "signal_id", "event_id", "signal_timestamp", "raw_score",
    "effective_score", "gate_results", "friction_R", "volume_ratio",
    "RSI_value", "RSI_timestamp", "reference_price", "price_source",
    "counterfactual_status", "hypothetical_fill_evidence",
    "net_R_after_costs", "resolver_version",
)
HORIZONS = ("1H", "4H", "24H")
STATUSES = ("PENDING", "NO_FILL", "RESOLVED", "DATA_GAP")


def _parse(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def validate_record(raw):
    """Return one immutable validation record; input never mutated."""
    src = copy.deepcopy(raw) if isinstance(raw, dict) else {}
    rec = {f: src.get(f) for f in REQUIRED_FIELDS}
    rec["horizons"] = copy.deepcopy(src.get("horizons") or {})
    issues = []

    signal_ts, rsi_ts = _parse(rec["signal_timestamp"]), _parse(rec["RSI_timestamp"])
    if signal_ts is None:
        issues.append("missing_signal_timestamp")
    if rsi_ts is not None and signal_ts is not None and rsi_ts > signal_ts:
        issues.append("rsi_timestamp_after_signal")  # lookahead, reject
    if _num(rec["reference_price"]) is None:
        issues.append("missing_reference_price")
    if not isinstance(rec["gate_results"], dict) or not rec["gate_results"]:
        issues.append("missing_gate_results")

    # Candle touch alone is never fill evidence.
    evidence = rec["hypothetical_fill_evidence"]
    if isinstance(evidence, dict) and evidence.get("basis") == "candle_touch":
        issues.append("candle_touch_not_fill")
        evidence = None
    status = rec["counterfactual_status"]
    if status not in STATUSES:
        status = "PENDING"
    if status == "RESOLVED" and not evidence:
        status = "PENDING"
        issues.append("resolved_without_fill_evidence")
    if status in ("NO_FILL", "DATA_GAP", "PENDING"):
        rec["net_R_after_costs"] = None  # never invented
    # Cost components must not double-count into net R.
    costs = src.get("cost_components_R") or {}
    if isinstance(costs, dict) and costs.get("total_R") is not None:
        parts = sum(_num(costs.get(k)) or 0 for k in ("fees_R", "spread_R", "slippage_R"))
        if abs(parts - costs["total_R"]) > 1e-9:
            issues.append("cost_double_count_or_mismatch")
    # Horizons resolve separately; incomplete stays PENDING, missing DATA_GAP.
    for h in HORIZONS:
        entry = rec["horizons"].get(h)
        if entry is None:
            rec["horizons"][h] = {"status": "PENDING", "net_R": None}
        elif isinstance(entry, dict):
            if entry.get("candles_missing"):
                entry.update(status="DATA_GAP", net_R=None)
            elif not entry.get("complete"):
                entry.update(status="PENDING", net_R=None)

    rec["counterfactual_status"] = status
    rec["hypothetical_fill_evidence"] = evidence
    rec["issues"] = issues
    rec["valid"] = not issues
    rec["execution"] = "NONE"  # dry-run PASS is never an execution
    rec["gate_change_allowed"] = False
    rec["record_hash"] = hashlib.sha256(
        json.dumps({k: rec[k] for k in REQUIRED_FIELDS}, sort_keys=True, default=str).encode()
    ).hexdigest()
    return rec


def summarize(records):
    """Duplicate events count once; <30 independent resolved = INSUFFICIENT_DATA."""
    seen, unique = set(), []
    for r in records:
        key = r.get("event_id") or r.get("signal_id")
        if key in seen:
            continue
        seen.add(key)
        unique.append(r)
    resolved = [r for r in unique if r.get("counterfactual_status") == "RESOLVED"]
    complete = [r for r in unique if not r.get("issues")]
    completeness = (len(complete) / len(unique)) if unique else 0.0
    return {
        "events": len(unique),
        "resolved_independent": len(resolved),
        "completeness": completeness,
        "verdict": "INSUFFICIENT_DATA" if len(resolved) < 30 or completeness < 0.95 else "REVIEWABLE",
        "gate_change_allowed": False,
    }
