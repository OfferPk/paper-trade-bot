"""Volume-gate opportunity-cost attribution v1 (ChatGPT 2026-12-28 22:59).

DIAGNOSTIC ONLY, paper/shadow only. Measures how many volume-gate-rejected
candidates are genuinely independent market events and their later
counterfactual outcomes -- explicitly NOT proof the gate is wrong. No gate,
ledger, balance or threshold change. Missing data is DATA_GAP (never zero
return), limit touch is not a fill, unverified fills make no hypothetical
P&L, costs are never double-counted, resolver is idempotent, and 1H/4H/24H
horizons resolve separately without becoming independent events.
QAIDA-TABDEELI: NONE -- every gate remains unchanged.
"""
import copy
import hashlib
import json

MIN_COMPLETENESS = 0.95
MIN_CLUSTERING = 0.95
MIN_INDEPENDENT_RESOLVED = 30
HORIZONS = ("1H", "4H", "24H")
FILL_STATUSES = ("NO_FILL", "FILL_UNVERIFIED", "PENDING", "RESOLVED")
REQUIRED_FIELDS = ("signal_id", "event_id", "signal_timestamp",
                   "candle_close_timestamp", "symbol", "direction",
                   "timeframe", "volume_ratio", "volume_baseline",
                   "volume_gate_version", "primary_rejection_reason",
                   "all_rejection_reasons", "counterfactual_fill_status",
                   "resolver_version", "data_quality_status")
COST_FIELDS = ("spread_r", "slippage_r", "fees_r")


