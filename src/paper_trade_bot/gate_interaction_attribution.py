"""Gate interaction attribution v2 (paper/shadow only, no execution).

ChatGPT suggestion 2026-12-27 17:01 PKT: preserve all 14 raw / 12 effective
80+ candidates (2 dry-run pass, 12 rejected) individually, classify gate
interactions (single vs multi-gate, independent event counted once),
reconcile passed/rejected costs with missing components kept NULL (never
zero), and regression-check counterfactual integrity. No rule change:
future gate change needs 100+ independent resolved/cohort, chronological
OOS + untouched holdout, verified after-cost, event CIs, multiple regimes
and Chief approval. Dry-run pass is not execution permission.
"""
import copy
import hashlib
import json
from collections import Counter
from datetime import datetime, timedelta, timezone

AUDIT_VERSION = "gate-interaction-attribution-v2"
GATES = ("friction", "scout_volume", "funding", "choppy", "stop_cap")
COST_FIELDS = ("spread_r", "slippage_r", "entry_fee_r", "exit_fee_r",
               "funding_cost_r", "other_cost_r")
HORIZONS = ("1h", "4h", "24h")
RESOLVER_STATUSES = ("PENDING", "RETRY_PENDING", "RESOLVED", "NO_FILL",
                     "DATA_GAP", "INVALID")
REQUIRED = ("signal_id", "symbol", "signal_ts", "raw_score",
            "effective_score", "regime", "gate_config_hash", "source_data_ts")


