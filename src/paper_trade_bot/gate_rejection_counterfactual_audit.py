"""Gate-rejection counterfactual audit (paper/shadow only, no execution).

ChatGPT suggestion 2026-12-27 10:56 PKT: measure what the existing gates
stopped, without relaxing any gate. One record per 80+ raw/effective
signal with gate-by-gate attribution (a signal may fail several gates but
counts as one independent event), friction cost reconciliation with
missing components kept as None (never zero, no double counting),
scout-volume cohorts, counterfactual resolver integrity, and an
open-shadow-position integrity check that never creates/modifies a
position. Counterfactual data is isolated from every actual ledger.
No gate/rule changes; a future gate change needs 100+ independent
resolved events per cohort, >=95% completeness/clustering, out-of-sample
validation and Chief approval.
"""
import copy
from collections import Counter
from datetime import datetime, timedelta, timezone

COST_FIELDS = ("spread_r", "slippage_r", "entry_fee_r", "exit_fee_r",
               "other_cost_r")
FRICTION_COHORTS = ("<=0.20R", "0.20-0.22R", ">0.22-0.25R",
                    ">0.25-0.30R", ">0.30R", "DATA_GAP")
SCOUT_COHORTS = ("<0.5x", "0.5-0.99x", "1.0-1.49x", "1.5-<2.0x",
                 "2x+ control", "DATA_GAP")
RESOLVER_STATUSES = ("PENDING", "RETRY_PENDING", "RESOLVED", "NO_FILL",
                     "DATA_GAP", "INVALID")
MIN_INDEPENDENT_RESOLVED = 100
MIN_COMPLETENESS_PCT = 95.0
AUDIT_VERSION = "gate-rejection-counterfactual-audit-v1"


