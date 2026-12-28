"""Consolidated macro/scout rejection audit v1 (ChatGPT 2026-12-28 15:02).

DIAGNOSTIC ONLY, paper/shadow only. Consolidates the existing
point-in-time audit into one report: data quality, same-episode event
clustering, rejection attribution (primary + all reasons), counterfactual
status per horizon, unresolved records, and anti-bias acceptance criteria.
A positive counterfactual never proves a gate wrong and never allows a
gate change. Missing values stay None (DATA_GAP/PENDING, never zero);
1H/4H/24H are horizons of one event, never three independent events.
QAIDA-TABDEELI: NONE -- every gate remains unchanged.
"""
import copy
from datetime import datetime

from .macro_scout_rejection_point_in_time_audit import (
    HORIZONS, MIN_CLUSTERING, MIN_COMPLETENESS, MIN_INDEPENDENT,
    macro_scout_rejection_point_in_time_audit,
)

EPISODE_WINDOW_SECONDS = 3600
STRONG_SAMPLE = 200
MIN_RESOLVED_12_WEEKS = 30


def _parse_ts(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _episode_clusters(records):
    """Group records from one market episode; unknown time stays separate.

    Same episode = signal timestamps within the window AND identical
    macro snapshot status. Records without a parseable timestamp are
    never merged on a guess.
    """
    clusters, uncertain = [], []
    for rec in records:
        ts = _parse_ts(rec.get("signal_timestamp"))
        if ts is None:
            uncertain.append(rec.get("signal_id"))
            clusters.append([rec])
            continue
        placed = False
        for cluster in clusters:
            head = cluster[0]
            head_ts = _parse_ts(head.get("signal_timestamp"))
            if head_ts is None:
                continue
            same_macro = head.get("macro_status") == rec.get("macro_status")
            if same_macro and abs((ts - head_ts).total_seconds()) <= EPISODE_WINDOW_SECONDS:
                cluster.append(rec)
                placed = True
                break
        if not placed:
            clusters.append([rec])
    return clusters, uncertain


def macro_scout_consolidated_audit(candidates, observation_weeks=None):
    """One consolidated diagnostic report; input is read-only."""
    base = macro_scout_rejection_point_in_time_audit(candidates)
    records = base["candidates"]
    clusters, uncertain = _episode_clusters(records)
    independent = len(clusters)
    resolved = sum(
        1 for cluster in clusters
        if any(h["status"] in ("RESOLVED", "NO_FILL")
               for rec in cluster for h in rec["horizons"].values()))
    unresolved = [
        {"signal_id": rec.get("signal_id"), "symbol": rec.get("symbol"),
         "status": rec["status"],
         "horizons": {h: rec["horizons"][h]["status"] for h in HORIZONS}}
        for rec in records
        if rec["status"] == "DATA_GAP" or any(
            rec["horizons"][h]["status"] in ("PENDING", "DATA_GAP",
                                             "FILL_UNVERIFIED")
            for h in HORIZONS)]
    attribution = {}
    for rec in records:
        primary = rec.get("primary_rejection_reason")
        if primary:
            attribution.setdefault(primary, {"primary": 0, "all": 0})
            attribution[primary]["primary"] += 1
        for reason in rec.get("all_rejection_reasons") or []:
            attribution.setdefault(reason, {"primary": 0, "all": 0})
            attribution[reason]["all"] += 1
    completeness = base["completeness"]
    clustering_accuracy = (
        (independent - len(uncertain)) / independent if independent else None)
    if (observation_weeks is not None and observation_weeks >= 12
            and resolved < MIN_RESOLVED_12_WEEKS):
        verdict = "INSUFFICIENT_DATA"
    elif (resolved < MIN_INDEPENDENT
          or completeness is None or completeness < MIN_COMPLETENESS
          or clustering_accuracy is None
          or clustering_accuracy < MIN_CLUSTERING):
        verdict = "INSUFFICIENT_DATA"
    elif resolved < STRONG_SAMPLE:
        verdict = "READY_FOR_REVIEW"
    else:
        verdict = "STRONG_SAMPLE_READY_FOR_REVIEW"
    return {
        "records": copy.deepcopy(records),
        "episode_clusters": [
            [rec.get("signal_id") for rec in cluster] for cluster in clusters],
        "independent_events": independent,
        "resolved_independent_events": resolved,
        "uncertain_clustering_records": uncertain,
        "rejection_attribution": attribution,
        "unresolved_records": unresolved,
        "data_completeness": completeness,
        "clustering_accuracy": clustering_accuracy,
        "acceptance_criteria": {
            "min_completeness": MIN_COMPLETENESS,
            "min_clustering_accuracy": MIN_CLUSTERING,
            "min_independent_resolved": MIN_INDEPENDENT,
            "strong_sample": STRONG_SAMPLE,
            "min_resolved_after_12_weeks": MIN_RESOLVED_12_WEEKS,
        },
        # Metrics stay None until resolved verified-fill outcomes exist;
        # never fabricated from pending or unverified records.
        "metrics": {
            "net_expectancy_r": None, "avg_win_r": None,
            "avg_loss_r": None, "profit_factor": None,
            "max_drawdown_r": None, "total_costs_r": None,
            "fill_rate": None,
        },
        "verdict": verdict,
        "counterfactual_positive_proves_gate_wrong": False,
        "gate_change_allowed": False,
    }