def _ts(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def interaction_label(reasons):
    gates = [g for g in GATES if g in reasons]
    if not gates:
        return "PASS"
    if len(gates) == 1:
        return gates[0].upper() + "_ONLY"
    return "+".join(g.upper() for g in gates)


def cost_reconciliation(signal):
    """Total/net R only when every required component is documented."""
    costs = {f: signal.get(f) for f in COST_FIELDS}
    missing = [f for f, v in costs.items() if v is None]
    total = None if missing else round(sum(costs.values()), 10)
    gross = signal.get("gross_r")
    net = None
    if gross is not None and total is not None:
        net = round(gross - total, 10)
    return {"costs": costs, "missing_cost_fields": missing,
            "cost_status": "DATA_GAP" if missing else "OK",
            "total_cost_r": total, "gross_r": gross, "net_r": net,
            "cost_model_version": signal.get("cost_model_version"),
            "cost_source_ts": signal.get("cost_source_ts"),
            "missing_cost_treated_as_zero": False}


def candidate_record(signal):
    s = copy.deepcopy(signal)
    raw = s.get("raw_score", s.get("score"))
    eff = s.get("effective_score", raw)
    reasons = list(s.get("all_rejection_reasons") or s.get("failed_gates") or [])
    passed = not reasons
    horizons = {}
    for h in HORIZONS:
        e = (s.get("horizons") or {}).get(h) or {}
        if isinstance(e, str):
            e = {"resolver_status": e}
        status = e.get("resolver_status", "PENDING")
        if status not in RESOLVER_STATUSES:
            status = "INVALID"
        horizons[h] = {
            "resolver_status": status,
            "fill_status": e.get("fill_status"),
            "net_r": e.get("net_r") if status == "RESOLVED" else None,
            "data_gap_reason": e.get("data_gap_reason"),
            "limit_touch_is_fill": False,
            "incomplete_candle_used": False,
        }
    rec = {
        "signal_id": s.get("signal_id"), "event_id": s.get("event_id"),
        "experiment_id": s.get("experiment_id"),
        "symbol": s.get("symbol"), "direction": s.get("direction", "long"),
        "signal_ts": s.get("signal_ts", s.get("timestamp")),
        "source_data_ts": s.get("source_data_ts"),
        "raw_score": raw, "effective_score": eff,
        "shadow_cap_applied": bool(s.get("shadow_cap_applied") or
                                   (raw is not None and eff is not None
                                    and eff < raw)),
        "regime": s.get("regime"),
        "primary_rejection_reason": s.get("primary_rejection_reason")
        or (reasons[0] if reasons else None),
        "all_rejection_reasons": reasons,
        "interaction": interaction_label(reasons),
        "gate_config_hash": s.get("gate_config_hash"),
        "friction_r": s.get("friction_r"),
        "scout_volume_ratio": s.get("scout_volume_ratio",
                                    s.get("volume_ratio")),
        "funding_rate": s.get("funding_rate"),
        "stop_distance_pct": s.get("stop_distance_pct"),
        "stop_cap_status": s.get("stop_cap_status"),
        "counterfactual_status": s.get("counterfactual_status", "PENDING"),
        "dry_run_pass": passed,
        "cost_reconciliation": cost_reconciliation(s),
        "horizons": horizons,
        "execution": "NONE", "execution_performed": False,
        "ledger_touched": False, "rule_changed": False,
        "audit_version": AUDIT_VERSION,
    }
    payload = {k: rec.get(k) for k in REQUIRED + ("all_rejection_reasons",)}
    rec["snapshot_hash"] = hashlib.sha256(json.dumps(
        payload, sort_keys=True, default=str).encode()).hexdigest()
    return rec


def gate_interaction_attribution(signals):
    seen, records = set(), []
    for sig in signals:
        sid = sig.get("signal_id")
        if sid is not None and sid in seen:
            continue  # duplicate ingestion counted once
        seen.add(sid)
        records.append(candidate_record(sig))
    # Event clustering: same symbol/direction within 24h = one event.
    events = []
    for rec in records:
        ts = _ts(rec["signal_ts"])
        assigned = rec.get("event_id")
        if assigned is None and ts is not None:
            for sym, direction, start, eid in events:
                if (sym == rec["symbol"] and direction == rec["direction"]
                        and start <= ts < start + timedelta(hours=24)):
                    assigned = eid
                    break
        if assigned is None:
            assigned = "evt-%s-%s" % (rec["symbol"], rec["signal_id"])
        rec["event_id"] = assigned
        if ts is not None and all(e[3] != assigned for e in events):
            events.append((rec["symbol"], rec["direction"], ts, assigned))
    raw80 = [r for r in records
             if r["raw_score"] is not None and r["raw_score"] >= 80]
    eff80 = [r for r in records
             if r["effective_score"] is not None and r["effective_score"] >= 80]
    capped = [r for r in raw80 if r["shadow_cap_applied"]]
    passed = [r for r in records if r["dry_run_pass"]]
    rejected = [r for r in records if not r["dry_run_pass"]]
    interaction_counts = Counter(r["interaction"] for r in rejected)
    interaction_events = {}
    for label in interaction_counts:
        interaction_events[label] = len({r["event_id"] for r in rejected
                                         if r["interaction"] == label})
    present = sum(1 for r in records for f in REQUIRED if r.get(f) is not None)
    completeness = (round(100.0 * present / (len(records) * len(REQUIRED)), 2)
                    if records else 0.0)
    resolved_events = {r["event_id"] for r in records
                       if any(h["resolver_status"] == "RESOLVED"
                              for h in r["horizons"].values())}
    horizon_counts = {h: dict(Counter(r["horizons"][h]["resolver_status"]
                                      for r in records)) for h in HORIZONS}
    verdict = ("INSUFFICIENT_DATA" if len(resolved_events) < 50
               or completeness < 95.0 else "INITIAL_COMPARISON_ONLY")
    return {
        "records": records, "record_count": len(records),
        "raw_80plus_count": len(raw80),
        "effective_80plus_count": len(eff80),
        "shadow_capped_count": len(capped),
        "reconciliation_ok": len(raw80) == len(eff80) + len(capped),
        "dry_run_pass_count": len(passed),
        "rejected_count": len(rejected),
        "interaction_counts": dict(interaction_counts),
        "interaction_independent_event_counts": interaction_events,
        "all_reason_counts": dict(Counter(
            g for r in rejected for g in r["all_rejection_reasons"])),
        "independent_event_count": len({r["event_id"] for r in records}),
        "resolved_independent_event_count": len(resolved_events),
        "completeness_pct": completeness,
        "horizon_status_counts": horizon_counts,
        "verdict": verdict,
        "execution_performed": False, "ledger_touched": False,
        "rule_changed": False, "audit_version": AUDIT_VERSION,
    }
