"""15m cohort cost-edge audit (paper/shadow only, no execution).

ChatGPT suggestion 2026-12-27 12:56 PKT: freeze the gross-positive but
cost-negative 15m cohort as a research cohort. Immutable experiment
records, per-timeframe cost-component decomposition (missing component
-> net None, never zero), chronological development/validation/holdout
split (no shuffle, holdout untouched), event clustering so overlapping
signals are not independent evidence. No gate/rule change; promotion
needs 100+ independent resolved events, >=95% completeness/clustering,
chronological OOS + untouched holdout, verified costs, Chief approval.
"""
import copy
import hashlib
import json
from datetime import datetime, timezone

COST_FIELDS = ("spread_cost_r", "slippage_cost_r", "fee_cost_r",
               "other_cost_r")
TIMEFRAMES = ("15m", "30m", "60m")
MIN_INDEPENDENT = 100
MIN_COMPLETENESS_PCT = 95.0
AUDIT_VERSION = "cohort-15m-cost-edge-audit-v1"


def _parse_ts(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def experiment_record(signal, experiment_id, strategy_version,
                      data_snapshot_id, cost_model_version):
    """Immutable record; original values never rewritten by new models."""
    s = copy.deepcopy(signal)
    costs = {f: s.get(f) for f in COST_FIELDS}
    gross = s.get("gross_pnl_r")
    if gross is None or any(v is None for v in costs.values()):
        net, status = None, "DATA_GAP"
    else:
        net = round(gross - sum(costs.values()), 10)
        status = s.get("resolver_status", "RESOLVED")
    rec = {
        "experiment_id": experiment_id,
        "strategy_version": strategy_version,
        "data_snapshot_id": data_snapshot_id,
        "signal_id": s.get("signal_id"),
        "event_id": s.get("event_id"),
        "parent_market_event_id": s.get("parent_market_event_id"),
        "symbol": s.get("symbol"),
        "timeframe": s.get("timeframe"),
        "signal_ts": s.get("signal_ts"),
        "candle_close_ts": s.get("candle_close_ts"),
        "entry_price_reference": s.get("entry_price_reference"),
        "gross_pnl_r": gross,
        **costs,
        "net_pnl_r": net,
        "cost_model_version": cost_model_version,
        "resolver_status": status,
        "execution_performed": False,
        "ledger_touched": False,
        "rule_changed": False,
    }
    rec["record_hash"] = hashlib.sha256(
        json.dumps(rec, sort_keys=True, default=str).encode()
    ).hexdigest()
    return rec


def cost_component_decomposition(records):
    """Per-timeframe gross/cost/net; missing-cost rows excluded from net."""
    out = {}
    for tf in TIMEFRAMES:
        rows = [r for r in records if r.get("timeframe") == tf]
        valid = [r for r in rows if r.get("net_pnl_r") is not None]
        events = {r.get("event_id") or r.get("signal_id") for r in valid}
        gross = round(sum(r["gross_pnl_r"] for r in valid), 10) if valid else None
        costs = {f: (round(sum(r[f] for r in valid), 10) if valid else None)
                 for f in COST_FIELDS}
        total_cost = (round(sum(costs.values()), 10) if valid else None)
        net = round(sum(r["net_pnl_r"] for r in valid), 10) if valid else None
        wins = [r["net_pnl_r"] for r in valid if r["net_pnl_r"] > 0]
        losses = [r["net_pnl_r"] for r in valid if r["net_pnl_r"] < 0]
        out[tf] = {
            "records": len(rows),
            "valid_resolved": len(valid),
            "missing_cost_records": len(rows) - len(valid),
            "independent_events": len(events),
            "gross_pnl_r": gross,
            "cost_components_r": costs,
            "total_cost_r": total_cost,
            "cost_to_abs_gross": (round(total_cost / abs(gross), 10)
                                  if gross else None),
            "net_pnl_r": net,
            "net_expectancy_per_event_r": (
                round(net / len(events), 10) if net is not None and events
                else None),
            "profit_factor_net": (
                round(sum(wins) / abs(sum(losses)), 10)
                if wins and losses else None),
            "avg_win_r": round(sum(wins) / len(wins), 10) if wins else None,
            "avg_loss_r": (round(sum(losses) / len(losses), 10)
                           if losses else None),
        }
    return out


def chronological_split(records, dev_end, validation_end):
    """Pre-registered chronological split; never shuffled."""
    dev_e, val_e = _parse_ts(dev_end), _parse_ts(validation_end)
    parts = {"development": [], "validation": [], "holdout": [],
             "undated": []}
    for r in records:
        ts = _parse_ts(r.get("signal_ts"))
        if ts is None or dev_e is None or val_e is None:
            parts["undated"].append(r)
        elif ts < dev_e:
            parts["development"].append(r)
        elif ts < val_e:
            parts["validation"].append(r)
        else:
            parts["holdout"].append(r)
    return {k: {"records": len(v),
                "signal_ids": [r.get("signal_id") for r in v]}
            for k, v in parts.items()}


def cohort_15m_cost_edge_audit(signals, experiment_id="exp-15m",
                               strategy_version=None,
                               data_snapshot_id=None,
                               cost_model_version=None,
                               dev_end=None, validation_end=None,
                               variants_tested=1):
    seen, records = set(), []
    for s in signals:
        sid = s.get("signal_id")
        if sid is not None and sid in seen:
            continue  # duplicate signal counted once
        seen.add(sid)
        records.append(experiment_record(
            s, experiment_id, strategy_version, data_snapshot_id,
            cost_model_version))
    decomp = cost_component_decomposition(records)
    total = len(records)
    complete = sum(1 for r in records if r["net_pnl_r"] is not None)
    completeness = round(100.0 * complete / total, 2) if total else 0.0
    indep_15m = decomp["15m"]["independent_events"]
    verdict = ("INSUFFICIENT_DATA"
               if indep_15m < MIN_INDEPENDENT
               or completeness < MIN_COMPLETENESS_PCT
               else "REVIEW_HOLDOUT_REQUIRED")
    return {
        "audit_version": AUDIT_VERSION,
        "experiment_id": experiment_id,
        "variants_tested": variants_tested,
        "records": records,
        "cost_decomposition": decomp,
        "chronological_split": chronological_split(
            records, dev_end, validation_end),
        "completeness_pct": completeness,
        "verdict": verdict,
        "promotion_allowed": False,
        "rule_changed": False,
        "ledger_touched": False,
    }
