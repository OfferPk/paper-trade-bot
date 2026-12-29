"""Entry-price integrity audit v1 (diagnostic only, farzi paisa).

ChatGPT suggestion 2026-12-29 05:01 PKT: audit whether the signal
reference price (last closed 1H candle close) is recorded correctly
and how far it sits from a live observation price. This module never
changes the entry-price selection rule, any gate, or any ledger; a
live observation is never silently interchanged with the historical
candle close, and a missing price is DATA_GAP, never zero.
"""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timedelta

REQUIRED_FIELDS = (
    "signal_id", "event_id", "signal_timestamp", "candle_close_timestamp",
    "candle_interval", "signal_reference_price", "last_closed_candle_close",
    "live_observation_price", "price_source", "source_timestamp",
    "price_difference_pct", "gate_config_version", "decision_price_type",
    "data_quality_status",
)

_INTERVAL = {"1m": 1, "3m": 3, "5m": 5, "15m": 15, "30m": 30,
             "60m": 60, "1h": 60, "4h": 240, "1d": 1440}
_STALE_AFTER = timedelta(minutes=5)


def _parse(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def _num(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def audit_record(raw):
    """Return one immutable audit record; input is never mutated."""
    src = copy.deepcopy(raw) if isinstance(raw, dict) else {}
    rec = {field: src.get(field) for field in REQUIRED_FIELDS}
    issues = []

    signal_ts = _parse(rec["signal_timestamp"])
    candle_ts = _parse(rec["candle_close_timestamp"])
    source_ts = _parse(rec["source_timestamp"])
    reference = _num(rec["signal_reference_price"])
    candle_close = _num(rec["last_closed_candle_close"])
    live = _num(rec["live_observation_price"])

    if reference is None or candle_close is None:
        issues.append("missing_price")
    if signal_ts is None or candle_ts is None:
        issues.append("missing_timestamp")
    else:
        minutes = _INTERVAL.get(str(rec["candle_interval"]).lower())
        if minutes is None:
            issues.append("unknown_candle_interval")
        elif candle_ts > signal_ts:
            # Candle had not closed at signal time: incomplete/future.
            issues.append("incomplete_candle_reference")
        elif signal_ts - candle_ts >= timedelta(minutes=minutes):
            issues.append("stale_candle_reference")
    if source_ts is not None and signal_ts is not None and source_ts > signal_ts:
        issues.append("future_source_timestamp")
    if (reference is not None and candle_close is not None
            and abs(reference - candle_close) > 1e-12):
        issues.append("reference_price_mismatch")
    if (rec["decision_price_type"] == "live_observation"
            or (live is not None and reference is not None
                and candle_close is not None
                and abs(reference - live) <= 1e-12
                and abs(reference - candle_close) > 1e-12)):
        issues.append("live_price_interchanged")
    stale_live = bool(
        live is not None and source_ts is not None and signal_ts is not None
        and abs(source_ts - signal_ts) > _STALE_AFTER)
    if stale_live:
        issues.append("stale_live_observation")

    if reference is not None and live is not None and reference != 0:
        rec["price_difference_pct"] = (live - reference) / reference * 100.0
    else:
        rec["price_difference_pct"] = None

    if "missing_price" in issues or "missing_timestamp" in issues:
        status = "DATA_GAP"
    elif issues:
        status = "INVALID"
    else:
        status = "OK"
    rec["data_quality_status"] = status
    rec["issues"] = sorted(set(issues))
    rec["record_hash"] = hashlib.sha256(
        json.dumps(rec, sort_keys=True, default=str).encode()).hexdigest()
    return rec


def entry_price_integrity_audit(records):
    """Audit a batch; duplicate signal_id counted once, ledger untouched."""
    seen = {}
    duplicates = 0
    for raw in records or []:
        rec = audit_record(raw)
        key = rec["signal_id"]
        if key is not None and key in seen:
            duplicates += 1
            continue
        seen[key if key is not None else rec["record_hash"]] = rec
    audited = list(seen.values())
    diffs = [r["price_difference_pct"] for r in audited
             if r["price_difference_pct"] is not None
             and r["data_quality_status"] == "OK"]
    events = {r["event_id"] for r in audited if r["event_id"] is not None}
    return {
        "version": "entry_price_integrity_audit_v1",
        "records": audited,
        "summary": {
            "records": len(audited),
            "duplicate_signal_ids_skipped": duplicates,
            "independent_events": len(events),
            "ok": sum(1 for r in audited if r["data_quality_status"] == "OK"),
            "data_gap": sum(1 for r in audited
                            if r["data_quality_status"] == "DATA_GAP"),
            "invalid": sum(1 for r in audited
                           if r["data_quality_status"] == "INVALID"),
            "price_source_mismatch": sum(
                1 for r in audited if "reference_price_mismatch" in r["issues"]
                or "live_price_interchanged" in r["issues"]),
            "timestamp_mismatch": sum(
                1 for r in audited if "future_source_timestamp" in r["issues"]
                or "incomplete_candle_reference" in r["issues"]),
            "stale_live_observations": sum(
                1 for r in audited if "stale_live_observation" in r["issues"]),
            "event_difference_pct": {
                "count": len(diffs),
                "mean": sum(diffs) / len(diffs) if diffs else None,
                "min": min(diffs) if diffs else None,
                "max": max(diffs) if diffs else None,
            },
        },
        "gate_change_allowed": False,
        "verdict": "DATA_QUALITY_ONLY",
    }
