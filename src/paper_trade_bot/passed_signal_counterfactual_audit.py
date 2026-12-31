"""Passed-signal counterfactual audit (paper/shadow only, no execution).

ChatGPT suggestion 2026-12-27 02:56 PKT: gates-pass signals (PIEVERSE,
QONE) stay counterfactual-only. This diagnostic keeps an immutable record
per passed signal, clusters repeated same symbol/direction signals into one
event, and resolves 1H/4H/24H hypothetical outcomes only from complete
post-signal candles. Missing candle/cost data is DATA_GAP (never zero),
no hypothetical fill is NO_FILL, an incomplete horizon is PENDING, and a
hypothetical outcome never touches any actual ledger. No gate/rule changes.
"""
import copy
from datetime import datetime, timedelta, timezone

HORIZONS_HOURS = {"1h": 1, "4h": 4, "24h": 24}
COST_FIELDS = ("spread_r", "slippage_r", "fee_r", "funding_r")
MIN_INDEPENDENT_EVENTS = 50
AUDIT_PIPELINE_VERSION = "passed-signal-audit-v2"
ACCEPTANCE_TIERS = {"initial": 50, "stronger": 100, "robust_min": 200, "robust_max": 300}
OBSERVATION_WEEKS = {"minimum": 8, "review": 12}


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


def passed_signal_record(signal):
    """Immutable diagnostic record for one gates-pass signal."""
    s = copy.deepcopy(signal)
    costs = {f: s.get(f) for f in COST_FIELDS}
    return {
        "signal_id": s.get("signal_id"),
        "event_id": s.get("event_id"),
        "symbol": s.get("symbol"),
        "direction": s.get("direction", "long"),
        "timestamp": s.get("timestamp"),
        "score": s.get("score"),
        "raw_score": s.get("raw_score", s.get("score")),
        "effective_score": s.get("effective_score", s.get("score")),
        "signal_timestamp": s.get("timestamp"),
        "scout_volume_ratio": s.get("scout_volume_ratio", s.get("volume_ratio")),
        "fill_status": s.get("fill_status", "PENDING"),
        "friction_r": s.get("friction_r"),
        "volume_ratio": s.get("volume_ratio"),
        "gate_config_version": s.get("gate_config_version"),
        "cost_model_version": s.get("cost_model_version"),
        "cost_components_r": costs,
        "gate_result": "PASSED",
        "execution": "NONE",
        "execution_performed": False,
        "rule_changed": False,
        "counterfactual_status": "PENDING",
        "horizons": {h: "PENDING" for h in HORIZONS_HOURS},
        "net_r": {h: None for h in HORIZONS_HOURS},
    }


def _cluster_events(records):
    """Same symbol/direction within 24h of the event start = one event."""
    events = []  # (symbol, direction, start_dt, event_id)
    for rec in records:
        ts = _parse_ts(rec["timestamp"])
        assigned = rec.get("event_id")
        if assigned is None and ts is not None:
            for symbol, direction, start, event_id in events:
                if (symbol == rec["symbol"] and direction == rec["direction"]
                        and start <= ts < start + timedelta(hours=24)):
                    assigned = event_id
                    break
        if assigned is None:
            assigned = "evt-%s-%s" % (rec["symbol"], rec["signal_id"])
        rec["event_id"] = assigned
        if ts is not None and all(e[3] != assigned for e in events):
            events.append((rec["symbol"], rec["direction"], ts, assigned))
    return records


