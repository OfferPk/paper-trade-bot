"""Macro/scout rejection point-in-time audit (ChatGPT 2026-12-28 13:51).

DIAGNOSTIC ONLY, paper/shadow only. High-score candidates rejected by the
macro and/or scout-volume gates are counterfactual observations, never
executed trades, fills, wins or missed profit. The original point-in-time
decision is immutable: later macro data never rewrites it, and macro inputs
timestamped after the signal are excluded (future data cannot enter the
decision record). Missing values stay None (DATA_GAP, never zero), a limit
price touch is not a fill, and overlapping rejection reasons keep every
label while counting as one independent event.
QAIDA-TABDEELI: NONE -- every gate remains unchanged.
"""
import copy
import hashlib
import json

HORIZONS = ("1H", "4H", "24H")
COHORT_MACRO = "MACRO_REJECTED_80_PLUS"
COHORT_SCOUT = "SCOUT_VOLUME_REJECTED_80_PLUS"
COHORT_BOTH = "BOTH_MACRO_AND_SCOUT_REJECTED_80_PLUS"
REQUIRED_FIELDS = (
    "signal_id", "event_id", "experiment_id", "symbol", "direction",
    "signal_timestamp", "candle_close_timestamp", "source_data_timestamp",
    "raw_score", "effective_score", "volume_ratio", "volume_baseline",
    "macro_inputs", "macro_status", "friction_r",
    "primary_rejection_reason", "all_rejection_reasons",
    "gate_config_hash", "strategy_version",
)
COST_COMPONENTS = ("spread_r", "slippage_r", "fees_r")
MIN_INDEPENDENT = 100
MIN_RESOLVED_FOR_ANY_CONCLUSION = 30
MIN_COMPLETENESS = 0.95
MIN_CLUSTERING = 0.95


def _record_hash(record):
    payload = json.dumps(record, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cohort_labels(reasons):
    """Cohort labels for one candidate; overlap keeps every label."""
    reasons = set(reasons or [])
    macro = "macro" in reasons
    scout = "scout_volume" in reasons
    labels = []
    if macro and scout:
        labels.append(COHORT_BOTH)
    elif macro:
        labels.append(COHORT_MACRO)
    elif scout:
        labels.append(COHORT_SCOUT)
    return labels


def _point_in_time_macro(rec):
    """Macro inputs usable at signal time; future inputs are excluded."""
    inputs = copy.deepcopy(rec.get("macro_inputs"))
    signal_ts = rec.get("signal_timestamp")
    if not isinstance(inputs, dict):
        return inputs, False
    input_ts = inputs.get("timestamp")
    if input_ts and signal_ts and str(input_ts) > str(signal_ts):
        return None, True
    return inputs, False


def _normalise_horizon(result):
    """One horizon outcome; unverified/no fill carries no trade P&L."""
    res = copy.deepcopy(result or {})
    fill_status = res.get("fill_status")
    status = res.get("status") or "PENDING"
    if fill_status == "LIMIT_TOUCH":
        fill_status = "FILL_UNVERIFIED"
        status = "FILL_UNVERIFIED"
    verified_fill = fill_status == "FILLED"
    costs = {c: res.get(c) for c in COST_COMPONENTS}
    if verified_fill and all(v is not None for v in costs.values()):
        total_cost = sum(costs.values())
    else:
        total_cost = None
    gross = res.get("gross_r") if verified_fill else None
    net = (gross - total_cost
           if gross is not None and total_cost is not None else None)
    return {
        "status": status,
        "fill_status": fill_status,
        "gross_r": gross,
        "spread_r": costs["spread_r"] if verified_fill else None,
        "slippage_r": costs["slippage_r"] if verified_fill else None,
        "fees_r": costs["fees_r"] if verified_fill else None,
        "total_cost_r": total_cost,
        "net_r": net,
        "data_gap_reason": res.get("data_gap_reason"),
    }


def macro_scout_rejection_point_in_time_audit(candidates):
    """Immutable point-in-time records + cohort verdict; input read-only."""
    rows = copy.deepcopy(list(candidates))
    seen, out, duplicates = set(), [], 0
    for rec in rows:
        signal_id = rec.get("signal_id")
        if signal_id is not None and signal_id in seen:
            duplicates += 1
            continue
        if signal_id is not None:
            seen.add(signal_id)
        macro_inputs, future_excluded = _point_in_time_macro(rec)
        record = {f: copy.deepcopy(rec.get(f)) for f in REQUIRED_FIELDS}
        record["macro_inputs"] = macro_inputs
        reasons = list(rec.get("all_rejection_reasons") or [])
        record["all_rejection_reasons"] = reasons
        missing = [f for f in REQUIRED_FIELDS if record.get(f) is None]
        record.update({
            "cohorts": cohort_labels(reasons),
            "future_macro_data_excluded": future_excluded,
            "missing_fields": missing,
            "status": "DATA_GAP" if missing else "OBSERVED",
            "decision": "REJECTED",
            "execution": None,
            "counterfactual_only": True,
            "missed_profit": False,
            "horizons": {
                h: _normalise_horizon(
                    (rec.get("horizon_results") or {}).get(h))
                for h in HORIZONS
            },
        })
        record["record_hash"] = _record_hash(record)
        out.append(record)

    events = {r["event_id"] for r in out if r["event_id"]}
    uncertain = sum(1 for r in out if not r["event_id"])
    cohort_events = {}
    for label in (COHORT_MACRO, COHORT_SCOUT, COHORT_BOTH):
        cohort_events[label] = len({
            r["event_id"] for r in out
            if label in r["cohorts"] and r["event_id"]})
    total_fields = len(out) * len(REQUIRED_FIELDS)
    present = total_fields - sum(len(r["missing_fields"]) for r in out)
    completeness = present / total_fields if total_fields else None
    clustering = (len(events) / (len(events) + uncertain)
                  if (len(events) + uncertain) else None)
    resolved_events = len({
        r["event_id"] for r in out if r["event_id"] and any(
            h["status"] in ("RESOLVED", "NO_FILL")
            for h in r["horizons"].values())})
    if resolved_events < MIN_RESOLVED_FOR_ANY_CONCLUSION:
        verdict = "INSUFFICIENT_DATA"
    elif (resolved_events < MIN_INDEPENDENT
          or completeness is None or completeness < MIN_COMPLETENESS
          or clustering is None or clustering < MIN_CLUSTERING):
        verdict = "INSUFFICIENT_DATA"
    else:
        verdict = "READY_FOR_REVIEW"
    return {
        "candidates": out,
        "duplicates_skipped": duplicates,
        "independent_events": len(events),
        "uncertain_events": uncertain,
        "cohort_independent_events": cohort_events,
        "resolved_independent_events": resolved_events,
        "completeness": completeness,
        "clustering": clustering,
        "verdict": verdict,
        "gate_change_allowed": False,
    }


def resolve_horizons(existing, new_results):
    """Idempotent resolver: re-running never duplicates an outcome.

    ``existing`` maps (signal_id, horizon) -> outcome dict. Already
    resolved/no-fill outcomes are kept as-is; only PENDING or absent
    horizons accept a new result. Horizons resolve independently.
    """
    merged = copy.deepcopy(dict(existing or {}))
    for (signal_id, horizon), result in (new_results or {}).items():
        if horizon not in HORIZONS:
            continue
        key = (signal_id, horizon)
        current = merged.get(key)
        if current and current.get("status") in ("RESOLVED", "NO_FILL"):
            continue
        merged[key] = _normalise_horizon(result)
    return merged
