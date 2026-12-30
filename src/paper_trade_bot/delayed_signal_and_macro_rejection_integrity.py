"""Delayed-signal + macro-rejection integrity v1 (ChatGPT 2026-12-29 22:59).

DIAGNOSTIC ONLY, paper/shadow only. Two audits in one record set:
(1) delayed-signal entries (live-ticker fill long after the signal candle
closed) stay in their own research bucket -- never in the ordinary backtest
sample, win rate, expectancy or profit factor; open delayed trades are
excluded from closed-trade metrics; a missing live-ticker timestamp/source
makes the entry record incomplete (missing stays None, never zero).
(2) macro-gate rejections reproduce from point-in-time BTC/ETH compass data
frozen at signal time; missing or future data is DATA_INSUFFICIENT, a
decision that does not reproduce is GATE_DECISION_MISMATCH. Candidates from
one correlated market shock (BTC correlation +0.87..+0.91) cluster into one
independent event, never counted as independent samples, and correlation
never becomes a hard gate. QAIDA-TABDEELI: NONE -- macro gate, friction
0.20R, score 80+, choppy no-trade, volume rule and live-entry policy all
remain unchanged; no execution path exists here.
"""
import copy
import hashlib
import json

DELAYED_FIELDS = (
    "signal_id", "symbol", "direction", "signal_candle_close_time",
    "signal_generated_time", "live_ticker_timestamp", "live_ticker_source",
    "signal_price", "entry_price", "stop", "target", "entry_regime",
    "delay_reason", "status",
)
MACRO_FIELDS = (
    "signal_id", "event_id", "symbol", "signal_timestamp",
    "macro_data_timestamp", "btc_compass_status", "eth_compass_status",
    "macro_decision", "gate_config_hash", "strategy_version",
    "btc_correlation", "correlation_window", "correlation_timestamp",
)
MIN_COMPLETENESS = 0.95
MIN_CLUSTERING = 0.95
MIN_RESOLVED_FOR_ANY_CONCLUSION = 30


def _hash(record):
    payload = json.dumps(record, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _delayed_row(rec):
    record = {f: copy.deepcopy(rec.get(f)) for f in DELAYED_FIELDS}
    missing = [f for f in DELAYED_FIELDS if record.get(f) is None]
    ticker_complete = record.get("live_ticker_timestamp") is not None and \
        record.get("live_ticker_source") is not None
    drift = None
    if record.get("signal_price") is not None and \
            record.get("entry_price") is not None:
        drift = record["entry_price"] - record["signal_price"]
    is_open = str(record.get("status") or "").lower() == "open"
    row = dict(record)
    row.update({
        "bucket": "delayed_signal_research",
        "in_ordinary_backtest_bucket": False,
        "in_win_rate_expectancy_pf": False,
        "excluded_from_closed_metrics": is_open,
        "entry_record_complete": ticker_complete and not missing,
        "missing_fields": missing,
        "entry_vs_signal_price_diff": drift,
        "execution": None,
    })
    row["record_hash"] = _hash({f: record[f] for f in DELAYED_FIELDS})
    return row


def _macro_row(rec):
    record = {f: copy.deepcopy(rec.get(f)) for f in MACRO_FIELDS}
    missing = [f for f in MACRO_FIELDS if record.get(f) is None]
    future = bool(record.get("macro_data_timestamp")
                  and record.get("signal_timestamp")
                  and str(record["macro_data_timestamp"])
                  > str(record["signal_timestamp"]))
    btc, eth = record.get("btc_compass_status"), record.get("eth_compass_status")
    if future or btc is None or eth is None or \
            record.get("macro_decision") is None:
        status = "DATA_INSUFFICIENT"
    else:
        passed = str(btc).lower() in ("pass", "bullish", "ok") and \
            str(eth).lower() in ("pass", "bullish", "ok")
        replayed = "PASS" if passed else "REJECTED"
        status = "REPRODUCED" if replayed == record["macro_decision"] \
            else "GATE_DECISION_MISMATCH"
    row = dict(record)
    row.update({
        "replay_status": status,
        "future_macro_data_excluded": future,
        "missing_fields": missing,
        "quarantined": status == "GATE_DECISION_MISMATCH",
        "correlation_is_hard_gate": False,
        "execution": None,
    })
    row["record_hash"] = _hash({f: record[f] for f in MACRO_FIELDS})
    return row


def delayed_signal_and_macro_rejection_integrity(delayed_entries,
                                                 macro_candidates):
    """Immutable diagnostic rows + verdict; input read-only, no execution."""
    delayed = [_delayed_row(r) for r in copy.deepcopy(list(delayed_entries))]
    seen, macro, duplicates = set(), [], 0
    for rec in copy.deepcopy(list(macro_candidates)):
        sid = rec.get("signal_id")
        if sid is not None and sid in seen:
            duplicates += 1
            continue
        if sid is not None:
            seen.add(sid)
        macro.append(_macro_row(rec))
    events = {r["event_id"] for r in macro if r.get("event_id") is not None}
    total_fields = len(DELAYED_FIELDS) * len(delayed) + \
        len(MACRO_FIELDS) * len(macro)
    missing_fields = sum(len(r["missing_fields"]) for r in delayed + macro)
    completeness = (1.0 - missing_fields / total_fields) if total_fields \
        else None
    clustered = sum(1 for r in macro if r.get("event_id") is not None)
    clustering = (clustered / len(macro)) if macro else None
    resolved = sum(1 for r in macro if r["replay_status"] == "REPRODUCED")
    verdict = "INSUFFICIENT_DATA"
    if completeness is not None and completeness >= MIN_COMPLETENESS and \
            clustering is not None and clustering >= MIN_CLUSTERING and \
            resolved >= MIN_RESOLVED_FOR_ANY_CONCLUSION:
        verdict = "DIAGNOSTIC_ONLY_NO_GATE_CHANGE"
    return {
        "delayed_entries": delayed,
        "macro_candidates": macro,
        "duplicate_signal_ids_skipped": duplicates,
        "independent_events": len(events),
        "data_completeness": completeness,
        "event_clustering_accuracy": clustering,
        "verdict": verdict,
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
        "execution": None,
    }