def resolve_record(record, candles, now=None):
    """Resolve horizons from post-signal candles; idempotent, pure.

    candles: list of dicts with timestamp + close (+ optional fill flag).
    Pre-signal candles are excluded. A candle touch is not a fill: a
    hypothetical fill needs fill_price on the signal record input.
    """
    rec = copy.deepcopy(record)
    if rec["counterfactual_status"] in ("RESOLVED", "NO_FILL"):
        return rec  # idempotent: duplicate resolver run changes nothing
    sig_ts = _parse_ts(rec["timestamp"])
    if sig_ts is None:
        rec["counterfactual_status"] = "DATA_GAP"
        return rec
    if rec.get("fill_price") is None and not rec.get("hypothetical_fill"):
        # Caller may pass fill via record copy; absence stays explicit.
        if record.get("fill_status") == "NO_FILL":
            rec["counterfactual_status"] = "NO_FILL"
            rec["horizons"] = {h: "NO_FILL" for h in HORIZONS_HOURS}
            return rec
    post = []
    for c in candles or []:
        cts = _parse_ts(c.get("timestamp"))
        if cts is None or cts <= sig_ts:
            continue  # pre-signal / unparseable candle excluded
        post.append((cts, c))
    post.sort(key=lambda x: x[0])
    costs = rec["cost_components_r"]
    cost_gap = any(v is None for v in costs.values())
    entry = rec.get("fill_price") or rec.get("entry_price")
    risk = rec.get("risk_price")
    now_dt = _parse_ts(now) or (post[-1][0] if post else sig_ts)
    all_done = True
    for horizon, hours in HORIZONS_HOURS.items():
        due = sig_ts + timedelta(hours=hours)
        if now_dt < due:
            rec["horizons"][horizon] = "PENDING"
            all_done = False
            continue
        window = [c for cts, c in post if cts <= due]
        if not window or entry is None or not risk:
            rec["horizons"][horizon] = "DATA_GAP"
            all_done = False
            continue
        if cost_gap:
            rec["horizons"][horizon] = "DATA_GAP"
            all_done = False
            continue
        close = window[-1].get("close")
        if close is None:
            rec["horizons"][horizon] = "DATA_GAP"
            all_done = False
            continue
        sign = 1 if rec["direction"] != "short" else -1
        gross_r = sign * (close - entry) / risk
        rec["net_r"][horizon] = round(gross_r - sum(costs.values()), 10)
        rec["horizons"][horizon] = "RESOLVED"
    if all(v == "RESOLVED" for v in rec["horizons"].values()):
        rec["counterfactual_status"] = "RESOLVED"
    elif any(v == "DATA_GAP" for v in rec["horizons"].values()) and all_done is False and now_dt >= sig_ts + timedelta(hours=24):
        rec["counterfactual_status"] = "DATA_GAP"
    else:
        rec["counterfactual_status"] = "PENDING"
    rec["execution_performed"] = False
    return rec


def passed_signal_counterfactual_audit(signals):
    """Batch audit: dedupe signal_id, cluster events, verdict.

    Fewer than 50 independent resolved events is INSUFFICIENT_DATA;
    no gate conclusion may be drawn from it.
    """
    seen = set()
    records = []
    for sig in signals:
        sid = sig.get("signal_id")
        if sid is not None:
            if sid in seen:
                continue
            seen.add(sid)
        rec = passed_signal_record(sig)
        for key in ("fill_price", "entry_price", "risk_price", "fill_status"):
            if sig.get(key) is not None:
                rec[key] = sig[key]
        records.append(rec)
    records = _cluster_events(records)
    total = len(records)
    complete = sum(1 for r in records if all(
        r[k] is not None for k in
        ("signal_id", "event_id", "symbol", "timestamp", "score",
         "friction_r", "volume_ratio", "gate_config_version",
         "cost_model_version")))
    completeness_pct = round(100.0 * complete / total, 2) if total else None
    events = {r["event_id"] for r in records if r["event_id"] is not None}
    resolved_events = {
        r["event_id"] for r in records
        if r["counterfactual_status"] == "RESOLVED"}
    verdict = ("INSUFFICIENT_DATA"
               if len(resolved_events) < MIN_INDEPENDENT_EVENTS
               or (completeness_pct is not None and completeness_pct < 95)
               else "REVIEWABLE")
    return {
        "audit_pipeline_version": AUDIT_PIPELINE_VERSION,
        "acceptance_tiers": dict(ACCEPTANCE_TIERS),
        "observation_weeks": dict(OBSERVATION_WEEKS),
        "records": records,
        "record_count": total,
        "independent_event_count": len(events) if events else None,
        "resolved_independent_events": len(resolved_events),
        "completeness_pct": completeness_pct,
        "verdict": verdict,
        "execution_performed": False,
        "rule_changed": False,
        "ledger_touched": False,
    }


