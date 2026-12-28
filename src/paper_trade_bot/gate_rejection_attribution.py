"""Gate rejection attribution v1 (paper/shadow only, no execution).

ChatGPT suggestion 2026-12-28 01:02 PKT: attribute why 80+ signals are
rejected (volume>=3 cohort block 18/20, dream friction 11/17 overlap,
SOL 96.25 friction 0.289R, LINK 93.85 friction 0.273R) with primary and
all rejection reasons, independent-event clustering, cross-exchange
confirmation fields and 1H/4H/24H counterfactual status. Builds on
gate_interaction_attribution records instead of duplicating them.
Missing data stays None (never zero), incomplete horizons stay PENDING,
limit touch is never a fill, rejected signals are never trades.
No rule change: QAIDA-TABDEELI NONE (80+, friction 0.20R, scout-volume
2x, choppy no-trade, volume>=3, cross-exchange 0.5%, checklist intact).
"""
from collections import Counter

from .gate_interaction_attribution import gate_interaction_attribution

AUDIT_VERSION = "gate-rejection-attribution-v1"
VOLUME_REASONS = ("volume_ge_3", "volume", "scout_volume")
FRICTION_BUCKETS = ("<=0.20", "0.20-0.25", "0.25-0.30", ">0.30", "missing")
EXTRA_REQUIRED = ("cross_exchange_difference_pct", "confirmation_status")


def _friction_bucket(value):
    if value is None:
        return "missing"
    if value <= 0.20:
        return "<=0.20"
    if value <= 0.25:
        return "0.20-0.25"
    if value <= 0.30:
        return "0.25-0.30"
    return ">0.30"


def _enrich(record, signal):
    rec = dict(record)
    cost = rec.get("cost_reconciliation") or {}
    rec.update({
        "volume_ratio": signal.get("volume_ratio",
                                   signal.get("scout_volume_ratio")),
        "shadow_cap_reason": signal.get("shadow_cap_reason"),
        "cross_exchange_difference_pct":
            signal.get("cross_exchange_difference_pct"),
        "confirmation_status": signal.get("confirmation_status"),
        "counterfactual_1h": rec["horizons"]["1h"],
        "counterfactual_4h": rec["horizons"]["4h"],
        "counterfactual_24h": rec["horizons"]["24h"],
        "hypothetical_fill_status": signal.get("hypothetical_fill_status"),
        "gross_r": cost.get("gross_r"),
        "total_cost_r": cost.get("total_cost_r"),
        "net_r": cost.get("net_r"),
        "resolver_status": signal.get("resolver_status", "PENDING"),
        "data_gap_reason": signal.get("data_gap_reason"),
        "missing_data_treated_as_zero": False,
        "rejected_is_trade": False,
        "audit_version": AUDIT_VERSION,
    })
    return rec


def gate_rejection_attribution(signals):
    signals = list(signals)
    by_id = {}
    for sig in signals:
        sid = sig.get("signal_id")
        if sid is not None and sid not in by_id:
            by_id[sid] = sig
    base = gate_interaction_attribution(signals)
    records = [_enrich(r, by_id.get(r["signal_id"], {}))
               for r in base["records"]]
    rejected = [r for r in records if not r["dry_run_pass"]]
    primary_counts = Counter(r["primary_rejection_reason"]
                             for r in rejected)
    all_reason_counts = Counter(g for r in rejected
                                for g in r["all_rejection_reasons"])
    reason_events = {
        g: len({r["event_id"] for r in rejected
                if g in r["all_rejection_reasons"]})
        for g in all_reason_counts}
    volume_blocked = [r for r in rejected if any(
        g in VOLUME_REASONS for g in r["all_rejection_reasons"])]
    friction_distribution = Counter(
        _friction_bucket(r["friction_r"]) for r in rejected)
    present = sum(1 for r in records for f in EXTRA_REQUIRED
                  if r.get(f) is not None)
    extra_completeness = (round(100.0 * present
                                / (len(records) * len(EXTRA_REQUIRED)), 2)
                          if records else 0.0)
    completeness = min(base["completeness_pct"], extra_completeness) \
        if records else 0.0
    resolved = base["resolved_independent_event_count"]
    if completeness < 95.0 or resolved < 30:
        verdict = "INSUFFICIENT_DATA"
    elif resolved < 50:
        verdict = "COLLECTING"
    elif resolved < 100:
        verdict = "INITIAL_COMPARISON_ONLY"
    else:
        verdict = "STRONGER_VALIDATION_ONLY"
    return {
        "records": records,
        "record_count": len(records),
        "rejected_count": len(rejected),
        "primary_reason_counts": dict(primary_counts),
        "all_reason_counts": dict(all_reason_counts),
        "all_reason_independent_event_counts": reason_events,
        "overlap_counts_summed_into_total": False,
        "volume_blocked_count": len(volume_blocked),
        "volume_blocked_independent_event_count":
            len({r["event_id"] for r in volume_blocked}),
        "friction_distribution": {b: friction_distribution.get(b, 0)
                                  for b in FRICTION_BUCKETS},
        "independent_event_count": base["independent_event_count"],
        "resolved_independent_event_count": resolved,
        "completeness_pct": completeness,
        "verdict": verdict,
        "execution_performed": False,
        "ledger_touched": False,
        "rule_changed": False,
        "audit_version": AUDIT_VERSION,
    }
