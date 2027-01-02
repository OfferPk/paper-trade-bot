"""Macro rejection quality reconciliation v1 (ChatGPT CEO 2027-01-02 04:58).

DIAGNOSTIC ONLY, paper/shadow only. Question: did the BTC/ETH macro filter
reject genuinely low-quality 80+ candidates, or would some rejected
candidates have performed well after realistic costs? Records are immutable
snapshots; macro state must be point-in-time (data after the signal, or
BTC/ETH source timestamps that disagree, quarantines the record). Macro-only
rejections are classified apart from multi-gate rejections, one event counts
once across its 1H/4H/24H horizons, NO_FILL/DATA_GAP never invent P&L, gross
and net stay separate with costs counted once, and a config-version change
never overwrites an older result. RESEARCH_READY means sample sufficient for
analysis only, never a profitable edge. QAIDA-TABDEELI: NONE.
"""
import copy
import hashlib
import json

HORIZONS = ("1H", "4H", "24H")
REQUIRED_FIELDS = (
    "signal_id", "event_id", "symbol", "timestamp", "btc_macro_state",
    "eth_macro_state", "btc_source_timestamp", "eth_source_timestamp",
    "score", "direction", "regime", "friction_r", "funding",
    "scout_volume_ratio", "macro_rejection_reason", "other_gates",
    "config_version", "data_quality_status",
)
MIN_COMPLETENESS = 0.95


def _hash(record):
    payload = json.dumps(record, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _verdict(independent, completeness):
    if completeness < MIN_COMPLETENESS:
        return "DATA_INSUFFICIENT"
    if independent >= 100:
        return "STRONGER_EVIDENCE"
    if independent >= 50:
        return "RESEARCH_READY"
    if independent >= 30:
        return "PRELIMINARY"
    if independent >= 20:
        return "EXPLORATORY_ONLY"
    return "DATA_INSUFFICIENT"


def _horizon(result):
    res = copy.deepcopy(result or {})
    status = res.get("status") or "PENDING"
    fill = res.get("fill_status")
    if res.get("candle_complete") is False and status == "RESOLVED":
        status = "PENDING"  # incomplete candle never resolves an outcome
    gross = res.get("gross_result")
    costs = [res.get(k) for k in ("fees", "slippage", "funding_cost")]
    net = None
    if status == "RESOLVED" and fill == "FILLED" and gross is not None \
            and all(c is not None for c in costs):
        net = gross - sum(costs)  # each cost subtracted exactly once
    return {
        "status": status,
        "fill_status": fill,
        "gross_result": gross if fill == "FILLED" else None,
        "fees": costs[0], "slippage": costs[1], "funding_cost": costs[2],
        "net_result": net,
    }


def macro_rejection_quality_reconciliation(candidates, prior_results=None):
    """Immutable reconciliation; input read-only, ledger never mutated."""
    rows = copy.deepcopy(list(candidates))
    seen, out, duplicates = set(), [], 0
    for rec in rows:
        sid = rec.get("signal_id")
        if sid is not None and sid in seen:
            duplicates += 1
            continue
        if sid is not None:
            seen.add(sid)
        record = {f: copy.deepcopy(rec.get(f)) for f in REQUIRED_FIELDS}
        missing = [f for f in REQUIRED_FIELDS if record.get(f) is None]
        ts = record.get("timestamp")
        future = any(
            record.get(k) is not None and ts is not None
            and str(record[k]) > str(ts)
            for k in ("btc_source_timestamp", "eth_source_timestamp"))
        mismatch = (
            record.get("btc_source_timestamp") is not None
            and record.get("eth_source_timestamp") is not None
            and record["btc_source_timestamp"] != record["eth_source_timestamp"])
        quarantined = future or mismatch
        other = record.get("other_gates") or {}
        other_failed = sorted(k for k, v in other.items()
                              if str(v).upper() in ("FAIL", "REJECTED"))
        classification = ("MULTI_GATE" if other_failed else "MACRO_ONLY")
        horizons = {h: _horizon((rec.get("horizon_results") or {}).get(h))
                    for h in HORIZONS}
        record.update({
            "missing_fields": missing,
            "future_macro_data_excluded": future,
            "source_timestamp_mismatch": mismatch,
            "quarantined": quarantined,
            "classification": classification,
            "other_failed_gates": other_failed,
            "horizon_results": horizons,
            "execution": None,
        })
        record["record_hash"] = _hash(record)
        out.append(record)
    usable = [r for r in out if not r["quarantined"]]
    events = {r["event_id"] for r in usable if r.get("event_id") is not None}
    total_fields = len(out) * len(REQUIRED_FIELDS)
    present = total_fields - sum(len(r["missing_fields"]) for r in out)
    completeness = present / total_fields if total_fields else 0.0
    result = {
        "candidates": out,
        "duplicates_skipped": duplicates,
        "independent_events": len(events),
        "macro_only_events": len({r["event_id"] for r in usable
                                  if r["classification"] == "MACRO_ONLY"
                                  and r.get("event_id") is not None}),
        "multi_gate_events": len({r["event_id"] for r in usable
                                  if r["classification"] == "MULTI_GATE"
                                  and r.get("event_id") is not None}),
        "quarantined": sum(1 for r in out if r["quarantined"]),
        "completeness": completeness,
        "verdict": _verdict(len(events), completeness),
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
        "research_only": True,
    }
    result["result_hash"] = _hash(
        {k: v for k, v in result.items() if k != "candidates"})
    # Prior results keyed by config version are preserved, never overwritten.
    archive = copy.deepcopy(prior_results or {})
    versions = {r.get("config_version") for r in out}
    for version in versions:
        if version is not None and version not in archive:
            archive[version] = result["result_hash"]
    result["config_archive"] = archive
    return result
