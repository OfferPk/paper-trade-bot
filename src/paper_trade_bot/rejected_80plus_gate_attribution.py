"""Rejected 80+ gate attribution v1 (paper/shadow only, no execution).

ChatGPT suggestion 2026-12-27 14:59 PKT: individual rejection post-mortem
for the 12 raw 80+ candidates (9 effective, 3 shadow-capped, 0 gate-pass)
without relaxing any gate. Immutable snapshot with hash, raw/effective
reconciliation, friction/funding/scout-volume/choppy/multi-gate groups
(overlap labelled, independent event counted once), funding fields kept
NULL with an explicit gap reason when missing (negative funding is never
assumed a benefit), and 1H/4H/24H counterfactual resolution where a limit
touch is not a fill and missing data is never zero. Counterfactuals never
touch any actual ledger. No rule change: a future gate change needs 100+
independent resolved events per cohort (200-300 stronger), >=95%
completeness/clustering, chronological out-of-sample + untouched holdout,
verified costs, event-level CIs, multiple regimes and Chief approval.
"""
import copy
import hashlib
import json
from collections import Counter
from datetime import datetime, timedelta, timezone

AUDIT_VERSION = "rejected-80plus-gate-attribution-v1"
GROUPS = ("FRICTION_REJECTED", "FUNDING_REJECTED", "SCOUT_VOLUME_REJECTED",
          "CHOPPY_REJECTED", "MULTI_GATE_REJECTED")
REASON_TO_GROUP = {"friction": "FRICTION_REJECTED",
                   "funding": "FUNDING_REJECTED",
                   "scout_volume": "SCOUT_VOLUME_REJECTED",
                   "choppy": "CHOPPY_REJECTED"}
FUNDING_FIELDS = ("funding_rate", "funding_interval", "funding_timestamp",
                  "funding_source", "funding_cost_r")
HORIZONS = ("1h", "4h", "24h")
RESOLVER_STATUSES = ("PENDING", "RETRY_PENDING", "RESOLVED", "NO_FILL",
                     "DATA_GAP", "INVALID")
MIN_INDEPENDENT_RESOLVED = 100
MIN_COMPLETENESS_PCT = 95.0
REQUIRED_FIELDS = ("signal_id", "symbol", "signal_ts", "raw_score",
                   "effective_score", "regime", "gate_config_hash",
                   "source_data_ts")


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


def _snapshot_hash(rec):
    payload = {k: rec.get(k) for k in (
        "signal_id", "event_id", "symbol", "signal_ts", "raw_score",
        "effective_score", "shadow_cap_applied", "regime",
        "strategy_version", "primary_rejection_reason",
        "all_rejection_reasons", "gate_config_hash", "source_data_ts")}
    return hashlib.sha256(json.dumps(
        payload, sort_keys=True, default=str).encode()).hexdigest()


def rejected_80plus_record(signal):
    """Immutable diagnostic record for one rejected raw-80+ candidate."""
    s = copy.deepcopy(signal)
    raw = s.get("raw_score", s.get("score"))
    effective = s.get("effective_score", raw)
    reasons = list(s.get("all_rejection_reasons")
                   or s.get("failed_gates") or [])
    gate_reasons = [r for r in reasons if r in REASON_TO_GROUP]
    groups = [REASON_TO_GROUP[r] for r in gate_reasons]
    if len(gate_reasons) > 1:
        groups.append("MULTI_GATE_REJECTED")
    funding = {f: s.get(f) for f in FUNDING_FIELDS}
    funding_missing = [f for f, v in funding.items() if v is None]
    horizons_in = s.get("horizons") or {}
    horizons = {}
    for h in HORIZONS:
        entry = horizons_in.get(h) or {}
        if isinstance(entry, str):
            entry = {"resolver_status": entry}
        status = entry.get("resolver_status", "PENDING")
        if status not in RESOLVER_STATUSES:
            status = "INVALID"
        net = entry.get("net_r")
        # NO_FILL / DATA_GAP / incomplete horizons never carry a P&L.
        if status != "RESOLVED":
            net = None
        horizons[h] = {
            "resolver_status": status,
            "fill_status": entry.get("fill_status"),
            "hypothetical_fill_ts": entry.get("hypothetical_fill_ts"),
            "hypothetical_fill_price": entry.get("hypothetical_fill_price"),
            "spread_r": entry.get("spread_r"),
            "slippage_r": entry.get("slippage_r"),
            "fee_r": entry.get("fee_r"),
            "funding_cost_r": entry.get("funding_cost_r"),
            "gross_r": entry.get("gross_r") if status == "RESOLVED" else None,
            "net_r": net,
            "data_gap_reason": entry.get("data_gap_reason"),
            "limit_touch_is_fill": False,
        }
    rec = {
        "signal_id": s.get("signal_id"),
        "event_id": s.get("event_id"),
        "symbol": s.get("symbol"),
        "direction": s.get("direction", "long"),
        "signal_ts": s.get("signal_ts", s.get("timestamp")),
        "raw_score": raw,
        "effective_score": effective,
        "shadow_cap_applied": bool(
            s.get("shadow_cap_applied")
            or (raw is not None and effective is not None
                and effective < raw)),
        "regime": s.get("regime"),
        "strategy_version": s.get("strategy_version"),
        "primary_rejection_reason": (
            s.get("primary_rejection_reason")
            or (reasons[0] if reasons else None)),
        "all_rejection_reasons": reasons,
        "groups": groups,
        "gate_config_hash": s.get("gate_config_hash"),
        "source_data_ts": s.get("source_data_ts"),
        "friction_r": s.get("friction_r"),
        "scout_volume_ratio": s.get("scout_volume_ratio",
                                    s.get("volume_ratio")),
        "funding": funding,
        "funding_data_status": ("DATA_GAP" if funding_missing else "OK"),
        "funding_gap_reason": (
            "missing: " + ",".join(funding_missing)
            if funding_missing else None),
        "negative_funding_assumed_benefit": False,
        "horizons": horizons,
        "execution": "NONE",
        "execution_performed": False,
        "ledger_touched": False,
        "rule_changed": False,
        "audit_version": AUDIT_VERSION,
    }
    rec["snapshot_hash"] = _snapshot_hash(rec)
    return rec


