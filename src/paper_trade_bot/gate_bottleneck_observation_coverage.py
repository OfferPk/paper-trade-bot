"""Gate bottleneck + observation coverage audit (ChatGPT 2026-12-28 11:01).

DIAGNOSTIC ONLY, paper/shadow only. Rejected 80+ candidates and zero-leader
sympathy scans are observations, never executed trades or missed profit.
No gate, ledger, balance or win/loss mutation. Missing values stay None
(DATA_GAP, never zero), overlapping rejection reasons keep every label but
count as one independent event, and a limit-price touch is not a fill.
QAIDA-TABDEELI: NONE -- every gate remains unchanged.
"""
import copy
import hashlib
import json

HORIZONS = ("1H", "4H", "24H")
REQUIRED_CANDIDATE_FIELDS = (
    "signal_id", "event_id", "symbol", "direction", "timestamp",
    "raw_score", "effective_score", "volume_ratio", "friction_r",
    "macro_status", "primary_rejection_reason", "all_rejection_reasons",
    "regime", "gate_config_hash",
)
VOLUME_BANDS = (
    ("<0.5", 0.0, 0.5),
    ("0.5-<1.0", 0.5, 1.0),
    ("1.0-<1.5", 1.0, 1.5),
    ("1.5-<2.0", 1.5, 2.0),
    ("2.0-<3.0", 2.0, 3.0),
    ("3.0+", 3.0, None),
)
MIN_INDEPENDENT = 100
MIN_RESOLVED_FOR_ANY_CONCLUSION = 30
MIN_COMPLETENESS = 0.95
MIN_CLUSTERING = 0.95


