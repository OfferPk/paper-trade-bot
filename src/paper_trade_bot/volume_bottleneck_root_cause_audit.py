"""Volume bottleneck root-cause audit (ChatGPT 2026-12-28 21:01).

DIAGNOSTIC ONLY, paper/shadow only. volume>=3 (cohort) and scout-volume 2x
(dream) are separate metrics, never merged into one rejection. No gate,
ledger, balance or threshold change; a positive result is not evidence for
gate relaxation. Missing/stale data stays None (DATA_GAP, never zero),
records are immutable snapshots (future candles never rewrite a decision),
and overlapping events cluster to one independent event.
QAIDA-TABDEELI: NONE -- every gate remains unchanged.
"""
import copy
import hashlib
import json
from collections import Counter

METRICS = ("cohort_volume_ge_3", "scout_volume_2x")
THRESHOLDS = {"cohort_volume_ge_3": 3.0, "scout_volume_2x": 2.0}
RATIO_BANDS = (("<0.5", 0.0, 0.5), ("0.5-<1.0", 0.5, 1.0),
               ("1.0-<1.5", 1.0, 1.5), ("1.5-<2.0", 1.5, 2.0),
               ("2.0-<3.0", 2.0, 3.0), ("3.0+", 3.0, None))
MIN_COMPLETENESS = 0.95
MIN_CLUSTERING = 0.95
REQUIRED_FIELDS = ("signal_id", "event_id", "symbol", "metric",
                   "signal_timestamp", "source_timestamp",
                   "candle_interval", "signal_volume", "baseline_volume",
                   "regime")


def _hash(record):
    payload = json.dumps(record, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _band(ratio):
    if ratio is None:
        return None
    for name, lo, hi in RATIO_BANDS:
        if ratio >= lo and (hi is None or ratio < hi):
            return name
    return None


def audit_records(candidates):
    """Immutable diagnostic rows; input is read-only, duplicates counted once."""
    rows = copy.deepcopy(list(candidates))
    seen, out, duplicates = set(), [], 0
    for rec in rows:
        sid = rec.get("signal_id")
        if sid is not None and sid in seen:
            duplicates += 1
            continue
        if sid is not None:
            seen.add(sid)
        errors = []
        missing = [f for f in REQUIRED_FIELDS if rec.get(f) is None]
        if missing:
            errors.append("MISSING_FIELD")
        metric = rec.get("metric")
        if metric is not None and metric not in METRICS:
            errors.append("UNKNOWN_METRIC")
        sig_vol, base_vol = rec.get("signal_volume"), rec.get("baseline_volume")
        ratio = None
        if sig_vol is not None and base_vol is not None:
            if base_vol == 0:
                errors.append("ZERO_BASELINE_VOLUME")
            elif sig_vol == 0:
                errors.append("ZERO_SIGNAL_VOLUME")
                ratio = 0.0
            else:
                ratio = sig_vol / base_vol
                stated = rec.get("volume_ratio")
                if stated is not None and abs(stated - ratio) > 1e-6:
                    errors.append("BASELINE_CALCULATION_MISMATCH")
        if rec.get("candle_complete") is False:
            errors.append("INCOMPLETE_CANDLE")
        if rec.get("missing_candles"):
            errors.append("MISSING_CANDLES")
        sig_ts, src_ts = rec.get("signal_timestamp"), rec.get("source_timestamp")
        if sig_ts is not None and src_ts is not None and src_ts > sig_ts:
            errors.append("TIMESTAMP_MISMATCH_FUTURE_SOURCE")
        if rec.get("stale"):
            errors.append("STALE_DATA")
        if rec.get("symbol_mapped") is False:
            errors.append("SYMBOL_MAPPING_UNVERIFIED")
        threshold = THRESHOLDS.get(metric)
        record = {f: copy.deepcopy(rec.get(f)) for f in REQUIRED_FIELDS}
        record.update({
            "volume_ratio": ratio,
            "ratio_band": _band(ratio),
            "threshold": threshold,
            "rejected_by_this_metric": (
                None if ratio is None or threshold is None
                else ratio < threshold),
            "missing_fields": missing,
            "data_quality_errors": sorted(set(errors)),
            "status": "DATA_GAP" if errors else "OBSERVED",
        })
        record["record_hash"] = _hash(record)
        out.append(record)
    return {"records": out, "duplicate_signal_ids": duplicates}


def summarise(candidates):
    """Per-metric rejection counts, distribution and data-quality verdict."""
    built = audit_records(candidates)
    records = built["records"]
    total = len(records)
    complete = sum(1 for r in records if not r["data_quality_errors"])
    completeness = (complete / total) if total else None
    events = {r["event_id"] for r in records if r["event_id"] is not None}
    clustered = sum(1 for r in records if r["event_id"] is not None)
    clustering = (clustered / total) if total else None
    per_metric = {}
    for metric in METRICS:
        rows = [r for r in records if r["metric"] == metric]
        per_metric[metric] = {
            "records": len(rows),
            "rejected": sum(1 for r in rows
                            if r["rejected_by_this_metric"] is True),
            "passed": sum(1 for r in rows
                          if r["rejected_by_this_metric"] is False),
            "unknown": sum(1 for r in rows
                           if r["rejected_by_this_metric"] is None),
            "independent_events": len({r["event_id"] for r in rows
                                       if r["event_id"] is not None}),
            "ratio_bands": dict(Counter(r["ratio_band"] for r in rows
                                        if r["ratio_band"] is not None)),
            "by_regime": dict(Counter(r["regime"] for r in rows
                                      if r["regime"] is not None)),
            "by_symbol": dict(Counter(r["symbol"] for r in rows
                                      if r["symbol"] is not None)),
        }
    error_counts = Counter(e for r in records
                           for e in r["data_quality_errors"])
    enough = (completeness is not None and completeness >= MIN_COMPLETENESS
              and clustering is not None and clustering >= MIN_CLUSTERING)
    return {
        "records": records,
        "duplicate_signal_ids": built["duplicate_signal_ids"],
        "total_records": total,
        "independent_events": len(events),
        "data_completeness": completeness,
        "event_clustering": clustering,
        "data_quality_errors": dict(error_counts),
        "per_metric": per_metric,
        "verdict": "OBSERVED" if enough else "INSUFFICIENT_DATA",
        "gate_relaxation_evidence": False,
        "threshold_recommendation": None,
    }
