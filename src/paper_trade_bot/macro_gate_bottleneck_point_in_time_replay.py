"""Macro gate bottleneck point-in-time replay v1 (ChatGPT 2026-12-29 21:00).

DIAGNOSTIC ONLY, paper/shadow only. Verifies whether a macro rejection of an
80+ candidate reproduces from data available at signal time. Original gate
decisions are immutable; later compass data never rewrites them. A mismatch
is GATE_DECISION_MISMATCH and quarantined from the performance sample.
Missing values stay None (UNRESOLVED, never zero), overlapping rejection
reasons keep every label while counting one independent event, and a limit
touch is not a fill. QAIDA-TABDEELI: NONE -- every gate remains unchanged.
"""
import copy
import hashlib
import json

HORIZONS = ("1H", "4H", "24H")
REQUIRED_FIELDS = (
    "signal_id", "event_id", "symbol", "direction", "original_score",
    "signal_timestamp", "macro_data_timestamp", "btc_compass_status",
    "eth_compass_status", "macro_decision", "rejection_trace",
    "gate_config_hash", "strategy_version", "scout_volume_status",
    "friction_status", "choppy_status", "primary_rejection_reason",
    "all_rejection_reasons",
)
MIN_COMPLETENESS = 0.95
MIN_CLUSTERING = 0.95
MIN_RESOLVED_FOR_ANY_CONCLUSION = 30
MIN_INDEPENDENT_STRONG = 100


def _hash(record):
    payload = json.dumps(record, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _replay_macro_decision(rec):
    """Reproduce macro decision from point-in-time compass values only."""
    if rec.get("macro_data_timestamp") and rec.get("signal_timestamp") and \
            str(rec["macro_data_timestamp"]) > str(rec["signal_timestamp"]):
        return None, True
    btc, eth = rec.get("btc_compass_status"), rec.get("eth_compass_status")
    if btc is None or eth is None:
        return None, False
    passed = str(btc).lower() in ("pass", "bullish", "ok") and \
        str(eth).lower() in ("pass", "bullish", "ok")
    return ("PASS" if passed else "REJECTED"), False


def _horizon(result):
    res = copy.deepcopy(result or {})
    fill = res.get("fill_status")
    if fill == "LIMIT_TOUCH":
        fill = "FILL_UNVERIFIED"
    verified = fill == "FILLED"
    return {
        "status": res.get("status") or "PENDING",
        "fill_status": fill,
        "signal_movement_r": res.get("signal_movement_r"),
        "net_r": res.get("net_r") if verified else None,
    }


def macro_gate_bottleneck_point_in_time_replay(candidates):
    """Immutable replay records + verdict; input read-only, no execution."""
    rows = copy.deepcopy(list(candidates))
    seen, out, duplicates = set(), [], 0
    for rec in rows:
        sid = rec.get("signal_id")
        if sid is not None and sid in seen:
            duplicates += 1
            continue
        if sid is not None:
            seen.add(sid)
        record = {f: copy.deepcopy(rec.get(f)) for f in REQUIRED_FIELDS}
        reasons = list(rec.get("all_rejection_reasons") or [])
        record["all_rejection_reasons"] = reasons
        missing = [f for f in REQUIRED_FIELDS if record.get(f) is None]
        replayed, future = _replay_macro_decision(rec)
        original = rec.get("macro_decision")
        if future or replayed is None or original is None:
            replay_status = "UNRESOLVED"
        elif replayed == original:
            replay_status = "REPRODUCED"
        else:
            replay_status = "GATE_DECISION_MISMATCH"
        horizons = {h: _horizon((rec.get("horizon_results") or {}).get(h))
                    for h in HORIZONS}
        record.update({
            "missing_fields": missing,
            "future_macro_data_excluded": future,
            "replayed_macro_decision": replayed,
            "replay_status": replay_status,
            "quarantined": replay_status == "GATE_DECISION_MISMATCH",
            "horizon_results": horizons,
            "execution": None,
            "missed_profit": False,
        })
        record["record_hash"] = _hash({k: v for k, v in record.items()
                                       if k != "record_hash"})
        out.append(record)
    events = {r["event_id"] for r in out if r.get("event_id") is not None}
    resolved = sum(1 for r in out if not r["quarantined"] and
                   all(h["status"] == "RESOLVED"
                       for h in r["horizon_results"].values()))
    total_fields = len(out) * len(REQUIRED_FIELDS)
    present = total_fields - sum(len(r["missing_fields"]) for r in out)
    completeness = present / total_fields if total_fields else 0.0
    clustered = sum(1 for r in out if r.get("event_id") is not None)
    clustering = clustered / len(out) if out else 0.0
    verdict = "INSUFFICIENT_DATA"
    if resolved >= MIN_RESOLVED_FOR_ANY_CONCLUSION and \
            completeness >= MIN_COMPLETENESS and clustering >= MIN_CLUSTERING:
        verdict = "OBSERVATION_ONLY"
    return {
        "candidates": out,
        "duplicates_skipped": duplicates,
        "independent_events": len(events),
        "resolved_independent": resolved,
        "completeness": completeness,
        "clustering_accuracy": clustering,
        "verdict": verdict,
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
    }