def cost_reconciliation(records):
    """P1 (ChatGPT 2026-12-27 06:56): har record ke cost components alag
    verify karo; ghayb cost DATA_GAP hai, zero kabhi nahi. DOSUSDT jaisay
    naye passed signal bhi isi pipeline mein aatay hain."""
    rows = []
    for rec in records or []:
        costs = rec.get("cost_components_r") or {}
        missing = [f for f in COST_FIELDS if costs.get(f) is None]
        rows.append({
            "signal_id": rec.get("signal_id"),
            "symbol": rec.get("symbol"),
            "event_id": rec.get("event_id"),
            "cost_components_r": {f: costs.get(f) for f in COST_FIELDS},
            "missing_cost_fields": missing,
            "total_cost_r": (None if missing else
                             round(sum(costs[f] for f in COST_FIELDS), 10)),
            "status": "DATA_GAP" if missing else "RECONCILED",
        })
    total = len(rows)
    reconciled = sum(1 for r in rows if r["status"] == "RECONCILED")
    return {"rows": rows, "record_count": total,
            "reconciled_count": reconciled,
            "completeness_pct": (round(100.0 * reconciled / total, 2)
                                 if total else None),
            "missing_cost_assumed_zero": False,
            "execution_performed": False, "rule_changed": False}


def out_of_sample_report(records, horizon="24h"):
    """P3: resolved independent events par net expectancy/PF/avg win-loss R/
    max DD/fill-no-fill rate. 30 se kam resolved = INSUFFICIENT_DATA."""
    seen_events = set()
    net_rs = []
    fill = no_fill = 0
    for rec in records or []:
        eid = rec.get("event_id")
        if eid is not None:
            if eid in seen_events:
                continue
            seen_events.add(eid)
        status = (rec.get("horizons") or {}).get(horizon)
        if status == "NO_FILL":
            no_fill += 1
            continue
        value = (rec.get("net_r") or {}).get(horizon)
        if status == "RESOLVED" and value is not None:
            fill += 1
            net_rs.append(float(value))
    wins = [r for r in net_rs if r > 0]
    losses = [r for r in net_rs if r <= 0]
    equity = peak = max_dd = 0.0
    for r in net_rs:
        equity += r
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    resolved = len(net_rs)
    return {
        "horizon": horizon,
        "resolved_independent_events": resolved,
        "net_expectancy_r": (round(sum(net_rs) / resolved, 10)
                             if resolved else None),
        "profit_factor": (round(sum(wins) / abs(sum(losses)), 10)
                          if wins and losses and sum(losses) != 0 else None),
        "avg_win_r": round(sum(wins) / len(wins), 10) if wins else None,
        "avg_loss_r": round(sum(losses) / len(losses), 10) if losses else None,
        "max_drawdown_r": round(max_dd, 10),
        "fill_count": fill, "no_fill_count": no_fill,
        "fill_rate_pct": (round(100.0 * fill / (fill + no_fill), 2)
                          if (fill + no_fill) else None),
        "verdict": ("INSUFFICIENT_DATA" if resolved < 30 else "REVIEWABLE"),
        "execution_performed": False, "rule_changed": False,
        "ledger_touched": False,
    }


# --- ChatGPT 2026-12-27 08:56: tamam 80+ effective signals (pass+rejected) ---
GAP_REASONS = ("GAP_NO_CANDLE_DATA", "GAP_INSUFFICIENT_HISTORY",
               "GAP_TIMESTAMP_MISMATCH", "GAP_INCOMPLETE_CANDLE",
               "GAP_API_FAILURE", "GAP_RATE_LIMIT", "GAP_SYMBOL_MAPPING",
               "GAP_INVALID_OHLCV", "GAP_HORIZON_NOT_COMPLETE")
RESOLVER_STATUSES = ("PENDING", "RETRY_PENDING", "RESOLVED", "NO_FILL",
                     "DATA_GAP", "INVALID")
_FRICTION_FIELDS = ("spread_r", "slippage_r", "fee_r", "other_cost_r")