def _record_hash(record):
    payload = json.dumps(record, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _normalise_horizon(result):
    """One horizon outcome; unverified/no fill carries no trade P&L."""
    res = copy.deepcopy(result or {})
    fill_status = res.get("fill_status")
    status = res.get("status") or "PENDING"
    if fill_status == "LIMIT_TOUCH":
        fill_status = "FILL_UNVERIFIED"
        status = "FILL_UNVERIFIED"
    verified_fill = fill_status == "FILLED"
    return {
        "status": status,
        "fill_status": fill_status,
        "gross_r": res.get("gross_r") if verified_fill else None,
        "total_cost_r": res.get("total_cost_r") if verified_fill else None,
        "net_r": res.get("net_r") if verified_fill else None,
        "data_gap_reason": res.get("data_gap_reason"),
    }


def candidate_observation_records(candidates):
    """Immutable-style records for rejected 80+ candidates; input read-only."""
    rows = copy.deepcopy(list(candidates))
    seen, out, duplicates = set(), [], 0
    for rec in rows:
        signal_id = rec.get("signal_id")
        if signal_id is not None and signal_id in seen:
            duplicates += 1
            continue
        if signal_id is not None:
            seen.add(signal_id)
        missing = [f for f in REQUIRED_CANDIDATE_FIELDS
                   if rec.get(f) is None]
        reasons = list(rec.get("all_rejection_reasons") or [])
        record = {f: copy.deepcopy(rec.get(f))
                  for f in REQUIRED_CANDIDATE_FIELDS}
        record.update({
            "all_rejection_reasons": reasons,
            "multi_gate": len(reasons) > 1,
            "missing_fields": missing,
            "status": "DATA_GAP" if missing else "OBSERVED",
            "horizons": {
                h: _normalise_horizon(
                    (rec.get("horizon_results") or {}).get(h))
                for h in HORIZONS
            },
            "execution_assumed": False,
            "counterfactual_only": True,
            "missed_profit": False,
        })
        record["record_hash"] = _record_hash(record)
        out.append(record)
    events = {r["event_id"] for r in out if r["event_id"]}
    return {
        "candidates": out,
        "duplicates_skipped": duplicates,
        "independent_events": len(events),
        "uncertain_events": sum(1 for r in out if not r["event_id"]),
    }


def _volume_band(ratio):
    if ratio is None:
        return "DATA_GAP"
    for label, low, high in VOLUME_BANDS:
        if ratio >= low and (high is None or ratio < high):
            return label
    return "DATA_GAP"


def gate_funnel_audit(checks):
    """Full per-check gate funnel; threshold itself is never changed.

    Each check may carry signal_id/event_id, direction_pass, volume_ratio,
    volume_baseline, trend_ema50_200, pullback_ema20_touched,
    ema20_reclaim, friction_r and all_rejection_reasons. A missing volume
    baseline makes the ratio unusable (DATA_GAP), never zero.
    """
    rows = copy.deepcopy(list(checks))
    seen_signals, duplicates = set(), 0
    bands = {label: 0 for label, _, _ in VOLUME_BANDS}
    bands["DATA_GAP"] = 0
    gate_failures, events = {}, set()
    direction_pass = direction_fail = signal_count = 0
    for rec in rows:
        signal_id = rec.get("signal_id")
        if signal_id is not None and signal_id in seen_signals:
            duplicates += 1
            continue
        if signal_id is not None:
            seen_signals.add(signal_id)
        signal_count += 1
        if rec.get("event_id"):
            events.add(rec["event_id"])
        if rec.get("direction_pass") is True:
            direction_pass += 1
        elif rec.get("direction_pass") is False:
            direction_fail += 1
        ratio = rec.get("volume_ratio")
        if rec.get("volume_baseline") is None:
            ratio = None
        bands[_volume_band(ratio)] += 1
        for reason in rec.get("all_rejection_reasons") or []:
            gate_failures[reason] = gate_failures.get(reason, 0) + 1
    return {
        "checks": signal_count,
        "duplicates_skipped": duplicates,
        "independent_events": len(events),
        "direction_pass": direction_pass,
        "direction_fail": direction_fail,
        "volume_bands": bands,
        "gate_failures": gate_failures,
        "volume_threshold_changed": False,
    }


def sympathy_coverage_audit(scans):
    """Zero-leader scans are valid observations unless data is missing."""
    rows = copy.deepcopy(list(scans))
    out = []
    for rec in rows:
        missing_symbols = list(rec.get("missing_symbols") or [])
        data_gap = bool(missing_symbols or rec.get("data_gap_reason")
                        or rec.get("correlation_coverage") is None)
        leader_count = rec.get("leader_count")
        if data_gap:
            status = "DATA_GAP"
        elif leader_count == 0:
            status = "NO_LEADER_FOUND"
        elif leader_count:
            status = "LEADER_FOUND"
        else:
            status = "DATA_GAP"
        out.append({
            "scan_id": rec.get("scan_id"),
            "timestamp": rec.get("timestamp"),
            "universe_size": rec.get("universe_size"),
            "leader_count": leader_count,
            "leader_rejection_reasons": list(
                rec.get("leader_rejection_reasons") or []),
            "correlation_coverage": rec.get("correlation_coverage"),
            "candidate_count": rec.get("candidate_count"),
            "approved_count": rec.get("approved_count"),
            "rejected_count": rec.get("rejected_count"),
            "finder_version": rec.get("finder_version"),
            "verifier_version": rec.get("verifier_version"),
            "missing_symbols": missing_symbols,
            "data_gap_reason": rec.get("data_gap_reason"),
            "status": status,
            "missed_profit": False,
        })
    statuses = {}
    for row in out:
        statuses[row["status"]] = statuses.get(row["status"], 0) + 1
    coverages = [r["correlation_coverage"] for r in out
                  if r["correlation_coverage"] is not None]
    return {
        "scans": out,
        "statuses": statuses,
        "mean_correlation_coverage": (
            sum(coverages) / len(coverages) if coverages else None),
    }


def validation_verdict(independent_resolved, completeness, clustering,
                       out_of_sample):
    """No performance/gate conclusion below the evidence bars."""
    checks = {
        "resolved_30_plus": (
            independent_resolved >= MIN_RESOLVED_FOR_ANY_CONCLUSION),
        "independent_100_plus": independent_resolved >= MIN_INDEPENDENT,
        "completeness_95_plus": completeness >= MIN_COMPLETENESS,
        "clustering_95_plus": clustering >= MIN_CLUSTERING,
        "out_of_sample": bool(out_of_sample),
    }
    return {
        "checks": checks,
        "verdict": ("ELIGIBLE_FOR_REVIEW" if all(checks.values())
                    else "INSUFFICIENT_DATA"),
        # Chief approval is still required even when eligible for review.
        "gate_change_allowed": False,
    }
