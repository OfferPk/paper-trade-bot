"""Final validation/reconciliation of macro_scout_consolidated_audit.

DIAGNOSTIC ONLY, paper/shadow only (ChatGPT 2026-12-28 17:01).
Validates the existing consolidated audit instead of a new diagnostic:
deterministic rerun, attribution reconciliation, horizon status counts,
unresolved reconciliation, hypothetical-vs-ledger separation, and
completeness/clustering reporting. QAIDA-TABDEELI: NONE.
"""
import copy

from .macro_scout_consolidated_audit import macro_scout_consolidated_audit
from .macro_scout_rejection_point_in_time_audit import HORIZONS

STATUSES = ("PENDING", "DATA_GAP", "NO_FILL", "RESOLVED",
            "FILL_UNVERIFIED")


def macro_scout_consolidated_validation(candidates, observation_weeks=None):
    """One validation report; input is read-only, ledger untouched."""
    snapshot = copy.deepcopy(candidates)
    first = macro_scout_consolidated_audit(candidates, observation_weeks)
    second = macro_scout_consolidated_audit(candidates, observation_weeks)
    records = first["records"]
    status_counts = {h: {s: 0 for s in STATUSES} for h in HORIZONS}
    for rec in records:
        for h in HORIZONS:
            status = rec["horizons"][h]["status"]
            if status in status_counts[h]:
                status_counts[h][status] += 1
    primary_total = sum(v["primary"] for v in
                        first["rejection_attribution"].values())
    with_primary = sum(1 for r in records
                       if r.get("primary_rejection_reason"))
    clustered = [sid for cluster in first["episode_clusters"]
                 for sid in cluster]
    checks = {
        "deterministic_rerun": first == second,
        "input_not_mutated": candidates == snapshot,
        "attribution_primary_reconciles": primary_total == with_primary,
        "every_record_clustered_once": (
            sorted(map(str, clustered))
            == sorted(str(r.get("signal_id")) for r in records)),
        "horizon_statuses_reconcile": all(
            sum(status_counts[h].values()) == len(records)
            for h in HORIZONS),
        "unresolved_reconciles": all(
            u["signal_id"] in clustered
            for u in first["unresolved_records"]),
        # Hypothetical fills/costs never enter the paper ledger:
        # metrics stay None and no gate change is ever allowed here.
        "ledger_separation": (
            all(v is None for v in first["metrics"].values())
            and first["gate_change_allowed"] is False
            and first["counterfactual_positive_proves_gate_wrong"] is False),
        "completeness_reported": "data_completeness" in first,
        "clustering_accuracy_reported": "clustering_accuracy" in first,
    }
    return {
        "checks": checks,
        "all_checks_pass": all(checks.values()),
        "records": len(records),
        "independent_events": first["independent_events"],
        "resolved_independent_events":
            first["resolved_independent_events"],
        "unresolved_records": first["unresolved_records"],
        "horizon_status_counts": status_counts,
        "rejection_attribution": first["rejection_attribution"],
        "data_completeness": first["data_completeness"],
        "clustering_accuracy": first["clustering_accuracy"],
        "verdict": first["verdict"],
        "gate_change_allowed": False,
        "merged_or_production_ready": False,
    }
