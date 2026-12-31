"""Dry-run PASS vs rejected signal quality audit v1 (diagnostic only).

ChatGPT suggestion 2026-12-31 13:01 PKT: compare all-gates PASS dry-run
signals (e.g. GRVTUSDT 87.75) against scout-volume / friction / choppy /
stop-cap-anti-chase rejections. Counterfactual only: never executes, never
mutates any ledger, never changes a gate. NO_FILL has no P&L, missing data
is DATA_GAP/None (never zero), future/incomplete candles are rejected,
duplicate market episodes count once, delayed wins are not on-time
evidence. Verdict INSUFFICIENT_DATA unless data completeness and event
clustering are both >= 95%.
"""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime

GROUPS = ("pass", "scout_volume", "friction", "choppy", "stop_cap_anti_chase")
HORIZONS = ("1H", "4H", "24H")
REQUIRED = ("signal_id", "event_id", "symbol", "signal_timestamp",
            "score_components", "rejection_reasons", "config_version")


def _parse(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def audit_record(raw, expected_config=None):
    """One immutable audit record; input never mutated, nothing executed."""
    src = copy.deepcopy(raw) if isinstance(raw, dict) else {}
    rec = {f: src.get(f) for f in REQUIRED}
    group = src.get("group") if src.get("group") in GROUPS else None
    rec["group"] = group
    rec["regime"] = src.get("regime")
    rec["evidence_bucket"] = src.get("evidence_bucket") or "on_time"
    issues = []
    if group is None:
        issues.append("unknown_group")
    for f in REQUIRED:
        if rec[f] in (None, "", {}, []):
            issues.append(f"missing_{f}")
    if expected_config and rec["config_version"] not in (None, expected_config):
        issues.append("config_mismatch")
    signal_ts = _parse(rec["signal_timestamp"])
    horizons = {}
    for h in HORIZONS:
        entry = copy.deepcopy((src.get("horizons") or {}).get(h) or {})
        status = entry.get("status") or "PENDING"
        candle_ts = _parse(entry.get("candle_timestamp"))
        if candle_ts is not None and signal_ts is not None and candle_ts > signal_ts \
                and status == "RESOLVED" and not entry.get("complete"):
            status, issues = "PENDING", issues + [f"{h}_incomplete_candle"]
        if entry.get("candles_missing"):
            status = "DATA_GAP"
        if entry.get("fill_status") == "NO_FILL":
            status = "NO_FILL"
        net = _num(entry.get("net_R_after_costs")) if status == "RESOLVED" else None
        horizons[h] = {"status": status, "net_R_after_costs": net}
    rec["horizons"] = horizons
    # Cost components must reconcile, never double-count.
    costs = src.get("cost_components_R") or {}
    if isinstance(costs, dict) and _num(costs.get("total_R")) is not None:
        parts = [costs.get(k) for k in ("fees_R", "spread_R", "slippage_R")]
        if any(_num(p) is None for p in parts):
            issues.append("cost_component_missing")
        elif abs(sum(parts) - costs["total_R"]) > 1e-9:
            issues.append("cost_double_count_or_mismatch")
    rec["issues"] = sorted(set(issues))
    rec["complete"] = not rec["issues"]
    rec["execution"] = "NONE"
    rec["ledger_mutation"] = "NONE"
    rec["gate_change_allowed"] = False
    rec["record_hash"] = hashlib.sha256(
        json.dumps({k: rec[k] for k in REQUIRED + ("group",)},
                   sort_keys=True, default=str).encode()).hexdigest()
    return rec


def summarize(records, clustering_accuracy=None):
    """Duplicate episodes count once; delayed wins excluded from on-time."""
    seen, unique, duplicates = set(), [], 0
    for r in records:
        key = r.get("event_id") or r.get("signal_id")
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        unique.append(r)
    groups = {}
    for g in GROUPS:
        rows = [r for r in unique if r.get("group") == g]
        on_time = [r for r in rows if r.get("evidence_bucket") != "delayed_signal"]
        resolved = [r for r in on_time
                    if r["horizons"]["24H"]["status"] == "RESOLVED"
                    and r["horizons"]["24H"]["net_R_after_costs"] is not None]
        nets = [r["horizons"]["24H"]["net_R_after_costs"] for r in resolved]
        wins = sum(n for n in nets if n > 0)
        losses = -sum(n for n in nets if n < 0)
        groups[g] = {
            "events": len(rows),
            "resolved_on_time": len(resolved),
            "expectancy_R": (sum(nets) / len(nets)) if nets else None,
            "profit_factor": (wins / losses) if losses > 0 else None,
            "symbols": sorted({r["symbol"] for r in rows if r.get("symbol")}),
        }
    completeness = (sum(r["complete"] for r in unique) / len(unique)) if unique else 0.0
    clustering = clustering_accuracy if _num(clustering_accuracy) is not None else None
    verdict = ("REVIEWABLE" if completeness >= 0.95 and clustering is not None
               and clustering >= 0.95 else "INSUFFICIENT_DATA")
    return {"events": len(unique), "duplicates_skipped": duplicates,
            "groups": groups, "completeness": completeness,
            "clustering_accuracy": clustering, "verdict": verdict,
            "execution": "NONE", "gate_change_allowed": False}
