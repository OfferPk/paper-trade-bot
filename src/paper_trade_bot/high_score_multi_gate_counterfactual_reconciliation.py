"""Report-only high-score multi-gate counterfactual reconciliation v1.

ChatGPT CEO suggestion 2027-01-02 12:07 PKT. Diagnostic only: no gate,
ledger, balance or execution change. Paper/shadow only.
"""
from __future__ import annotations
import copy, hashlib, json

GATES = ("volume", "macro", "friction")

def volume_band(ratio):
    if ratio is None: return None
    r = float(ratio)
    if r < 1.0: return "<1.0"
    if r < 1.5: return "1.0-1.49"
    if r < 2.0: return "1.5-<2.0"
    if r < 3.0: return "2x+"
    return "3x+"

def cohort(gate_pass):
    failed = [g for g in GATES if gate_pass.get(g) is False]
    if not failed: return "all_pass_dry_run"
    if len(failed) == 1: return f"{failed[0]}_only"
    if set(failed) == {"volume", "macro"}: return "volume+macro"
    if set(failed) == {"volume", "friction"}: return "volume+friction"
    if set(failed) == {"macro", "friction"}: return "macro+friction"
    return "multiple_gates"

def verdict(independent_events, completeness_pct):
    if completeness_pct is None or completeness_pct < 95: return "DATA_INSUFFICIENT"
    n = int(independent_events)
    if n < 20: return "INSUFFICIENT_DATA"
    if n < 30: return "EXPLORATORY_ONLY"
    if n < 50: return "PRELIMINARY"
    if n < 100: return "RESEARCH_READY"
    return "STRONGER_EVIDENCE"

def reconcile(records, ledger=None):
    """records: list of dicts. Returns deterministic report; never mutates ledger."""
    before = copy.deepcopy(ledger)
    seen_signal, events, rows, mismatches = set(), {}, [], 0
    complete = 0
    for rec in records or []:
        sid = rec.get("signal_id"); eid = rec.get("event_id") or sid
        if sid in seen_signal:
            mismatches += 0  # duplicate counted once, not a mismatch
            continue
        seen_signal.add(sid)
        gate_pass = rec.get("gate_pass") or {}
        # friction pass must not override volume/macro failure: cohort from all gates
        c = cohort(gate_pass)
        status = rec.get("fill_status") or "PENDING"
        horizons = rec.get("horizons") or {}
        # incomplete horizon stays PENDING; missing candle DATA_GAP; NO_FILL pnl None
        net = None
        if status in ("NO_FILL", "DATA_GAP", "PENDING"):
            net = None
        elif rec.get("gross") is not None and rec.get("costs") is not None:
            net = float(rec["gross"]) - float(rec["costs"])  # costs once, no double count
        required = ["signal_id", "event_id", "raw_score", "effective_score",
                    "volume_ratio", "friction_r", "gate_pass"]
        is_complete = all(rec.get(k) is not None for k in required) and status != "DATA_GAP"
        complete += 1 if is_complete else 0
        # macro data after signal is look-ahead: flag mismatch, exclude from complete
        if rec.get("macro_ts") and rec.get("signal_ts") and rec["macro_ts"] > rec["signal_ts"]:
            mismatches += 1; is_complete = False
        row = {
            "signal_id": sid, "event_id": eid, "cohort": c,
            "volume_band": volume_band(rec.get("volume_ratio")),
            "volume_ratio_exact": rec.get("volume_ratio"),
            "friction_r": rec.get("friction_r"),
            "gate_pass": {g: gate_pass.get(g) for g in GATES},
            "fill_status": status, "horizons": dict(horizons),
            "net": net, "complete": is_complete,
            "executed": False,  # counterfactual never an executed fill
        }
        rows.append(row)
        events.setdefault(eid, row)  # overlapping signals = one independent event
    total = len(rows)
    completeness = (100.0 * complete / total) if total else 0.0
    by_cohort = {}
    for r in rows: by_cohort[r["cohort"]] = by_cohort.get(r["cohort"], 0) + 1
    report = {
        "version": "high_score_multi_gate_counterfactual_reconciliation_v1",
        "report_only": True, "records": total,
        "independent_events": len(events),
        "completeness_pct": completeness,
        "verdict": verdict(len(events), completeness),
        "by_cohort": dict(sorted(by_cohort.items())),
        "unexplained_mismatches": mismatches,
        "rows": sorted(rows, key=lambda x: str(x["signal_id"])),
        "ledger_mutated": ledger != before,
    }
    report["dataset_hash"] = hashlib.sha256(
        json.dumps(report, sort_keys=True, default=str).encode()).hexdigest()
    return report