def effective_signal_record(signal, now=None):
    """Ek 80+ effective signal ka record (pass ya rejected), execution NONE.

    total_friction_r sirf tamam components honay par; ghayb component par
    None (zero kabhi nahi). Future timestamp INVALID/quarantine.
    Limit touch fill ka saboot nahi: fill sirf verified fill_price par.
    """
    s = copy.deepcopy(signal or {})
    costs = {f: s.get(f) for f in _FRICTION_FIELDS}
    missing_cost = [f for f, v in costs.items() if v is None]
    sig_ts = _parse_ts(s.get("signal_ts") or s.get("timestamp"))
    now_dt = _parse_ts(now)
    invalid = sig_ts is None or (now_dt is not None and sig_ts > now_dt)
    fill_status = s.get("fill_status", "PENDING")
    if fill_status == "FILLED" and s.get("hypothetical_fill_price") is None:
        fill_status = "PENDING"  # touch/claim baghair verified price fill nahi
    passed = s.get("gate_result") == "PASSED" or bool(s.get("passed"))
    return {
        "signal_id": s.get("signal_id"), "event_id": s.get("event_id"),
        "experiment_id": s.get("experiment_id"), "symbol": s.get("symbol"),
        "direction": s.get("direction", "long"),
        "signal_ts": s.get("signal_ts") or s.get("timestamp"),
        "candle_close_ts": s.get("candle_close_ts"),
        "source_data_ts": s.get("source_data_ts"),
        "horizon_end_ts": s.get("horizon_end_ts"),
        "score": s.get("score"), "score_bucket": s.get("score_bucket"),
        "regime": s.get("regime"), "strategy_version": s.get("strategy_version"),
        "checklist_version": s.get("checklist_version"),
        "gate_config_hash": s.get("gate_config_hash"),
        "passed_gates": list(s.get("passed_gates") or []),
        "failed_gates": list(s.get("failed_gates") or []),
        "primary_rejection_reason": (None if passed else
                                     s.get("primary_rejection_reason")),
        "gate_result": "PASSED" if passed else "REJECTED",
        **costs,
        "total_friction_r": (None if missing_cost else
                             round(sum(costs.values()), 10)),
        "missing_cost_fields": missing_cost,
        "scout_volume_ratio": s.get("scout_volume_ratio"),
        "scout_volume_status": s.get("scout_volume_status"),
        "fill_status": fill_status,
        "hypothetical_fill_ts": s.get("hypothetical_fill_ts"),
        "hypothetical_fill_price": s.get("hypothetical_fill_price"),
        "no_fill_reason": s.get("no_fill_reason"),
        "resolver_status": "INVALID" if invalid else "PENDING",
        "resolver_version": "effective-80plus-audit-v1",
        "horizons": {h: ("INVALID" if invalid else "PENDING")
                     for h in HORIZONS_HOURS},
        "gross_r": {h: None for h in HORIZONS_HOURS},
        "net_r": {h: None for h in HORIZONS_HOURS},
        "data_gap_reason": ("GAP_TIMESTAMP_MISMATCH" if invalid else None),
        "execution": "NONE", "execution_performed": False,
        "rule_changed": False, "ledger_touched": False,
    }