def _hash(record):
    payload = json.dumps(record, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def audit_records(candidates):
    """Immutable diagnostic rows; input read-only, duplicates counted once.

    Same event_id (one market episode) clusters to one independent event;
    extra signals in the episode are kept as rows but never double-counted.
    """
    rows = copy.deepcopy(list(candidates))
    seen_signals, out, duplicates = set(), [], 0
    for rec in rows:
        sid = rec.get("signal_id")
        if sid is not None and sid in seen_signals:
            duplicates += 1
            continue
        if sid is not None:
            seen_signals.add(sid)
        errors = []
        if any(rec.get(f) is None for f in REQUIRED_FIELDS):
            errors.append("MISSING_FIELD")
        # No lookahead: gate decision may only use candles closed by signal time.
        sig_ts = rec.get("signal_timestamp")
        close_ts = rec.get("candle_close_timestamp")
        if sig_ts is not None and close_ts is not None and close_ts > sig_ts:
            errors.append("LOOKAHEAD_CANDLE_AFTER_SIGNAL")
        if rec.get("candle_complete") is False:
            errors.append("INCOMPLETE_CANDLE")
        status = rec.get("counterfactual_fill_status")
        if status is not None and status not in FILL_STATUSES:
            errors.append("UNKNOWN_FILL_STATUS")
        # Limit touch alone is not a fill; unverified fill makes no P&L.
        net_r = rec.get("hypothetical_net_r")
        if rec.get("limit_touched") and status == "RESOLVED" \
                and not rec.get("fill_verified"):
            errors.append("LIMIT_TOUCH_NOT_FILL")
            net_r = None
        if status != "RESOLVED" or not rec.get("fill_verified"):
            if net_r is not None and status in ("NO_FILL", "FILL_UNVERIFIED",
                                                "PENDING"):
                errors.append("PNL_WITHOUT_VERIFIED_FILL")
            net_r = None if status != "RESOLVED" else net_r
        # Costs: each component once; a stated total must equal the sum.
        costs = [rec.get(f) for f in COST_FIELDS]
        if any(c is not None for c in costs):
            if any(c is None for c in costs):
                errors.append("MISSING_COST_COMPONENT")
                total_cost = None
            else:
                total_cost = sum(costs)
                stated = rec.get("total_cost_r")
                if stated is not None and abs(stated - total_cost) > 1e-9:
                    errors.append("COST_DOUBLE_COUNT_OR_MISMATCH")
        else:
            total_cost = None
        # Missing market data is DATA_GAP, never zero return.
        data_quality = rec.get("data_quality_status")
        if rec.get("market_data_missing"):
            data_quality = "DATA_GAP"
            net_r = None
        horizons = {}
        for h in HORIZONS:
            hrec = (rec.get("horizons") or {}).get(h) or {}
            h_net = hrec.get("net_r")
            if hrec.get("status") != "RESOLVED" or hrec.get("market_data_missing"):
                h_net = None
            horizons[h] = {"status": hrec.get("status", "PENDING"),
                           "net_r": h_net}
        row = {f: rec.get(f) for f in REQUIRED_FIELDS}
        row.update({
            "regime": rec.get("regime"),
            "data_quality_status": data_quality,
            "hypothetical_net_r": net_r,
            "total_cost_r": total_cost,
            "horizons": horizons,
            "errors": errors,
            "valid": not errors,
        })
        row["record_hash"] = _hash(row)
        out.append(row)
    return {"rows": out, "duplicates_skipped": duplicates}


def resolve(records, resolutions):
    """Idempotent resolver: re-running never duplicates a result.

    resolutions: {(signal_id, horizon): {"status":..., "net_r":...}}.
    Returns a new list; already-resolved horizons are left untouched.
    """
    out = copy.deepcopy(list(records))
    for row in out:
        for h in HORIZONS:
            key = (row.get("signal_id"), h)
            if key not in resolutions:
                continue
            current = row["horizons"][h]
            if current["status"] == "RESOLVED":
                continue  # idempotent: first resolution stands
            res = resolutions[key]
            net_r = res.get("net_r")
            if res.get("status") != "RESOLVED" or res.get("market_data_missing"):
                net_r = None
            row["horizons"][h] = {"status": res.get("status", "PENDING"),
                                  "net_r": net_r}
    return out


def summarize(audit):
    """Independent-event summary; <30 resolved or <95% quality = INSUFFICIENT_DATA."""
    rows = audit["rows"]
    events = {}
    for row in rows:
        eid = row.get("event_id")
        if eid is not None and eid not in events:
            events[eid] = row  # one row per independent episode
    independent = list(events.values())
    resolved = [r for r in independent
                if r["counterfactual_fill_status"] == "RESOLVED"
                and r["hypothetical_net_r"] is not None and r["valid"]]
    complete = [r for r in rows if r["valid"]
                and r["data_quality_status"] != "DATA_GAP"]
    completeness = len(complete) / len(rows) if rows else 0.0
    clustered = [r for r in rows if r.get("event_id") is not None]
    clustering = len(clustered) / len(rows) if rows else 0.0
    verdict = "OK"
    if len(resolved) < MIN_INDEPENDENT_RESOLVED \
            or completeness < MIN_COMPLETENESS or clustering < MIN_CLUSTERING:
        verdict = "INSUFFICIENT_DATA"
    nets = [r["hypothetical_net_r"] for r in resolved]
    wins = [n for n in nets if n > 0]
    losses = [n for n in nets if n < 0]
    equity, peak, max_dd = 0.0, 0.0, 0.0
    for n in nets:
        equity += n
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    return {
        "signals": len(rows),
        "independent_events": len(independent),
        "independent_resolved": len(resolved),
        "completeness": completeness,
        "clustering": clustering,
        "verdict": verdict,
        "net_expectancy_r": sum(nets) / len(nets) if nets else None,
        "avg_win_r": sum(wins) / len(wins) if wins else None,
        "avg_loss_r": sum(losses) / len(losses) if losses else None,
        "profit_factor": (sum(wins) / abs(sum(losses))) if losses else None,
        "max_drawdown_r": max_dd if nets else None,
        "fill_rate": (len(resolved) / len(independent)) if independent else None,
        "total_cost_r": sum(r["total_cost_r"] for r in resolved
                            if r["total_cost_r"] is not None) if resolved else None,
        "gate_relaxation_evidence": False,
    }


def _status_counts(rows):
    counts = {"NO_FILL": 0, "PENDING": 0, "DATA_GAP": 0, "RESOLVED": 0}
    for row in rows:
        if row.get("data_quality_status") == "DATA_GAP":
            counts["DATA_GAP"] += 1
        elif row.get("counterfactual_fill_status") in counts:
            counts[row["counterfactual_fill_status"]] += 1
    return counts


def _breakdown(rows, field):
    out = {}
    for row in rows:
        key = row.get(field) or "UNKNOWN"  # missing is labelled, never guessed
        out[key] = out.get(key, 0) + 1
    return out


def reconcile(audit, oos_start_timestamp=None):
    """Independent validation / reconciliation (ChatGPT 2026-12-29 01:01).

    Diagnostic only, extends v1 instead of a new overlapping audit: verifies
    unique event_ids (one episode = one independent event), reports status
    counts on independent events, splits development vs untouched OOS by a
    chronological cutoff (never shuffled, overlap is an error), and breaks
    results down by symbol/timeframe/regime. Acceptance needs completeness
    and clustering >= 95% and >= 30 independent resolved, else
    INSUFFICIENT_DATA with no performance conclusion. Never gate evidence.
    """
    rows = copy.deepcopy(audit["rows"])
    events, episode_signals = {}, {}
    for row in rows:
        eid = row.get("event_id")
        if eid is None:
            continue
        episode_signals[eid] = episode_signals.get(eid, 0) + 1
        if eid not in events:
            events[eid] = row
    independent = list(events.values())
    # Chronological dev/OOS split; an event may not straddle both samples.
    dev, oos, straddling = [], [], []
    if oos_start_timestamp is None:
        dev = independent
    else:
        for row in independent:
            ts = row.get("signal_timestamp")
            if ts is None:
                straddling.append(row.get("event_id"))
            elif ts < oos_start_timestamp:
                dev.append(row)
            else:
                oos.append(row)
    summary = summarize({"rows": rows})
    accepted = (summary["completeness"] >= MIN_COMPLETENESS
                and summary["clustering"] >= MIN_CLUSTERING
                and summary["independent_resolved"] >= MIN_INDEPENDENT_RESOLVED
                and not straddling)
    return {
        "signals": len(rows),
        "independent_events": len(independent),
        "multi_signal_episodes": sum(1 for n in episode_signals.values()
                                     if n > 1),
        "status_counts_independent": _status_counts(independent),
        "development_events": len(dev),
        "oos_events": len(oos),
        "oos_untouched": oos_start_timestamp is not None,
        "events_missing_timestamp": straddling,
        "by_symbol": _breakdown(independent, "symbol"),
        "by_timeframe": _breakdown(independent, "timeframe"),
        "by_regime": _breakdown(independent, "regime"),
        "completeness": summary["completeness"],
        "clustering": summary["clustering"],
        "independent_resolved": summary["independent_resolved"],
        "net_expectancy_r": summary["net_expectancy_r"] if accepted else None,
        "profit_factor": summary["profit_factor"] if accepted else None,
        "avg_win_r": summary["avg_win_r"] if accepted else None,
        "avg_loss_r": summary["avg_loss_r"] if accepted else None,
        "fill_rate": summary["fill_rate"],
        "total_cost_r": summary["total_cost_r"],
        "max_drawdown_r": summary["max_drawdown_r"] if accepted else None,
        "verdict": "OK" if accepted else "INSUFFICIENT_DATA",
        "gate_relaxation_evidence": False,
    }
