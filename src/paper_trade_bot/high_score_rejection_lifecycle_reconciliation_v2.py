"""Report-only high-score rejection lifecycle reconciliation v2.

ChatGPT CEO suggestion 2027-01-02 14:58 PKT. Diagnostic only: no gate,
ledger, balance or execution change. Paper/shadow only. Traces raw 80+
candidates raw->cap->effective->gates->rejection->counterfactual.
"""
from __future__ import annotations
import copy, hashlib, json

STAGES = ("raw_score", "cap", "effective_score", "gate_results",
          "rejection", "counterfactual")
HORIZONS = ("1H", "4H", "24H")
REQUIRED = ("signal_id", "event_id", "signal_ts", "raw_score",
            "effective_score", "volume_ratio", "friction_r",
            "regime", "macro_state", "config_version", "gate_results")


def verdict(independent_events, completeness_pct):
    if completeness_pct is None or completeness_pct < 95:
        return "DATA_INSUFFICIENT"
    n = int(independent_events)
    if n < 20:
        return "INSUFFICIENT_DATA"
    if n < 30:
        return "EXPLORATORY_ONLY"
    if n < 50:
        return "PRELIMINARY"
    if n < 100:
        return "RESEARCH_READY"
    return "STRONGER_EVIDENCE"


def lifecycle_row(rec):
    """One immutable lifecycle row; missing data stays None, never zero."""
    gates = rec.get("gate_results") or {}
    failed = [g for g, ok in gates.items() if ok is False]
    status = rec.get("fill_status") or "PENDING"
    horizons = {h: (rec.get("horizons") or {}).get(h, "PENDING")
                for h in HORIZONS}
    # Pending horizon is never prematurely classified as resolved.
    resolved = all(v not in (None, "PENDING") for v in horizons.values())
    net = None
    if status not in ("NO_FILL", "DATA_GAP", "PENDING") and resolved:
        if rec.get("gross") is not None and rec.get("costs") is not None:
            net = float(rec["gross"]) - float(rec["costs"])  # costs once
    raw, eff = rec.get("raw_score"), rec.get("effective_score")
    mismatches = []
    if raw is not None and eff is not None and float(eff) > float(raw):
        mismatches.append("effective_above_raw")
    if rec.get("macro_ts") and rec.get("signal_ts") \
            and rec["macro_ts"] > rec["signal_ts"]:
        mismatches.append("macro_lookahead")
    complete = all(rec.get(k) is not None for k in REQUIRED) \
        and status != "DATA_GAP" and not mismatches
    return {
        "signal_id": rec.get("signal_id"), "event_id": rec.get("event_id"),
        "signal_ts": rec.get("signal_ts"), "raw_score": raw,
        "cap": rec.get("cap"), "effective_score": eff,
        "volume_ratio_exact": rec.get("volume_ratio"),  # unrounded
        "friction_r": rec.get("friction_r"), "regime": rec.get("regime"),
        "macro_state": rec.get("macro_state"),
        "config_version": rec.get("config_version"),
        "gate_results": dict(gates), "failed_gates": failed,
        "rejected": bool(failed), "fill_status": status,
        "horizons": horizons, "resolved": resolved,
        "gross": rec.get("gross"), "net_after_costs": net,
        "complete": complete, "mismatches": mismatches,
        "executed": False,  # counterfactual is never an executed fill
        "ledger": rec.get("ledger"),  # ledgers stay separate, never merged
    }


def reconcile(records, ledger=None):
    """Deterministic report; duplicate signal once, overlapping signals
    sharing an event_id count as one independent event; never mutates."""
    before = copy.deepcopy(ledger)
    seen, rows, events = set(), [], {}
    for rec in records or []:
        if float(rec.get("raw_score") or 0) < 80:
            continue  # lifecycle is for raw 80+ candidates only
        sid = rec.get("signal_id")
        if sid in seen:
            continue
        seen.add(sid)
        row = lifecycle_row(rec)
        rows.append(row)
        events.setdefault(row["event_id"] or sid, row)
    total = len(rows)
    complete = sum(1 for r in rows if r["complete"])
    completeness = (100.0 * complete / total) if total else 0.0
    unexplained = sum(len(r["mismatches"]) for r in rows)
    report = {
        "rows": rows, "total_candidates": total,
        "independent_events": len(events),
        "completeness_pct": completeness,
        "unexplained_mismatches": unexplained,
        "verdict": verdict(len(events), completeness),
        "accepted": completeness >= 95 and unexplained == 0,
        "ledger_mutated": ledger != before,
    }
    report["hash"] = hashlib.sha256(json.dumps(
        {k: v for k, v in report.items() if k != "hash"},
        sort_keys=True, default=str).encode()).hexdigest()
    return report
