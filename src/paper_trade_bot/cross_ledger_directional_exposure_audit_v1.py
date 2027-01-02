"""Report-only cross-ledger directional exposure audit v1.

ChatGPT CEO suggestion 2027-01-02 23:00 PKT. Diagnostic only: ledgers
stay separate, nothing blocks entries or triggers exits, no gate/ledger/
balance change. Paper/shadow only. Missing mark/correlation stays None
with INSUFFICIENT_DATA, never zero or a guessed verdict.
"""
from __future__ import annotations
import copy, hashlib, json
from datetime import datetime

REQUIRED = ("event_id", "signal_id", "coin", "ledger", "direction",
            "entry_ts", "regime", "breadth", "notional")


def _ts(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def exposure_row(rec):
    """One immutable open-position row; missing data stays None."""
    breadth = rec.get("breadth") or {}
    mismatches = []
    # Breadth is calculated at entry from candles closed by signal time;
    # its timestamp must not be after entry, and its candle close must
    # not be after the signal: either would be lookahead.
    if breadth.get("at_ts") is not None and rec.get("entry_ts") is not None \
            and _ts(breadth["at_ts"]) is not None \
            and _ts(rec["entry_ts"]) is not None \
            and _ts(breadth["at_ts"]) > _ts(rec["entry_ts"]):
        mismatches.append("breadth_lookahead")
    if breadth.get("candle_close_ts") is not None \
            and rec.get("signal_ts") is not None \
            and _ts(breadth["candle_close_ts"]) is not None \
            and _ts(rec["signal_ts"]) is not None \
            and _ts(breadth["candle_close_ts"]) > _ts(rec["signal_ts"]):
        mismatches.append("breadth_candle_lookahead")
    direction = rec.get("direction")
    notional = rec.get("notional")
    signed = None
    if notional is not None and direction in ("long", "short"):
        signed = float(notional) if direction == "long" else -float(notional)
    complete = all(rec.get(k) is not None for k in REQUIRED) and not mismatches
    return {
        "event_id": rec.get("event_id"), "signal_id": rec.get("signal_id"),
        "coin": rec.get("coin"), "ledger": rec.get("ledger"),
        "direction": direction, "entry_ts": rec.get("entry_ts"),
        "signal_ts": rec.get("signal_ts"), "exit_ts": rec.get("exit_ts"),
        "regime": rec.get("regime"), "breadth": dict(breadth),
        "counter_breadth": rec.get("counter_breadth"),
        "entry": rec.get("entry"), "stop": rec.get("stop"),
        "target": rec.get("target"), "margin": rec.get("margin"),
        "leverage": rec.get("leverage"), "notional": notional,
        "signed_notional": signed,
        "est_costs": rec.get("est_costs"),
        # Unrealized P&L only from a verified mark; never guessed.
        "unrealized_pnl": rec.get("unrealized_pnl")
        if rec.get("mark_verified") else None,
        "correlation": rec.get("correlation"),  # point-in-time only
        "complete": complete, "mismatches": mismatches,
        "outcome": None,  # open trade is never classified win/loss here
        "blocks_entry": False, "triggers_exit": False,
    }


def _overlap_seconds(a, b):
    a0, b0 = _ts(a["entry_ts"]), _ts(b["entry_ts"])
    if a0 is None or b0 is None:
        return None
    a1 = _ts(a["exit_ts"]) if a["exit_ts"] is not None else None
    b1 = _ts(b["exit_ts"]) if b["exit_ts"] is not None else None
    end = min(x for x in (a1, b1) if x is not None) \
        if (a1 is not None or b1 is not None) else None
    start = max(a0, b0)
    if end is None:
        return None  # both still open: overlap ongoing, duration unknown
    return max(0.0, end - start)


def audit(records, ledger=None):
    """Deterministic consolidated exposure; duplicate signal once,
    per-ledger exposure kept separate, never mutates input/ledger."""
    before = copy.deepcopy(ledger)
    seen, rows = set(), []
    for rec in records or []:
        sid = rec.get("signal_id")
        if sid in seen:
            continue
        seen.add(sid)
        rows.append(exposure_row(rec))
    by_ledger, by_direction = {}, {}
    for r in rows:
        if r["signed_notional"] is not None:
            by_ledger[r["ledger"]] = by_ledger.get(r["ledger"], 0.0) \
                + r["signed_notional"]
            by_direction[r["direction"]] = \
                by_direction.get(r["direction"], 0.0) + abs(r["signed_notional"])
    gross = sum(abs(r["signed_notional"]) for r in rows
                if r["signed_notional"] is not None)
    net = sum(r["signed_notional"] for r in rows
              if r["signed_notional"] is not None)
    same_direction = len({r["direction"] for r in rows
                            if r["direction"]}) == 1 and len(rows) > 1
    overlaps = [{"a": rows[i]["signal_id"], "b": rows[j]["signal_id"],
                 "overlap_seconds": _overlap_seconds(rows[i], rows[j]),
                 "both_open": rows[i]["exit_ts"] is None
                 and rows[j]["exit_ts"] is None}
                for i in range(len(rows)) for j in range(i + 1, len(rows))]
    total = len(rows)
    complete = sum(1 for r in rows if r["complete"])
    completeness = (100.0 * complete / total) if total else 0.0
    unexplained = sum(len(r["mismatches"]) for r in rows)
    has_mark = bool(rows) and all(r["unrealized_pnl"] is not None for r in rows)
    has_corr = bool(rows) and all(r["correlation"] is not None for r in rows)
    verdict = "INSUFFICIENT_DATA" if not (has_mark and has_corr) \
        or completeness < 95 or unexplained else "EXPOSURE_MEASURED"
    report = {
        "rows": rows, "open_positions": total,
        "ledgers": sorted({r["ledger"] for r in rows if r["ledger"]}),
        "exposure_by_ledger": by_ledger,
        "gross_notional": gross, "net_signed_notional": net,
        "exposure_by_direction": by_direction,
        "concentrated_directional_exposure": same_direction,
        "overlaps": overlaps, "completeness_pct": completeness,
        "unexplained_mismatches": unexplained, "verdict": verdict,
        "ledger_mutated": ledger != before,
    }
    report["hash"] = hashlib.sha256(json.dumps(
        {k: v for k, v in report.items() if k != "hash"},
        sort_keys=True, default=str).encode()).hexdigest()
    return report
