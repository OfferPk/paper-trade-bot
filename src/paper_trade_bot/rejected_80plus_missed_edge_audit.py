"""Rejected 80+ missed-edge audit v1 (ChatGPT 2026-12-28 05:02).

DIAGNOSTIC ONLY. Reads candidate-event counterfactual records without
mutating them, separates scout-volume and friction rejections (overlap
keeps both labels, one independent event), and never touches a ledger,
entry gate, or win/loss count. Missing data stays None, a limit-price
touch is not a fill, incomplete horizons stay PENDING.
QAIDA-TABDEELI: NONE.
"""
import copy
import math

HORIZONS = ("1H", "4H", "24H")
COHORTS = ("SCOUT_VOLUME_REJECTED_80_PLUS", "FRICTION_REJECTED_80_PLUS")
_REASON_TO_COHORT = {
    "scout_volume": COHORTS[0], "scout-volume": COHORTS[0],
    "volume": COHORTS[0], "friction": COHORTS[1],
}
_REQUIRED = ("candidate_id", "signal_id", "event_id", "symbol",
             "direction", "signal_timestamp", "raw_score",
             "effective_score", "volume_ratio", "friction_r",
             "all_rejection_reasons", "regime", "gate_config_hash")


def cohort_labels(record):
    """Both labels when both gates rejected; [] below 80 / not rejected."""
    score = record.get("effective_score")
    if score is None:
        score = record.get("raw_score")
    if score is None or score < 80:
        return []
    reasons = record.get("all_rejection_reasons") or []
    if record.get("primary_rejection_reason"):
        reasons = list(reasons) + [record["primary_rejection_reason"]]
    labels = []
    for reason in reasons:
        cohort = _REASON_TO_COHORT.get(str(reason).lower())
        if cohort and cohort not in labels:
            labels.append(cohort)
    return labels


def _horizon_result(record, horizon):
    results = record.get("horizon_results") or {}
    return results.get(horizon) or {}


def _net_r(result):
    if result.get("status") != "RESOLVED":
        return None
    if result.get("fill_status") not in (None, "FILLED"):
        return None
    if result.get("net_r") is not None:
        return result["net_r"]
    gross, cost = result.get("gross_r"), result.get("cost_r")
    if gross is None or cost is None:
        return None  # missing cost is DATA_GAP, never zero
    return gross - cost


def _stats(net_rs):
    if not net_rs:
        return {"resolved": 0, "net_expectancy_r": None,
                "profit_factor": None, "avg_win_r": None,
                "avg_loss_r": None, "max_drawdown_r": None,
                "expectancy_ci95_r": None}
    wins = [r for r in net_rs if r > 0]
    losses = [r for r in net_rs if r < 0]
    mean = sum(net_rs) / len(net_rs)
    peak = equity = max_dd = 0.0
    for r in net_rs:
        equity += r
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    ci = None
    if len(net_rs) > 1:
        var = sum((r - mean) ** 2 for r in net_rs) / (len(net_rs) - 1)
        half = 1.96 * math.sqrt(var / len(net_rs))
        ci = [mean - half, mean + half]
    return {"resolved": len(net_rs), "net_expectancy_r": mean,
            "profit_factor": (sum(wins) / abs(sum(losses))
                              if losses else None),
            "avg_win_r": sum(wins) / len(wins) if wins else None,
            "avg_loss_r": sum(losses) / len(losses) if losses else None,
            "max_drawdown_r": max_dd, "expectancy_ci95_r": ci}


def rejected_80plus_missed_edge_audit(records):
    """Summarise cohorts; input records are read-only (deep-copied)."""
    rows = copy.deepcopy(list(records))
    seen, unique, duplicates = set(), [], 0
    for rec in rows:
        key = rec.get("candidate_id") or rec.get("signal_id")
        if key is not None and key in seen:
            duplicates += 1
            continue
        if key is not None:
            seen.add(key)
        unique.append(rec)
    labelled = [(r, cohort_labels(r)) for r in unique]
    labelled = [(r, labels) for r, labels in labelled if labels]
    events = {r["event_id"] for r, _ in labelled if r.get("event_id")}
    uncertain = sum(1 for r, _ in labelled if not r.get("event_id"))
    total_fields = len(labelled) * len(_REQUIRED)
    present = sum(1 for r, _ in labelled for k in _REQUIRED
                  if r.get(k) is not None)
    completeness = present / total_fields if total_fields else 0.0
    clustering = (len(labelled) - uncertain) / len(labelled) \
        if labelled else 0.0
    cohorts = {}
    resolved_events = set()
    for cohort in COHORTS:
        members = [r for r, labels in labelled if cohort in labels]
        member_events = {r["event_id"] for r in members
                         if r.get("event_id")}
        horizons = {}
        for horizon in HORIZONS:
            statuses, net_rs, fills = {}, [], 0
            counted_events = set()
            for rec in members:
                result = _horizon_result(rec, horizon)
                status = result.get("status") or (
                    (rec.get("counterfactual_status") or {})
                    .get(horizon, "PENDING"))
                statuses[status] = statuses.get(status, 0) + 1
                net = _net_r(result)
                event = rec.get("event_id")
                if net is not None and event \
                        and event not in counted_events:
                    counted_events.add(event)
                    net_rs.append(net)
                    fills += 1
                    resolved_events.add(event)
            horizons[horizon] = {
                "statuses": statuses,
                "fill_ratio": (fills / len(member_events)
                               if member_events else None),
                **_stats(net_rs)}
        cohorts[cohort] = {"candidates": len(members),
                           "independent_events": len(member_events),
                           "horizons": horizons}
    n_resolved = len(resolved_events)
    if n_resolved < 30 or completeness < 0.95 or clustering < 0.95:
        verdict = "INSUFFICIENT_DATA"
    elif n_resolved < 50:
        verdict = "EARLY_SIGNAL_ONLY"
    elif n_resolved < 100:
        verdict = "INITIAL_COMPARISON"
    else:
        verdict = "STRONGER_VALIDATION"
    return {"observations": len(rows), "unique_candidates": len(unique),
            "duplicate_observations": duplicates,
            "labelled_candidates": len(labelled),
            "independent_events": len(events),
            "event_cluster_uncertain": uncertain,
            "resolved_independent_events": n_resolved,
            "data_completeness": completeness,
            "clustering_accuracy": clustering,
            "cohorts": cohorts, "verdict": verdict,
            "diagnostic_only": True, "blocks_entry": False,
            "counts_in_win_loss": False}
