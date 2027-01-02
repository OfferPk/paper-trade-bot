"""High-score rejection attribution reconciliation v1 (ChatGPT CEO 2027-01-02 07:00).

DIAGNOSTIC ONLY, paper/shadow only, research-only output. Reconciles why
80+ candidates were rejected (score cap, choppy, macro, friction, scout
volume, other gates) inside the existing gate-attribution/counterfactual
audit framework; it is not a trading engine and never mutates a ledger.
Raw and effective/capped scores are kept apart, friction is compared to
the exact 0.20R threshold without rounding, macro data after the signal
is excluded, duplicate scans never create duplicate events, overlapping
candidates from one market episode count once, NO_FILL/DATA_GAP never
invent P&L, and RESEARCH_READY means sample sufficient for analysis only,
never a proven edge. QAIDA-TABDEELI: NONE.
"""
import copy
import hashlib
import json
from decimal import Decimal, InvalidOperation

FRICTION_THRESHOLD_R = Decimal("0.20")
MIN_COMPLETENESS = 0.95
REQUIRED_FIELDS = (
    "signal_id", "event_id", "symbol", "timestamp", "raw_score",
    "effective_score", "regime", "cap_reason", "macro_state",
    "macro_source_timestamp", "friction_r", "scout_volume_ratio",
    "gates", "final_rejection_reason", "config_version",
    "counterfactual_status",
)
COUNTERFACTUAL_STATUSES = ("PENDING", "RESOLVED", "NO_FILL", "DATA_GAP", "INVALID")


def _hash(obj):
    payload = json.dumps(obj, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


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


def _friction_gate(friction_r):
    """Exact threshold comparison; rounding never creates a false pass."""
    if friction_r is None:
        return None
    try:
        value = Decimal(str(friction_r))
    except InvalidOperation:
        return None
    return "PASS" if value <= FRICTION_THRESHOLD_R else "FAIL"


def high_score_rejection_attribution_reconciliation(candidates, existing_audit=None):
    """Immutable reconciliation; input read-only, ledgers never mutated.

    existing_audit optionally maps signal_id -> iterable of rejection
    reasons from the existing audit; unexplained mismatches are counted.
    """
    rows = copy.deepcopy(list(candidates))
    audit = copy.deepcopy(existing_audit or {})
    seen, out, duplicates = set(), [], 0
    for rec in rows:
        sid = rec.get("signal_id")
        if sid is not None and sid in seen:
            duplicates += 1
            continue
        if sid is not None:
            seen.add(sid)
        record = {f: copy.deepcopy(rec.get(f)) for f in REQUIRED_FIELDS}
        missing = [f for f in REQUIRED_FIELDS if record.get(f) is None]
        gates = dict(record.get("gates") or {})
        # Friction gate is derived exactly, never trusted from rounding.
        derived = _friction_gate(record.get("friction_r"))
        if derived is not None:
            gates["friction"] = derived
        failed = sorted(k for k, v in gates.items()
                        if str(v).upper() in ("FAIL", "REJECTED"))
        ts = record.get("timestamp")
        future_macro = (
            record.get("macro_source_timestamp") is not None and ts is not None
            and str(record["macro_source_timestamp"]) > str(ts))
        status = record.get("counterfactual_status") or "PENDING"
        if status not in COUNTERFACTUAL_STATUSES:
            status = "INVALID"
        if rec.get("candle_complete") is False and status == "RESOLVED":
            status = "PENDING"  # incomplete candle/horizon never resolves
        pnl = rec.get("counterfactual_pnl")
        if status != "RESOLVED":
            pnl = None  # NO_FILL/DATA_GAP/PENDING/INVALID never invent P&L
        record.update({
            "gates": gates,
            "failed_gates": failed,
            "friction_threshold_r": str(FRICTION_THRESHOLD_R),
            "future_macro_data_excluded": future_macro,
            "counterfactual_status": status,
            "counterfactual_pnl": pnl,
            "missing_fields": missing,
            "execution": None,
        })
        record["record_hash"] = _hash(record)
        out.append(record)
    usable = [r for r in out if not r["future_macro_data_excluded"]]
    events = {r["event_id"] for r in usable if r.get("event_id") is not None}
    # Independent events per rejection category (one episode counts once).
    by_category = {}
    for r in usable:
        if r.get("event_id") is None:
            continue
        for gate in r["failed_gates"]:
            by_category.setdefault(gate, set()).add(r["event_id"])
    total_fields = len(out) * len(REQUIRED_FIELDS)
    present = total_fields - sum(len(r["missing_fields"]) for r in out)
    completeness = present / total_fields if total_fields else 0.0
    mismatches = []
    for r in out:
        expected = audit.get(r.get("signal_id"))
        if expected is not None and sorted(expected) != r["failed_gates"]:
            mismatches.append(r.get("signal_id"))
    result = {
        "candidates": out,
        "duplicates_skipped": duplicates,
        "independent_events": len(events),
        "category_independent_events": {k: len(v) for k, v in sorted(by_category.items())},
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
