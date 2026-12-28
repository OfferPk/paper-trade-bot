"""Candidate-event counterfactual ledger v1 (ChatGPT 2026-12-28 03:01).

Diagnostic only: preserves the original gate decision for dry-run-pass
and rejected candidates, resolves hypothetical horizons objectively,
and never touches any ledger, entry gate, or win/loss count. Missing
fields stay None (DATA_GAP), never zero. A limit price touched inside
a candle is not proof of fill. QAIDA-TABDEELI: NONE.
"""
import copy
import hashlib
import json

HORIZONS = ("1H", "4H", "24H")
FIELDS = ("candidate_id", "signal_id", "event_id", "experiment_id",
          "symbol", "direction", "signal_timestamp", "raw_score",
          "effective_score", "gate_config_hash", "gate_result",
          "primary_rejection_reason", "all_rejection_reasons",
          "volume_ratio", "friction_r", "funding_rate",
          "cross_exchange_status", "source_data_timestamp",
          "candle_close_timestamp", "resolver_version")


def _hash(record):
    body = {k: record.get(k) for k in FIELDS}
    return hashlib.sha256(json.dumps(
        body, sort_keys=True, default=str).encode()).hexdigest()


def candidate_record(candidate):
    """Immutable original-decision record; missing fields stay None."""
    rec = {k: copy.deepcopy(candidate.get(k)) for k in FIELDS}
    if rec["all_rejection_reasons"] is None:
        rec["all_rejection_reasons"] = (
            [rec["primary_rejection_reason"]]
            if rec["primary_rejection_reason"] else [])
    rec["counterfactual_status"] = {h: "PENDING" for h in HORIZONS}
    rec["record_hash"] = _hash(rec)
    rec["diagnostic_only"] = True
    rec["counts_as_entry"] = False
    rec["counts_in_win_loss"] = False
    return rec


def resolve_horizon(record, horizon, *, horizon_complete=True,
                    fetch_failed=False, data_missing=False,
                    invalid=False, fill_evidence=None,
                    gross_r=None, cost_r=None):
    """Return a NEW record with one horizon resolved; original intact.

    Limit-touch alone (fill_evidence='limit_touch_only' or missing)
    is FILL_UNVERIFIED/NO_FILL: no MFE/MAE/net R is assigned.
    Resolver is idempotent: re-resolving a RESOLVED horizon with the
    same inputs returns an equal record.
    """
    out = copy.deepcopy(record)
    res = out.setdefault("horizon_results", {})
    if horizon in res and res[horizon].get("status") == "RESOLVED":
        return out
    if invalid:
        status = "INVALID"
    elif fetch_failed:
        status = "RETRY_PENDING"
    elif data_missing:
        status = "DATA_GAP"
    elif not horizon_complete:
        status = "PENDING"
    elif fill_evidence != "verified":
        status = "NO_FILL"
    else:
        status = "RESOLVED"
    entry = {"status": status,
             "fill_status": ("FILLED" if status == "RESOLVED"
                             else "FILL_UNVERIFIED"
                             if status == "NO_FILL" else None),
             "gross_r": gross_r if status == "RESOLVED" else None,
             "cost_r": cost_r if status == "RESOLVED" else None,
             "net_r": (gross_r - cost_r
                       if status == "RESOLVED"
                       and gross_r is not None and cost_r is not None
                       else None)}
    res[horizon] = entry
    out["counterfactual_status"][horizon] = status
    return out


def candidate_event_counterfactual_ledger(candidates):
    """Summarise candidate records without double-counting events.

    Duplicate candidate_id/signal_id observations are kept in the
    input count but counted once. Same event_id = one independent
    sample; missing/uncertain clustering is never forced independent.
    Horizons are reported separately, never as independent events.
    """
    records = [candidate_record(c) if "record_hash" not in c else c
               for c in candidates]
    seen, unique, duplicates = set(), [], 0
    for rec in records:
        key = rec.get("candidate_id") or rec.get("signal_id")
        if key is not None and key in seen:
            duplicates += 1
            continue
        if key is not None:
            seen.add(key)
        unique.append(rec)
    events = {r["event_id"] for r in unique if r.get("event_id")}
    uncertain = sum(1 for r in unique if not r.get("event_id")
                    or r.get("event_cluster_uncertain"))
    by_result = {}
    for rec in unique:
        by_result[rec.get("gate_result")] = (
            by_result.get(rec.get("gate_result"), 0) + 1)
    horizon_status = {h: {} for h in HORIZONS}
    resolved_events = set()
    for rec in unique:
        for h in HORIZONS:
            st = (rec.get("counterfactual_status") or {}).get(h, "PENDING")
            horizon_status[h][st] = horizon_status[h].get(st, 0) + 1
            if st == "RESOLVED" and rec.get("event_id"):
                resolved_events.add(rec["event_id"])
    total_fields = len(unique) * len(FIELDS)
    present = sum(1 for r in unique for k in FIELDS
                  if r.get(k) is not None)
    completeness = present / total_fields if total_fields else 0.0
    n_resolved = len(resolved_events)
    if n_resolved < 30 or completeness < 0.95 or uncertain:
        verdict = "INSUFFICIENT_DATA"
    elif n_resolved < 50:
        verdict = "EARLY_SIGNAL_ONLY"
    elif n_resolved < 100:
        verdict = "INITIAL_COMPARISON"
    else:
        verdict = "STRONGER_VALIDATION"
    return {"observations": len(records), "unique_candidates": len(unique),
            "duplicate_observations": duplicates,
            "independent_events": len(events),
            "event_cluster_uncertain": uncertain,
            "resolved_independent_events": n_resolved,
            "by_gate_result": by_result,
            "horizon_status": horizon_status,
            "data_completeness": completeness,
            "verdict": verdict,
            "blocks_entry": False, "diagnostic_only": True}