def resolve_effective_record(record, candles, now=None, api_error=None):
    """Horizon-wise resolution; pure/idempotent, asal ledger kabhi nahi.

    api_error='rate_limit'|'api_failure' -> RETRY_PENDING (permanent nahi).
    Horizon complete na ho -> PENDING + GAP_HORIZON_NOT_COMPLETE.
    Candle ghayb -> DATA_GAP; invalid OHLCV -> INVALID; NO_FILL alag.
    Ghayb cost par net_r None rehta hai.
    """
    rec = copy.deepcopy(record)
    if rec["resolver_status"] in ("RESOLVED", "NO_FILL", "INVALID"):
        return rec
    if rec.get("fill_status") == "NO_FILL":
        rec["resolver_status"] = "NO_FILL"
        rec["horizons"] = {h: "NO_FILL" for h in HORIZONS_HOURS}
        return rec
    if api_error:
        rec["resolver_status"] = "RETRY_PENDING"
        rec["data_gap_reason"] = ("GAP_RATE_LIMIT" if api_error == "rate_limit"
                                  else "GAP_API_FAILURE")
        return rec
    sig_ts = _parse_ts(rec.get("signal_ts"))
    if sig_ts is None:
        rec["resolver_status"] = "INVALID"
        rec["data_gap_reason"] = "GAP_TIMESTAMP_MISMATCH"
        return rec
    post = []
    for c in candles or []:
        cts = _parse_ts(c.get("timestamp"))
        if cts is None or cts <= sig_ts:
            continue
        if c.get("complete") is False:
            continue  # incomplete candle ignore, horizon PENDING
        o, h, l, cl = (c.get("open"), c.get("high"), c.get("low"),
                       c.get("close"))
        if None not in (o, h, l, cl) and (h < max(o, cl) or l > min(o, cl)
                                          or h < l):
            rec["resolver_status"] = "INVALID"
            rec["data_gap_reason"] = "GAP_INVALID_OHLCV"
            return rec
        post.append((cts, c))
    post.sort(key=lambda x: x[0])
    now_dt = _parse_ts(now) or (post[-1][0] if post else sig_ts)
    entry, risk = rec.get("hypothetical_fill_price"), rec.get("risk_price")
    for horizon, hours in HORIZONS_HOURS.items():
        if rec["horizons"][horizon] == "RESOLVED":
            continue
        due = sig_ts + timedelta(hours=hours)
        if now_dt < due:
            rec["horizons"][horizon] = "PENDING"
            rec["data_gap_reason"] = "GAP_HORIZON_NOT_COMPLETE"
            continue
        window = [c for cts, c in post if cts <= due]
        if not window or entry is None or not risk:
            rec["horizons"][horizon] = "DATA_GAP"
            rec["data_gap_reason"] = "GAP_NO_CANDLE_DATA"
            continue
        close = window[-1].get("close")
        if close is None:
            rec["horizons"][horizon] = "DATA_GAP"
            rec["data_gap_reason"] = "GAP_NO_CANDLE_DATA"
            continue
        sign = 1 if rec["direction"] != "short" else -1
        gross = sign * (close - entry) / risk
        rec["gross_r"][horizon] = round(gross, 10)
        rec["net_r"][horizon] = (None if rec["total_friction_r"] is None
                                 else round(gross - rec["total_friction_r"], 10))
        rec["horizons"][horizon] = "RESOLVED"
    statuses = set(rec["horizons"].values())
    if statuses == {"RESOLVED"}:
        rec["resolver_status"] = "RESOLVED"
        rec["data_gap_reason"] = None
    elif "DATA_GAP" in statuses and now_dt >= sig_ts + timedelta(hours=24):
        rec["resolver_status"] = "DATA_GAP"
    else:
        rec["resolver_status"] = "PENDING"
    rec["ledger_touched"] = False
    return rec


def effective_80plus_audit(signals, now=None):
    """Pass+rejected 80+ batch: dedupe, event clustering, completeness.

    Har signal ka explicit status; silent missing koi nahi. 50 se kam
    independent resolved events ya completeness <95% = INSUFFICIENT_DATA.
    """
    seen, records = set(), []
    for sig in signals or []:
        sid = sig.get("signal_id")
        if sid is not None:
            if sid in seen:
                continue
            seen.add(sid)
        rec = effective_signal_record(sig, now=now)
        if sig.get("risk_price") is not None:
            rec["risk_price"] = sig["risk_price"]
        records.append(rec)
    # clustering: same symbol/direction, 24h overlapping = ek event
    events = []
    for rec in records:
        ts = _parse_ts(rec["signal_ts"])
        assigned = rec.get("event_id")
        if assigned is None and ts is not None:
            for symbol, direction, start, event_id in events:
                if (symbol == rec["symbol"] and direction == rec["direction"]
                        and start <= ts < start + timedelta(hours=24)):
                    assigned = event_id
                    break
        if assigned is None:
            assigned = "evt-%s-%s" % (rec["symbol"], rec["signal_id"])
        rec["event_id"] = assigned
        if ts is not None and all(e[3] != assigned for e in events):
            events.append((rec["symbol"], rec["direction"], ts, assigned))
    total = len(records)
    required = ("signal_id", "event_id", "symbol", "signal_ts", "score",
                "gate_config_hash", "scout_volume_ratio")
    complete = sum(1 for r in records
                   if all(r[k] is not None for k in required)
                   and r["total_friction_r"] is not None)
    completeness = round(100.0 * complete / total, 2) if total else None
    resolved_events = {r["event_id"] for r in records
                       if r["resolver_status"] == "RESOLVED"}
    verdict = ("INSUFFICIENT_DATA"
               if len(resolved_events) < ACCEPTANCE_TIERS["initial"]
               or (completeness is not None and completeness < 95)
               else "REVIEWABLE")
    return {
        "audit_version": "effective-80plus-audit-v1",
        "records": records, "record_count": total,
        "passed_count": sum(r["gate_result"] == "PASSED" for r in records),
        "rejected_count": sum(r["gate_result"] == "REJECTED" for r in records),
        "independent_event_count": len({r["event_id"] for r in records}),
        "resolved_independent_events": len(resolved_events),
        "missing_cost_count": sum(bool(r["missing_cost_fields"])
                                  for r in records),
        "no_fill_count": sum(r["resolver_status"] == "NO_FILL"
                             for r in records),
        "completeness_pct": completeness,
        "acceptance_tiers": dict(ACCEPTANCE_TIERS),
        "observation_weeks": dict(OBSERVATION_WEEKS),
        "verdict": verdict, "execution_performed": False,
        "rule_changed": False, "ledger_touched": False,
    }


