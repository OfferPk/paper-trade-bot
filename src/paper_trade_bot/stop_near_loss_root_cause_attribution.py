"""Stop-near loss root-cause attribution v1 (ChatGPT 2026-12-31 11:06).

DIAGNOSTIC ONLY, paper/shadow only. Forensic audit of stop_qareeb closed
trades (scorecard: 18 band, net -22.0981, kul costs 20.2284). No gate,
stop-distance, risk, ledger or balance change; a result here is not
evidence for widening stops. Missing data stays None (DATA_GAP, never
zero), records are immutable snapshots, future/incomplete candles are
INVALID, costs are never double-counted, ledgers stay separate, and
overlapping events cluster to one independent event. Acceptance needs
>=95% completeness and event clustering, zero duplicate costs and zero
future-data leakage, otherwise INSUFFICIENT_DATA.
QAIDA-TABDEELI: NONE -- every gate remains unchanged.
"""
import copy
import hashlib
import json
from collections import Counter

MIN_COMPLETENESS = 0.95
MIN_CLUSTERING = 0.95
REQUIRED_FIELDS = ("trade_id", "event_id", "ledger_id", "symbol",
                   "entry_timestamp", "exit_timestamp", "entry_price",
                   "planned_stop_price", "planned_stop_distance_pct",
                   "realized_exit_price", "exit_reason", "gross_pnl",
                   "net_pnl", "momentum", "volume_ratio", "regime")
COST_FIELDS = ("entry_fee", "exit_fee", "slippage_cost", "funding_cost")
STOP_BANDS = (("<0.20%", 0.0, 0.20), ("0.20-<0.35%", 0.20, 0.35),
              ("0.35-<0.50%", 0.35, 0.50), ("0.50-<1.0%", 0.50, 1.0),
              ("1.0%+", 1.0, None))
TOL = 1e-6


def _hash(record):
    payload = json.dumps(record, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _band(pct):
    if pct is None:
        return None
    for name, lo, hi in STOP_BANDS:
        if pct >= lo and (hi is None or pct < hi):
            return name
    return None


def audit_records(trades):
    """Immutable diagnostic rows; input read-only, duplicates counted once."""
    rows = copy.deepcopy(list(trades))
    seen, out, duplicates = set(), [], 0
    for rec in rows:
        tid = rec.get("trade_id")
        if tid is not None and tid in seen:
            duplicates += 1
            continue
        if tid is not None:
            seen.add(tid)
        errors = []
        missing = [f for f in REQUIRED_FIELDS if rec.get(f) is None]
        if missing:
            errors.append("MISSING_FIELD")
        if rec.get("realized_exit_price") is None:
            errors.append("MISSING_EXIT")
        costs = {f: rec.get(f) for f in COST_FIELDS}
        if any(v is None for v in costs.values()):
            errors.append("MISSING_COST_COMPONENT")
            total_costs = None
        else:
            total_costs = sum(costs.values())
            stated = rec.get("total_costs")
            if stated is not None and abs(stated - total_costs) > TOL:
                errors.append("COST_DOUBLE_COUNT_OR_MISMATCH")
        gross, net = rec.get("gross_pnl"), rec.get("net_pnl")
        if gross is not None and net is not None and total_costs is not None:
            if abs((gross - total_costs) - net) > 1e-4:
                errors.append("NET_RECONCILIATION_MISMATCH")
        entry_ts = rec.get("entry_timestamp")
        feat_ts = rec.get("feature_timestamp")
        if entry_ts is not None and feat_ts is not None and feat_ts > entry_ts:
            errors.append("FUTURE_DATA_LEAKAGE")
        if rec.get("candle_complete") is False:
            errors.append("INCOMPLETE_CANDLE")
        exit_ts = rec.get("exit_timestamp")
        if entry_ts is not None and exit_ts is not None and exit_ts < entry_ts:
            errors.append("EXIT_BEFORE_ENTRY")
        record = {f: copy.deepcopy(rec.get(f)) for f in REQUIRED_FIELDS}
        record.update(costs)
        record.update({
            "total_costs": total_costs,
            "stop_distance_band": _band(rec.get("planned_stop_distance_pct")),
            "missing_fields": missing,
            "data_quality_errors": sorted(set(errors)),
            "status": "DATA_GAP" if errors else "OBSERVED",
        })
        record["record_hash"] = _hash(record)
        out.append(record)
    return {"records": out, "duplicate_trade_ids": duplicates}


def summarise(trades):
    """Per-ledger attribution, stop bands and data-quality verdict."""
    built = audit_records(trades)
    records = built["records"]
    total = len(records)
    complete = sum(1 for r in records if not r["data_quality_errors"])
    completeness = (complete / total) if total else None
    clustered = sum(1 for r in records if r["event_id"] is not None)
    clustering = (clustered / total) if total else None
    error_counts = Counter(e for r in records
                           for e in r["data_quality_errors"])
    per_ledger = {}
    for ledger in sorted({r["ledger_id"] for r in records
                          if r["ledger_id"] is not None}):
        rows = [r for r in records if r["ledger_id"] == ledger]
        nets = [r["net_pnl"] for r in rows if r["net_pnl"] is not None]
        costs = [r["total_costs"] for r in rows
                 if r["total_costs"] is not None]
        per_ledger[ledger] = {
            "records": len(rows),
            "independent_events": len({r["event_id"] for r in rows
                                       if r["event_id"] is not None}),
            "net_pnl": round(sum(nets), 6) if nets else None,
            "total_costs": round(sum(costs), 6) if costs else None,
            "stop_distance_bands": dict(Counter(
                r["stop_distance_band"] for r in rows
                if r["stop_distance_band"] is not None)),
            "by_regime": dict(Counter(r["regime"] for r in rows
                                      if r["regime"] is not None)),
            "by_exit_reason": dict(Counter(r["exit_reason"] for r in rows
                                           if r["exit_reason"] is not None)),
        }
    enough = (completeness is not None and completeness >= MIN_COMPLETENESS
              and clustering is not None and clustering >= MIN_CLUSTERING
              and not error_counts.get("COST_DOUBLE_COUNT_OR_MISMATCH")
              and not error_counts.get("FUTURE_DATA_LEAKAGE"))
    return {
        "records": records,
        "duplicate_trade_ids": built["duplicate_trade_ids"],
        "total_records": total,
        "independent_events": len({r["event_id"] for r in records
                                   if r["event_id"] is not None}),
        "data_completeness": completeness,
        "event_clustering": clustering,
        "data_quality_errors": dict(error_counts),
        "per_ledger": per_ledger,
        "verdict": "OBSERVED" if enough else "INSUFFICIENT_DATA",
        "stop_widening_evidence": False,
        "threshold_recommendation": None,
    }
