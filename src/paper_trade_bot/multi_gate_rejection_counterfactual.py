"""Multi-gate rejection counterfactual v1 (ChatGPT 2026-12-28 07:00).

DIAGNOSTIC ONLY. Reads candidate records without mutating them, separates
SCOUT_VOLUME / FRICTION / MACRO rejections (overlap keeps all labels, one
independent event), never touches a ledger, entry gate, or win/loss count.
Missing data stays None, limit touch is not a fill, incomplete horizon
stays PENDING, no verified fill means no trade-level P&L.
QAIDA-TABDEELI: NONE.
"""
import copy
import math

HORIZONS = ("1H", "4H", "24H")
COHORTS = ("SCOUT_VOLUME_REJECTED", "FRICTION_REJECTED", "MACRO_REJECTED")
_REASON_TO_COHORT = {
    "scout_volume": COHORTS[0], "scout-volume": COHORTS[0],
    "volume": COHORTS[0], "friction": COHORTS[1],
    "macro": COHORTS[2], "macro_filter": COHORTS[2],
    "macro-filter": COHORTS[2],
}
_REQUIRED = ("signal_id", "event_id", "symbol", "direction",
             "signal_timestamp", "raw_score", "effective_score",
             "volume_ratio", "friction_r", "macro_status",
             "all_rejection_reasons", "regime", "gate_config_hash")


def cohort_labels(record):
    """All matching labels; [] below 80 / not rejected."""
    score = record.get("effective_score")
    if score is None:
        score = record.get("raw_score")
    if score is None or score < 80:
        return []
    reasons = list(record.get("all_rejection_reasons") or [])
    if record.get("primary_rejection_reason"):
        reasons.append(record["primary_rejection_reason"])
    labels = []
    for reason in reasons:
        cohort = _REASON_TO_COHORT.get(str(reason).lower())
        if cohort and cohort not in labels:
            labels.append(cohort)
    return labels


def _net_r(result):
    if result.get("status") != "RESOLVED":
        return None
    if result.get("fill_status") not in (None, "FILLED"):
        return None  # NO_FILL / UNVERIFIED / limit-touch: no P&L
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
                "avg_loss_r": None, "max_drawdown_r": None}
    wins = [r for r in net_rs if r > 0]
    losses = [r for r in net_rs if r < 0]
    peak = equity = max_dd = 0.0
    for r in net_rs:
        equity += r
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    return {"resolved": len(net_rs),
            "net_expectancy_r": sum(net_rs) / len(net_rs),
            "profit_factor": (sum(wins) / abs(sum(losses))
                              if losses else None),
            "avg_win_r": sum(wins) / len(wins) if wins else None,
            "avg_loss_r": sum(losses) / len(losses) if losses else None,
            "max_drawdown_r": max_dd}


def multi_gate_rejection_counterfactual_v1(records):
    """Summarise cohorts; input records are read-only (deep-copied)."""
    rows = copy.deepcopy(list(records))
    seen, unique, duplicates = set(), [], 0
    for rec in rows:
        key = rec.get("signal_id")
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
    cohorts, resolved_events = {}, set()
    for cohort in COHORTS:
        members = [r for r, labels in labelled if cohort in labels]
        member_events = {r["event_id"] for r in members
                         if r.get("event_id")}
        horizons = {}
        for horizon in HORIZONS:
            statuses, net_rs, fills, counted = {}, [], 0, set()
            for rec in members:
                result = (rec.get("horizon_results") or {}).get(horizon) or {}
                status = result.get("status") or "PENDING"
                statuses[status] = statuses.get(status, 0) + 1
                net, event = _net_r(result), rec.get("event_id")
                if net is not None and event and event not in counted:
                    counted.add(event)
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
    if n_resolved < 50 or completeness < 0.95 or clustering < 0.95:
        verdict = "INSUFFICIENT_DATA"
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


# --- v2 (ChatGPT 2026-12-31 23:00 PKT): reconciliation groups ---
_V2_REASONS = {"macro": "MACRO", "macro_filter": "MACRO",
               "scout_volume": "SCOUT_VOLUME", "scout-volume": "SCOUT_VOLUME",
               "volume": "SCOUT_VOLUME", "stop_cap": "STOP_CAP",
               "stop-cap": "STOP_CAP", "stopcap": "STOP_CAP"}