def dry_run_pass_counterfactual_integrity_audit_v2(signals, now=None,
                                                  expected_config_hash=None):
    """ChatGPT CEO 2026-12-31 diagnostic: dry-run pass sirf counterfactual.

    Pure function hai: execution/ledger mutation kabhi nahi. Incomplete ya
    future candle INVALID, ghayb candle DATA_GAP, adhoora horizon PENDING,
    NO_FILL par P&L None, unverified fill FILL_UNVERIFIED. Duplicate
    signal_id ek baar, same symbol/direction 24h episode ek independent
    event, multiple failed gates ek signal. Config mismatch par warning,
    faisla tabdeel nahi. Completeness/clustering <95% ya resolved
    independent events kam hon to INSUFFICIENT_DATA.
    """
    seen, records, warnings = set(), [], []
    for sig in signals or []:
        sid = sig.get("signal_id")
        if sid is not None:
            if sid in seen:
                continue
            seen.add(sid)
        rec = effective_signal_record(sig, now=now)
        rec["dry_run_only"] = True
        rec["execution_performed"] = False
        if (expected_config_hash is not None
                and rec.get("gate_config_hash") is not None
                and rec["gate_config_hash"] != expected_config_hash):
            rec["config_warning"] = "CONFIG_MISMATCH"
            warnings.append("CONFIG_MISMATCH:%s" % sid)
        else:
            rec["config_warning"] = None
        if sig.get("candle_complete") is False or sig.get("future_candle"):
            rec["resolver_status"] = "INVALID"
            rec["net_r"] = None
        elif sig.get("candles_missing"):
            rec["resolver_status"] = "DATA_GAP"
            rec["net_r"] = None
        elif sig.get("fill_status") == "NO_FILL":
            rec["resolver_status"] = "NO_FILL"
            rec["net_r"] = None
        elif sig.get("fill_verified") is False and sig.get("filled"):
            rec["resolver_status"] = "FILL_UNVERIFIED"
            rec["net_r"] = None
        elif sig.get("horizons_complete") is False:
            rec["resolver_status"] = "PENDING"
            rec["net_r"] = None
        records.append(rec)
    events = []
    for rec in records:
        ts = _parse_ts(rec["signal_ts"])
        assigned = rec.get("event_id")
        if assigned is None and ts is not None:
            for symbol, direction, start, event_id in events:
                if (symbol == rec["symbol"] and direction == rec["direction"]
                        and start <= ts < start + timedelta(hours=24)):
                    assigned = event_id
                    break
        if assigned is None:
            assigned = "evt-%s-%s" % (rec["symbol"], rec["signal_id"])
        rec["event_id"] = assigned
        if ts is not None and all(e[3] != assigned for e in events):
            events.append((rec["symbol"], rec["direction"], ts, assigned))
    total = len(records)
    required = ("signal_id", "event_id", "symbol", "signal_ts", "score",
                "gate_config_hash", "scout_volume_ratio")
    complete = sum(1 for r in records
                   if all(r[k] is not None for k in required)
                   and r["total_friction_r"] is not None)
    completeness = round(100.0 * complete / total, 2) if total else None
    resolved_events = {r["event_id"] for r in records
                       if r["resolver_status"] == "RESOLVED"}
    verdict = ("INSUFFICIENT_DATA"
               if len(resolved_events) < ACCEPTANCE_TIERS["initial"]
               or (completeness is not None and completeness < 95)
               else "REVIEWABLE")
    return {
        "audit_version": "dry-run-pass-counterfactual-integrity-audit-v2",
        "records": records, "record_count": total,
        "independent_event_count": len({r["event_id"] for r in records}),
        "resolved_independent_events": len(resolved_events),
        "completeness_pct": completeness, "warnings": warnings,
        "verdict": verdict, "execution_performed": False,
        "rule_changed": False, "ledger_touched": False,
    }