def _cluster(records):
    """Same symbol/direction within 24h of event start = one event."""
    events = []
    for rec in records:
        ts = _parse_ts(rec["signal_ts"])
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


def rejected_80plus_gate_attribution(signals):
    """Full attribution audit; duplicate signal_id ingested once only."""
    seen, records = set(), []
    for sig in signals:
        sid = sig.get("signal_id")
        if sid is not None and sid in seen:
            continue
        seen.add(sid)
        records.append(rejected_80plus_record(sig))
    _cluster(records)
    raw80 = [r for r in records
             if isinstance(r["raw_score"], (int, float))
             and r["raw_score"] >= 80]
    eff80 = [r for r in records
             if isinstance(r["effective_score"], (int, float))
             and r["effective_score"] >= 80]
    capped = [r for r in records if r["shadow_cap_applied"]]
    primary = Counter(r["primary_rejection_reason"] for r in records)
    all_reasons = Counter()
    for r in records:
        all_reasons.update(r["all_rejection_reasons"])
    group_counts = {g: sum(1 for r in records if g in r["groups"])
                    for g in GROUPS}
    group_events = {g: len({r["event_id"] for r in records
                             if g in r["groups"]}) for g in GROUPS}
    horizon_status = {h: dict(Counter(
        r["horizons"][h]["resolver_status"] for r in records))
        for h in HORIZONS}
    resolved_events = {r["event_id"] for r in records
                       if any(r["horizons"][h]["resolver_status"]
                              == "RESOLVED" for h in HORIZONS)}
    present = sum(1 for r in records for f in REQUIRED_FIELDS
                  if r.get(f) is not None)
    total_fields = len(records) * len(REQUIRED_FIELDS)
    completeness = (round(100.0 * present / total_fields, 2)
                    if total_fields else None)
    verdict = ("OK" if len(resolved_events) >= MIN_INDEPENDENT_RESOLVED
               and completeness is not None
               and completeness >= MIN_COMPLETENESS_PCT
               else "INSUFFICIENT_DATA")
    return {
        "audit_version": AUDIT_VERSION,
        "record_count": len(records),
        "raw_80plus_count": len(raw80),
        "effective_80plus_count": len(eff80),
        "shadow_capped_count": len(capped),
        "reconciliation_ok": len(raw80) == len(eff80) + len(
            [r for r in capped
             if isinstance(r["effective_score"], (int, float))
             and r["effective_score"] < 80]),
        "independent_event_count": len({r["event_id"] for r in records}),
        "primary_reason_counts": dict(primary),
        "all_reason_counts": dict(all_reasons),
        "group_counts": group_counts,
        "group_independent_event_counts": group_events,
        "horizon_status_counts": horizon_status,
        "no_fill_count": sum(
            1 for r in records for h in HORIZONS
            if r["horizons"][h]["resolver_status"] == "NO_FILL"),
        "data_gap_count": sum(
            1 for r in records for h in HORIZONS
            if r["horizons"][h]["resolver_status"] == "DATA_GAP"),
        "funding_data_gap_count": sum(
            1 for r in records if r["funding_data_status"] == "DATA_GAP"),
        "resolved_independent_event_count": len(resolved_events),
        "completeness_pct": completeness,
        "verdict": verdict,
        "records": records,
        "zero_imputed": False,
        "limit_touch_is_fill": False,
        "ledger_touched": False,
        "rule_changed": False,
        "execution_performed": False,
    }