V2_GROUPS = ("MACRO_ONLY", "SCOUT_VOLUME", "STOP_CAP", "MULTIPLE_GATE_OVERLAP")


def _v2_labels(record):
    score = record.get("effective_score", record.get("raw_score"))
    if score is None or score < 80:
        return []
    reasons = list(record.get("all_rejection_reasons") or [])
    if record.get("primary_rejection_reason"):
        reasons.append(record["primary_rejection_reason"])
    labels = []
    for r in reasons:
        lab = _V2_REASONS.get(str(r).lower())
        if lab and lab not in labels:
            labels.append(lab)
    return labels


def multi_gate_rejection_counterfactual_reconciliation_v2(records):
    """Diagnostic only: HYPE macro-only, TAKE multiple-gate = one event.

    Groups keep every label; overlapping signals sharing event_id count
    once. NO_FILL / missing cost -> net R None (never zero). <30 resolved
    independent events per group, or completeness/clustering <95%, is
    INSUFFICIENT_DATA; 50/group is only an exploratory target.
    """
    rows = copy.deepcopy(list(records))
    seen, unique, duplicates = set(), [], 0
    for rec in rows:
        key = rec.get("signal_id")
        if key is not None and key in seen:
            duplicates += 1
            continue
        if key is not None:
            seen.add(key)
        unique.append(rec)
    labelled = [(r, _v2_labels(r)) for r in unique]
    labelled = [(r, l) for r, l in labelled if l]
    events = {r["event_id"] for r, _ in labelled if r.get("event_id")}
    uncertain = sum(1 for r, _ in labelled if not r.get("event_id"))
    total = len(labelled) * len(_REQUIRED)
    present = sum(1 for r, _ in labelled for k in _REQUIRED if r.get(k) is not None)
    completeness = present / total if total else 0.0
    clustering = (len(labelled) - uncertain) / len(labelled) if labelled else 0.0

    def group_of(labels):
        if len(labels) > 1:
            return "MULTIPLE_GATE_OVERLAP"
        return "MACRO_ONLY" if labels == ["MACRO"] else labels[0]

    groups = {}
    for group in V2_GROUPS:
        members = [(r, l) for r, l in labelled if group_of(l) == group]
        member_events = {r["event_id"] for r, _ in members if r.get("event_id")}
        horizons, resolved_events = {}, set()
        for horizon in HORIZONS:
            statuses, net_rs, counted, no_fill = {}, [], set(), 0
            for rec, _ in members:
                result = (rec.get("horizon_results") or {}).get(horizon) or {}
                status = result.get("status") or "PENDING"
                statuses[status] = statuses.get(status, 0) + 1
                if result.get("fill_status") == "NO_FILL":
                    no_fill += 1
                net, event = _net_r(result), rec.get("event_id")
                if net is not None and event and event not in counted:
                    counted.add(event); net_rs.append(net); resolved_events.add(event)
            horizons[horizon] = {"statuses": statuses, "no_fill": no_fill,
                                 **_stats(net_rs)}
        n = len(resolved_events)
        verdict = ("INSUFFICIENT_DATA" if n < 30 or completeness < 0.95
                   or clustering < 0.95 else
                   "EXPLORATORY" if n < 50 else "EXPLORATORY_TARGET_MET")
        groups[group] = {"candidates": len(members),
                         "independent_events": len(member_events),
                         "resolved_independent_events": n,
                         "labels_preserved": sorted({x for _, l in members for x in l}),
                         "horizons": horizons, "verdict": verdict}
    return {"observations": len(rows), "unique_candidates": len(unique),
            "duplicate_observations": duplicates,
            "labelled_candidates": len(labelled),
            "independent_events": len(events),
            "event_cluster_uncertain": uncertain,
            "data_completeness": completeness, "clustering_accuracy": clustering,
            "groups": groups, "diagnostic_only": True, "blocks_entry": False,
            "counts_in_win_loss": False, "qaida_tabdeeli": "NONE"}


