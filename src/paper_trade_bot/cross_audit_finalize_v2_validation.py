"""Cross-audit finalize v2 validation (ChatGPT 2026-12-30 01:00 PKT).

DIAGNOSTIC ONLY, paper/shadow only. Validates the existing cross-audit /
delayed-signal reconciliation instead of a new project: the same delayed
ETH event recorded in cohort + daily ledgers is ONE independent event,
delayed wins/losses stay in their own bucket (never ordinary edge), an
open danger-shadow trade (AERO) is excluded from closed P&L and missing
price data is PENDING/DATA_GAP (never an assumed exit), a confirmed exit
closes exactly once, original entry/stop/target are immutable, future
timestamps are rejected, and costs enter net P&L exactly once.
QAIDA-TABDEELI: NONE -- no gate, volume, friction or risk rule changes;
no execution path exists here.
"""
import copy
import hashlib
import json
from datetime import datetime

MIN_COMPLETENESS = 0.95
MIN_CLUSTERING = 0.95
MIN_INDEPENDENT_FOR_CONCLUSION = 30
CORE_FIELDS = ("symbol", "direction", "entry", "stop", "target", "opened_at")


def _parse(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def _event_key(rec):
    if rec.get("event_id"):
        return ("event_id", rec["event_id"])
    return ("fingerprint", rec.get("symbol"), rec.get("direction"),
            rec.get("entry"), rec.get("exit"), rec.get("opened_at"))


def _hash(rec):
    payload = json.dumps({f: rec.get(f) for f in CORE_FIELDS},
                         sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def reconcile_delayed_ledgers(records, as_of=None):
    """One row per independent event; input read-only, no execution."""
    as_of_dt = _parse(as_of)
    groups, order = {}, []
    for rec in copy.deepcopy(list(records)):
        key = _event_key(rec)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(rec)
    events, conflicts = [], 0
    for key in order:
        rows = groups[key]
        first = rows[0]
        issues = []
        # Immutable core: every ledger copy must agree on entry/stop/target.
        if len({_hash(r) for r in rows}) > 1:
            issues.append("core_fields_conflict")
        for r in rows:
            for f in ("opened_at", "exit_at", "entry_price_at_pkt"):
                ts = _parse(r.get(f))
                if ts is not None and as_of_dt is not None and ts > as_of_dt:
                    issues.append(f"future_{f}")
        delayed = any(r.get("delayed") for r in rows)
        is_open = any(str(r.get("status") or "").lower() == "open"
                      or (r.get("exit") is None and r.get("outcome") is None)
                      for r in rows)
        # Costs exactly once: net = gross - costs when both recorded;
        # a recorded pnl already net of costs is never re-charged.
        net = None
        closed = [r for r in rows if r.get("pnl") is not None]
        if closed and not is_open:
            r0 = closed[0]
            if r0.get("gross_pnl") is not None and r0.get("costs") is not None:
                net = r0["gross_pnl"] - r0["costs"]
                if abs(net - r0["pnl"]) > 1e-6:
                    issues.append("net_pnl_cost_mismatch")
            else:
                net = r0["pnl"]
        if issues:
            conflicts += 1
        events.append({
            "event_key": [str(x) for x in key],
            "symbol": first.get("symbol"),
            "direction": first.get("direction"),
            "entry": first.get("entry"), "stop": first.get("stop"),
            "target": first.get("target"),
            "core_hash": _hash(first),
            "ledger_copies": len(rows),
            "ledgers": sorted({r.get("ledger") for r in rows if r.get("ledger")}),
            "delayed": delayed,
            "bucket": "delayed_signal_research" if delayed else "ordinary",
            "in_ordinary_edge": not delayed and not is_open and not issues,
            "status": "OPEN" if is_open else "CLOSED",
            "in_closed_pnl": not is_open and net is not None and not issues,
            "net_pnl_once": net if not is_open else None,
            "outcome": None if is_open else first.get("outcome"),
            "issues": sorted(set(issues)),
            "record_status": "UNRESOLVED" if issues else "MATCH",
            "execution": None,
        })
    delayed_closed = [e for e in events if e["delayed"] and e["status"] == "CLOSED"]
    total_fields = len(CORE_FIELDS) * len(events)
    missing = sum(1 for e in events for f in CORE_FIELDS if e.get(f) is None
                  and f != "opened_at")
    completeness = (1.0 - missing / total_fields) if total_fields else None
    verdict = "INSUFFICIENT_DATA"
    if completeness is not None and completeness >= MIN_COMPLETENESS and \
            len(events) >= MIN_INDEPENDENT_FOR_CONCLUSION and not conflicts:
        verdict = "DIAGNOSTIC_ONLY_NO_GATE_CHANGE"
    return {
        "events": events,
        "independent_events": len(events),
        "ledger_copies_total": sum(e["ledger_copies"] for e in events),
        "delayed_closed_wins": sum(1 for e in delayed_closed
                                    if e["outcome"] == "win"),
        "delayed_closed_losses": sum(1 for e in delayed_closed
                                      if e["outcome"] == "lose"),
        "ordinary_edge_events": sum(1 for e in events if e["in_ordinary_edge"]),
        "conflicts": conflicts,
        "data_completeness": completeness,
        "verdict": verdict,
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
        "execution": None,
    }


def danger_shadow_observation(open_trade, price=None, price_at=None,
                              price_source=None, as_of=None):
    """Open danger-shadow: missing price is PENDING/DATA_GAP, never exit."""
    t = copy.deepcopy(open_trade) if isinstance(open_trade, dict) else {}
    base = {
        "symbol": t.get("symbol"), "entry": t.get("entry"),
        "stop": t.get("stop"), "target": t.get("target"),
        "core_hash": _hash(t), "bucket": "danger_shadow",
        "in_ordinary_edge": False, "in_closed_pnl": False,
        "execution": None, "gate_change_allowed": False,
    }
    if price is None or price_at is None or price_source is None:
        return {**base, "status": "PENDING", "data_status": "DATA_GAP",
                "exit": None, "outcome": None, "net_pnl_once": None}
    ts, as_of_dt = _parse(price_at), _parse(as_of)
    if ts is not None and as_of_dt is not None and ts > as_of_dt:
        return {**base, "status": "UNRESOLVED", "data_status": "FUTURE_DATA",
                "exit": None, "outcome": None, "net_pnl_once": None}
    direction = str(t.get("direction") or "long").lower()
    stop, target = t.get("stop"), t.get("target")
    hit = None
    if stop is not None and target is not None:
        if direction == "long":
            hit = "stop" if price <= stop else "target" if price >= target else None
        else:
            hit = "stop" if price >= stop else "target" if price <= target else None
    if hit is None:
        return {**base, "status": "OPEN", "data_status": "OBSERVED",
                "price": price, "exit": None, "outcome": None,
                "net_pnl_once": None}
    return {**base, "status": "EXIT_CONFIRMED", "data_status": "OBSERVED",
            "exit": stop if hit == "stop" else target, "exit_reason": hit,
            "outcome": "win" if hit == "target" else "lose",
            "net_pnl_once": None}  # net only from ledger gross/costs, once


def close_once(closed_event_keys, event_key):
    """Idempotent close: second close of same event is a no-op."""
    keys = list(closed_event_keys)
    if event_key in keys:
        return {"closed": False, "already_closed": True, "keys": keys}
    return {"closed": True, "already_closed": False, "keys": keys + [event_key]}
