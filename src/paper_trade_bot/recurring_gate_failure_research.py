"""Recurring gate-failure research v1 (diagnostic only, farzi paisa).

ChatGPT guide suggestion 2026-12-27: measure whether recurring gate
rejections (friction / scout-volume / funding) are calculated correctly
and what rejected signals would have done counterfactually, before any
gate change is even considered. This module never blocks or opens an
entry and never changes a gate threshold. Missing values stay None
(DATA_GAP); zero is only kept when actually measured as zero.
"""

REQUIRED_FIELDS = (
    "signal_id", "event_id", "experiment_id", "symbol",
    "signal_ts", "candle_close_ts", "source_data_ts",
    "raw_score", "effective_score", "shadow_cap_applied",
    "shadow_cap_reason", "gate_config_hash",
    "primary_rejection_reason", "all_rejection_reasons",
    "spread_r", "slippage_r", "fee_r", "other_cost_r", "total_friction_r",
    "scout_volume_ratio", "volume_baseline", "volume_source_ts",
    "funding_rate", "funding_interval", "funding_timestamp",
    "fill_status", "gross_r", "net_r", "resolver_status",
    "resolver_version", "data_gap_reason", "strategy_version",
)

FRICTION_COHORTS = ("<=0.20", "0.20-0.22", ">0.22-0.25", ">0.25-0.30", ">0.30")
SCOUT_COHORTS = ("<0.5", "0.5-0.99", "1.0-1.49", "1.5-<2.0", "2.0+")


def friction_cohort(total_friction_r):
    if total_friction_r is None:
        return None
    if total_friction_r <= 0.20:
        return "<=0.20"
    if total_friction_r <= 0.22:
        return "0.20-0.22"
    if total_friction_r <= 0.25:
        return ">0.22-0.25"
    if total_friction_r <= 0.30:
        return ">0.25-0.30"
    return ">0.30"


def scout_cohort(scout_volume_ratio):
    if scout_volume_ratio is None:
        return None
    if scout_volume_ratio < 0.5:
        return "<0.5"
    if scout_volume_ratio < 1.0:
        return "0.5-0.99"
    if scout_volume_ratio < 1.5:
        return "1.0-1.49"
    if scout_volume_ratio < 2.0:
        return "1.5-<2.0"
    return "2.0+"


def funding_cohort(record):
    rate = record.get("funding_rate")
    if rate is None:
        return "unavailable"
    if record.get("funding_timestamp") is None:
        return "invalid_timestamp"
    return "positive" if rate > 0 else "negative" if rate < 0 else "zero"


def _net_r(record):
    """Net R only when gross and every cost component are measured."""
    parts = [record.get(k) for k in
             ("gross_r", "spread_r", "slippage_r", "fee_r", "other_cost_r")]
    if any(p is None for p in parts):
        return None
    if record.get("fill_status") in ("NO_FILL", "PENDING", "DATA_GAP"):
        return None
    return parts[0] - sum(parts[1:])


def recurring_gate_failure_research_v1(records, expected_gate_config_hash=None):
    """Reconcile rejected/passed 80+ records into one research dataset.

    Returns counts, cohort tallies (overlap counted per record, never
    summed as independent events), data-quality issues and a verdict.
    Independent events are distinct event_id values; duplicate signal_id
    ingestion is counted once.
    """
    seen_signals = set()
    issues = []
    kept = []
    duplicates = 0
    for rec in records or []:
        sid = rec.get("signal_id")
        if sid is not None and sid in seen_signals:
            duplicates += 1
            continue
        if sid is not None:
            seen_signals.add(sid)
        kept.append(rec)

    raw_80 = effective_80 = capped = 0
    friction_counts = {c: 0 for c in FRICTION_COHORTS}
    scout_counts = {c: 0 for c in SCOUT_COHORTS}
    funding_counts = {}
    reason_counts = {}
    complete = 0
    resolved_events = set()

    for rec in kept:
        raw = rec.get("raw_score")
        eff = rec.get("effective_score")
        if raw is not None and raw >= 80:
            raw_80 += 1
        if eff is not None and eff >= 80:
            effective_80 += 1
        if rec.get("shadow_cap_applied"):
            capped += 1
            if eff is not None and eff >= 80:
                issues.append({"signal_id": rec.get("signal_id"),
                               "issue": "CAPPED_COUNTED_AS_EFFECTIVE"})
        missing = [f for f in REQUIRED_FIELDS if rec.get(f) is None]
        if not missing:
            complete += 1
        elif rec.get("data_gap_reason") is None:
            issues.append({"signal_id": rec.get("signal_id"),
                           "issue": "MISSING_FIELDS_NO_GAP_REASON",
                           "fields": missing})
        if (expected_gate_config_hash is not None
                and rec.get("gate_config_hash") not in (None, expected_gate_config_hash)):
            issues.append({"signal_id": rec.get("signal_id"),
                           "issue": "GATE_CONFIG_MISMATCH"})
        fc = friction_cohort(rec.get("total_friction_r"))
        if fc:
            friction_counts[fc] += 1
        sc = scout_cohort(rec.get("scout_volume_ratio"))
        if sc:
            scout_counts[sc] += 1
        fund = funding_cohort(rec)
        funding_counts[fund] = funding_counts.get(fund, 0) + 1
        for reason in rec.get("all_rejection_reasons") or []:
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
        if rec.get("resolver_status") == "RESOLVED" and rec.get("event_id"):
            resolved_events.add(rec["event_id"])

    total = len(kept)
    completeness = (complete / total) if total else None
    independent_resolved = len(resolved_events)
    if independent_resolved < 30 or (completeness is not None and completeness < 0.95):
        verdict = "INSUFFICIENT_DATA"
    elif independent_resolved < 50:
        verdict = "INITIAL_COMPARISON_ONLY"
    elif independent_resolved < 100:
        verdict = "STRONGER_VALIDATION_PENDING"
    else:
        verdict = "REVIEW_ELIGIBLE_CHIEF_APPROVAL_REQUIRED"

    return {
        "diagnostic_only": True,
        "blocks_entry": False,
        "records": total,
        "duplicate_signals_ignored": duplicates,
        "raw_80plus": raw_80,
        "effective_80plus": effective_80,
        "shadow_capped": capped,
        "reconciles": raw_80 == effective_80 + sum(
            1 for r in kept
            if (r.get("raw_score") or 0) >= 80
            and (r.get("effective_score") is None or r["effective_score"] < 80)),
        "friction_cohorts": friction_counts,
        "scout_cohorts": scout_counts,
        "funding_cohorts": funding_counts,
        "rejection_reason_counts_overlap": reason_counts,
        "completeness": completeness,
        "independent_resolved_events": independent_resolved,
        "issues": issues,
        "verdict": verdict,
    }