def _parse_ts(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _friction_cohort(total):
    if total is None:
        return "DATA_GAP"
    if total <= 0.20:
        return "<=0.20R"
    if total <= 0.22:
        return "0.20-0.22R"
    if total <= 0.25:
        return ">0.22-0.25R"
    if total <= 0.30:
        return ">0.25-0.30R"
    return ">0.30R"


def _scout_cohort(ratio):
    if ratio is None:
        return "DATA_GAP"
    if ratio < 0.5:
        return "<0.5x"
    if ratio < 1.0:
        return "0.5-0.99x"
    if ratio < 1.5:
        return "1.0-1.49x"
    if ratio < 2.0:
        return "1.5-<2.0x"
    return "2x+ control"


def gate_rejection_record(signal):
    """Immutable diagnostic record for one 80+ raw/effective signal."""
    s = copy.deepcopy(signal)
    costs = {f: s.get(f) for f in COST_FIELDS}
    # Missing component -> total None, never zero-imputed. A supplied
    # total that disagrees with the component sum is flagged, and the
    # component sum wins so nothing is double-counted.
    if any(v is None for v in costs.values()):
        total = None
        reconciliation = "DATA_GAP"
    else:
        total = round(sum(costs.values()), 10)
        supplied = s.get("total_friction_r", s.get("friction_r"))
        reconciliation = ("OK" if supplied is None
                          or abs(supplied - total) < 1e-9
                          else "MISMATCH_COMPONENT_SUM_USED")
    reasons = list(s.get("all_rejection_reasons")
                   or s.get("failed_gates") or [])
    passed = s.get("gate_result") == "PASSED" or not reasons
    raw = s.get("raw_score", s.get("score"))
    effective = s.get("effective_score", raw)
    return {
        "signal_id": s.get("signal_id"),
        "event_id": s.get("event_id"),
        "symbol": s.get("symbol"),
        "direction": s.get("direction", "long"),
        "timestamp": s.get("timestamp", s.get("signal_ts")),
        "score": s.get("score", raw),
        "raw_score": raw,
        "effective_score": effective,
        "shadow_cap_applied": bool(
            s.get("shadow_cap_applied")
            or (raw is not None and effective is not None
                and effective < raw)),
        "regime": s.get("regime"),
        "gate_config_hash": s.get("gate_config_hash"),
        "gate_result": "PASSED" if passed else "REJECTED",
        "execution": "NONE_DRY_RUN" if passed else "NONE",
        "primary_rejection_reason": (
            None if passed else s.get("primary_rejection_reason")
            or (reasons[0] if reasons else None)),
        "all_rejection_reasons": [] if passed else reasons,
        "friction_r": s.get("friction_r"),
        "cost_components_r": costs,
        "total_friction_r": total,
        "cost_reconciliation": reconciliation,
        "cost_source_ts": s.get("cost_source_ts"),
        "cost_model_version": s.get("cost_model_version"),
        "scout_volume_ratio": s.get("scout_volume_ratio",
                                    s.get("volume_ratio")),
        "volume_source_ts": s.get("volume_source_ts"),
        "volume_lookback": s.get("volume_lookback"),
        "volume_baseline": s.get("volume_baseline"),
        "counterfactual_status": s.get("counterfactual_status", "PENDING"),
        "horizons": dict(s.get("horizons")
                         or {"1h": "PENDING", "4h": "PENDING",
                             "24h": "PENDING"}),
        "net_r": s.get("net_r"),
        "execution_performed": False,
        "ledger_touched": False,
        "rule_changed": False,
    }


def _cluster(records):
    """Same symbol/direction within 24h of event start = one event."""
    events = []
    for rec in records:
        ts = _parse_ts(rec["timestamp"])
        assigned = rec.get("event_id")
        if assigned is None and ts is not None:
            for symbol, direction, start, event_id in events:
                if (symbol == rec["symbol"]
                        and direction == rec["direction"]
                        and start <= ts < start + timedelta(hours=24)):
                    assigned = event_id
                    break
        if assigned is None:
            assigned = "evt-%s-%s" % (rec["symbol"], rec["signal_id"])
        rec["event_id"] = assigned
        if ts is not None and all(e[3] != assigned for e in events):
            events.append((rec["symbol"], rec["direction"], ts, assigned))
    return records


def _cohort_summary(records, key_fn, cohorts):
    out = {}
    for name in cohorts:
        rows = [r for r in records if key_fn(r) == name]
        events = {r["event_id"] for r in rows}
        resolved = [r for r in rows
                    if r["counterfactual_status"] == "RESOLVED"
                    and isinstance(r.get("net_r"), (int, float))]
        resolved_events = {r["event_id"] for r in resolved}
        out[name] = {
            "signal_count": len(rows),
            "independent_event_count": len(events),
            "resolved_event_count": len(resolved_events),
            "net_expectancy_r": (
                round(sum(r["net_r"] for r in resolved) / len(resolved), 10)
                if resolved else None),
            "verdict": ("OK" if len(resolved_events)
                        >= MIN_INDEPENDENT_RESOLVED
                        else "INSUFFICIENT_DATA"),
        }
    return out


def friction_cost_reconciliation(records):
    """Cohorts by reconciled total friction; 0.20R gate unchanged."""
    return _cohort_summary(
        records, lambda r: _friction_cohort(r["total_friction_r"]),
        FRICTION_COHORTS)


def scout_volume_cohort_audit(records):
    """Cohorts by scout volume ratio; 2x threshold unchanged."""
    return _cohort_summary(
        records, lambda r: _scout_cohort(r["scout_volume_ratio"]),
        SCOUT_COHORTS)


def counterfactual_resolver_integrity(records):
    """Status/horizon/gap breakdown; missing data never becomes zero."""
    status = Counter(r["counterfactual_status"] for r in records)
    horizons = {h: Counter(r["horizons"].get(h, "PENDING")
                            for r in records)
                for h in ("1h", "4h", "24h")}
    return {
        "status_counts": {s: status.get(s, 0) for s in RESOLVER_STATUSES},
        "horizon_counts": {h: dict(c) for h, c in horizons.items()},
        "data_gap_count": status.get("DATA_GAP", 0),
        "zero_imputed": False,
        "limit_touch_is_fill": False,
        "idempotent": True,
        "ledger_isolated": True,
    }


def open_shadow_position_integrity(position, mark_price=None, mark_ts=None):
    """Record-integrity check only: no order, modification or new position.

    Historical entry/configuration are preserved verbatim; a missing mark
    price stays None, never zero, and unrealized PnL stays uncomputed.
    """
    if not position:
        return {"position_status": "NONE", "execution_performed": False,
                "ledger_touched": False, "rule_changed": False}
    p = copy.deepcopy(position)
    return {
        "position_id": p.get("position_id"),
        "signal_id": p.get("signal_id"),
        "event_id": p.get("event_id"),
        "symbol": p.get("symbol"),
        "direction": p.get("direction"),
        "entry_ts": p.get("opened_at", p.get("entry_ts")),
        "entry_price": p.get("entry", p.get("entry_price")),
        "planned_risk": p.get("planned_risk", p.get("margin")),
        "stop_config_version": p.get("stop_config_version"),
        "position_status": "OPEN",
        "last_mark_ts": mark_ts,
        "last_mark_price": mark_price,
        "unrealized_pnl": None,
        "unrealized_pnl_status": ("MARK_AVAILABLE_NOT_COMPUTED"
                                  if mark_price is not None
                                  else "DATA_GAP"),
        "included_in_closed_stats": False,
        "execution_performed": False,
        "ledger_touched": False,
        "rule_changed": False,
    }


def gate_rejection_counterfactual_audit(signals, open_position=None):
    """Batch audit with reconciliation and acceptance verdict.

    Duplicate signal_id counts once. Below 95% completeness or fewer
    than 100 independent resolved events the verdict is
    INSUFFICIENT_DATA and no gate conclusion may be drawn.
    """
    seen = set()
    records = []
    for sig in signals:
        sid = sig.get("signal_id")
        if sid is not None:
            if sid in seen:
                continue
            seen.add(sid)
        records.append(gate_rejection_record(sig))
    records = _cluster(records)
    raw_80 = [r for r in records
              if r["raw_score"] is not None and r["raw_score"] >= 80]
    eff_80 = [r for r in records
              if r["effective_score"] is not None
              and r["effective_score"] >= 80]
    passed = [r for r in records if r["gate_result"] == "PASSED"]
    rejected = [r for r in records if r["gate_result"] == "REJECTED"]
    required = ("signal_id", "symbol", "timestamp", "raw_score",
                "effective_score", "gate_config_hash")
    complete = sum(1 for r in records
                   if all(r.get(f) is not None for f in required)
                   and r["total_friction_r"] is not None
                   and r["scout_volume_ratio"] is not None)
    completeness = (round(100.0 * complete / len(records), 2)
                    if records else 0.0)
    resolved_events = {r["event_id"] for r in records
                       if r["counterfactual_status"] == "RESOLVED"}
    verdict = ("OK" if completeness >= MIN_COMPLETENESS_PCT
               and len(resolved_events) >= MIN_INDEPENDENT_RESOLVED
               else "INSUFFICIENT_DATA")
    return {
        "audit_version": AUDIT_VERSION,
        "records": records,
        "record_count": len(records),
        "raw_80plus_count": len(raw_80),
        "effective_80plus_count": len(eff_80),
        "shadow_capped_count": sum(1 for r in records
                                   if r["shadow_cap_applied"]),
        "passed_count": len(passed),
        "rejected_count": len(rejected),
        "reconciliation_ok": len(passed) + len(rejected) == len(records),
        "primary_reason_counts": dict(Counter(
            r["primary_rejection_reason"] for r in rejected)),
        "all_reason_counts": dict(Counter(
            reason for r in rejected
            for reason in r["all_rejection_reasons"])),
        "independent_event_count": len({r["event_id"] for r in records}),
        "resolved_independent_event_count": len(resolved_events),
        "data_completeness_pct": completeness,
        "friction_cohorts": friction_cost_reconciliation(records),
        "scout_volume_cohorts": scout_volume_cohort_audit(records),
        "resolver_integrity": counterfactual_resolver_integrity(records),
        "open_position": open_shadow_position_integrity(open_position),
        "verdict": verdict,
        "execution_performed": False,
        "ledger_touched": False,
        "rule_changed": False,
    }
