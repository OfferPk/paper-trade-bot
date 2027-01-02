"""effective_score_gate_reconciliation_v1 (ChatGPT CEO 2027-01-02 09:01 PKT).

Report-only diagnostic, paper/shadow only. Integrates with the existing
score/cap/gate-attribution audits; it is NOT an execution module and never
mutates a ledger or changes any gate. Raw score is never overwritten, cap
and effective score stay immutable, one candidate with overlapping
rejection reasons is one independent event, friction is compared on its
exact unrounded value, future macro data is excluded, the volume baseline
is point-in-time, incomplete horizons stay PENDING, NO_FILL never enters
P&L, and RESEARCH_READY is sample sufficiency only, never proven edge.
QAIDA-TABDEELI: NONE.
"""
import copy
import hashlib
import json
from decimal import Decimal, InvalidOperation

FRICTION_THRESHOLD_R = Decimal("0.20")
SCORE_THRESHOLD = Decimal("80")
MIN_COMPLETENESS = 0.95
REQUIRED_FIELDS = (
    "signal_id", "event_id", "symbol", "timestamp", "raw_score",
    "score_components", "regime", "cap_reason", "effective_score",
    "macro_state", "macro_source_timestamp", "friction_r",
    "scout_volume_ratio", "volume_baseline", "volume_baseline_timestamp",
    "gates", "final_rejection_reason", "config_version",
    "counterfactual_status", "data_quality_status",
)
CATEGORIES = (
    "raw_80plus_capped_below_80",
    "effective_80plus_macro_fail",
    "effective_80plus_friction_fail",
    "effective_80plus_scout_volume_fail",
    "multiple_gates_fail",
    "all_gates_pass_dry_run_only",
)


def _hash(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _dec(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _verdict(independent, completeness):
    if completeness < MIN_COMPLETENESS:
        return "DATA_INSUFFICIENT"
    if independent >= 100:
        return "STRONGER_EVIDENCE"
    if independent >= 50:
        return "RESEARCH_READY"
    if independent >= 30:
        return "PRELIMINARY"
    if independent >= 20:
        return "EXPLORATORY_ONLY"
    return "DATA_INSUFFICIENT"


def effective_score_gate_reconciliation(candidates, existing_audit=None):
    """Immutable reconciliation; input read-only, ledgers never mutated.

    existing_audit optionally maps signal_id -> iterable of failed gates
    from the existing audit; unexplained mismatches are counted. Only
    raw-score 80+ candidates are audited; the configured comparison is
    >= 80 exactly (79.99 never rounds up, exactly 80 passes the score
    comparison), matching the existing configured operator.
    """
    rows = copy.deepcopy(list(candidates))
    audit = copy.deepcopy(existing_audit or {})
    seen, out, duplicates, below_raw = set(), [], 0, 0
    for rec in rows:
        sid = rec.get("signal_id")
        if sid is not None and sid in seen:
            duplicates += 1
            continue
        if sid is not None:
            seen.add(sid)
        raw = _dec(rec.get("raw_score"))
        if raw is None or raw < SCORE_THRESHOLD:
            below_raw += 1
            continue
        record = {f: copy.deepcopy(rec.get(f)) for f in REQUIRED_FIELDS}
        missing = [f for f in REQUIRED_FIELDS if record.get(f) is None]
        gates = dict(record.get("gates") or {})
        friction = _dec(record.get("friction_r"))
        if friction is not None:  # exact unrounded comparison
            gates["friction"] = "PASS" if friction <= FRICTION_THRESHOLD_R else "FAIL"
        failed = sorted(k for k, v in gates.items()
                        if str(v).upper() in ("FAIL", "REJECTED"))
        effective = _dec(record.get("effective_score"))
        ts = record.get("timestamp")
        future_macro = (
            record.get("macro_source_timestamp") is not None and ts is not None
            and str(record["macro_source_timestamp"]) > str(ts))
        future_baseline = (
            record.get("volume_baseline_timestamp") is not None and ts is not None
            and str(record["volume_baseline_timestamp"]) > str(ts))
        # Category: exactly one primary bucket per candidate.
        if effective is not None and effective < SCORE_THRESHOLD:
            category = "raw_80plus_capped_below_80"
        elif not failed:
            category = "all_gates_pass_dry_run_only"
        elif len(failed) > 1:
            category = "multiple_gates_fail"
        elif failed == ["macro"]:
            category = "effective_80plus_macro_fail"
        elif failed == ["friction"]:
            category = "effective_80plus_friction_fail"
        elif failed in (["scout_volume"], ["scout-volume"]):
            category = "effective_80plus_scout_volume_fail"
        else:
            category = "multiple_gates_fail"
        status = record.get("counterfactual_status") or "PENDING"
        if status not in ("PENDING", "RESOLVED", "NO_FILL", "DATA_GAP", "INVALID"):
            status = "INVALID"
        if rec.get("candle_complete") is False and status == "RESOLVED":
            status = "PENDING"
        pnl = rec.get("counterfactual_pnl") if status == "RESOLVED" else None
        record.update({
            "gates": gates, "failed_gates": failed, "category": category,
            "friction_threshold_r": str(FRICTION_THRESHOLD_R),
            "future_macro_data_excluded": future_macro,
            "future_volume_baseline_excluded": future_baseline,
            "counterfactual_status": status, "counterfactual_pnl": pnl,
            "missing_fields": missing, "execution": None,
        })
        record["record_hash"] = _hash(record)
        out.append(record)
    usable = [r for r in out if not r["future_macro_data_excluded"]
              and not r["future_volume_baseline_excluded"]]
    events = {r["event_id"] for r in usable if r.get("event_id") is not None}
    by_category = {c: set() for c in CATEGORIES}
    for r in usable:
        if r.get("event_id") is not None:
            by_category[r["category"]].add(r["event_id"])
    total_fields = len(out) * len(REQUIRED_FIELDS)
    present = total_fields - sum(len(r["missing_fields"]) for r in out)
    completeness = present / total_fields if total_fields else 0.0
    mismatches = [r.get("signal_id") for r in out
                  if audit.get(r.get("signal_id")) is not None
                  and sorted(audit[r["signal_id"]]) != r["failed_gates"]]
    result = {
        "candidates": out,
        "duplicates_skipped": duplicates,
        "below_raw_80_excluded": below_raw,
        "independent_events": len(events),
        "category_independent_events": {c: len(s) for c, s in by_category.items()},
        "completeness": completeness,
        "verdict": _verdict(len(events), completeness),
        "unexplained_reconciliation_mismatches": len(mismatches),
        "mismatch_signal_ids": mismatches,
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
        "research_only": True,
    }
    result["result_hash"] = _hash(result)
    return result