# --- integrity v2 (ChatGPT 2027-01-01 01:07 PKT, chat (8)) ---
def multi_gate_counterfactual_integrity_reconciliation_v2(records,
                                                          open_positions=None):
    """Diagnostic only: GOLD(XAUT) raw 86.47/cap75 choppy+friction+macro
    is ONE counterfactual event, never a paper entry or win/loss.
    Per-gate PASS/FAIL and primary reason preserved; incomplete candle or
    pre-signal outcome candle -> INVALID with no P&L; NO_FILL/PENDING/
    DATA_GAP -> net R None; cost components that do not reconcile with a
    stated total are flagged, never double-counted; open positions (e.g.
    XRP short) stay out of closed stats. Completeness or clustering
    below 95% -> INSUFFICIENT_DATA. QAIDA-TABDEELI: NONE.
    """
    rows = copy.deepcopy(list(records))
    open_syms = {p.get("symbol") for p in (open_positions or []) if p}
    seen, unique, duplicates = set(), [], 0
    for rec in rows:
        key = rec.get("signal_id")
        if key is not None and key in seen:
            duplicates += 1
            continue
        if key is not None:
            seen.add(key)
        unique.append(rec)
    labelled = [r for r in unique
                if (r.get("raw_score") or 0) >= 80
                and (r.get("all_rejection_reasons")
                     or r.get("primary_rejection_reason"))]
    events = {r["event_id"] for r in labelled if r.get("event_id")}
    uncertain = sum(1 for r in labelled if not r.get("event_id"))
    total = len(labelled) * len(_REQUIRED)
    present = sum(1 for r in labelled for k in _REQUIRED
                  if r.get(k) is not None)
    completeness = present / total if total else 0.0
    clustering = (len(labelled) - uncertain) / len(labelled) \
        if labelled else 0.0
    horizons, resolved_events, flags = {}, set(), []
    for horizon in HORIZONS:
        statuses, net_rs, counted = {}, [], set()
        for rec in labelled:
            result = (rec.get("horizon_results") or {}).get(horizon) or {}
            status = result.get("status") or "PENDING"
            if result.get("candle_complete") is False:
                status = "INVALID"
            start, signal_ts = result.get("outcome_start"), \
                rec.get("signal_timestamp")
            if start and signal_ts and str(start) < str(signal_ts):
                status = "INVALID"  # pre-signal candle: lookahead, no credit
            statuses[status] = statuses.get(status, 0) + 1
            if status != "RESOLVED":
                continue
            comps = result.get("cost_components")
            if comps is not None and result.get("cost_r") is not None \
                    and abs(sum(comps.values()) - result["cost_r"]) > 1e-9:
                flags.append({"signal_id": rec.get("signal_id"),
                              "horizon": horizon,
                              "flag": "COST_RECONCILIATION_MISMATCH"})
                continue  # never guess / double-count costs
            net, event = _net_r(result), rec.get("event_id")
            if net is not None and event and event not in counted:
                counted.add(event); net_rs.append(net)
                resolved_events.add(event)
        horizons[horizon] = {"statuses": statuses, **_stats(net_rs)}
    verdict = "INSUFFICIENT_DATA" if completeness < 0.95 \
        or clustering < 0.95 or len(resolved_events) < 30 \
        else "EXPLORATORY"
    return {"observations": len(rows), "unique_candidates": len(unique),
            "duplicate_observations": duplicates,
            "labelled_candidates": len(labelled),
            "independent_events": len(events),
            "event_cluster_uncertain": uncertain,
            "resolved_independent_events": len(resolved_events),
            "data_completeness": completeness,
            "clustering_accuracy": clustering,
            "gate_results": {r.get("signal_id"): r.get("gate_results")
                             for r in labelled},
            "primary_rejection_reasons": {
                r.get("signal_id"): r.get("primary_rejection_reason")
                for r in labelled},
            "horizons": horizons, "integrity_flags": flags,
            "open_positions_excluded_from_closed_stats": sorted(
                s for s in open_syms if s),
            "verdict": verdict, "diagnostic_only": True,
            "blocks_entry": False, "counts_in_win_loss": False,
            "qaida_tabdeeli": "NONE"}
