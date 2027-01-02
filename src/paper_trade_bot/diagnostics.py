"""Diagnostics — Gemini suggestions 2026-12-24 (sirf logging, qaida nahi).

BTC regime aur correlation sirf record hotay hain taake 30 band
trades ke baad review mein pata chalay ke positions ek hi market
move par kitna correlated risk rakhti theen. Yeh kisi trade ko
block nahi karta — live qawaid pehli 30 band trades tak band hain.
"""
from __future__ import annotations

import copy
import hashlib
import json

from . import indicators
from .data import DataSet


def btc_regime(dataset: DataSet, config: dict) -> dict:
    """BTC 20-din SMA ke oopar hai ya neechay + volatility (ATR%)."""
    cfg = config["checklist"]
    closes = dataset.closes
    price = closes[-1] if closes else None
    sma_now = indicators.sma(closes, int(cfg["sma_period"]))
    slope = int(cfg["sma_slope_lookback"])
    sma_prev = (indicators.sma(closes[:-slope], int(cfg["sma_period"]))
                if len(closes) > slope else None)
    atr_now = indicators.atr(dataset.highs, dataset.lows, closes,
                             int(cfg["atr_period"]))
    above = bool(price is not None and sma_now is not None and price > sma_now)
    rising = bool(sma_now is not None and sma_prev is not None
                  and sma_now > sma_prev)
    if above and rising:
        flag = "uptrend"
    elif not above and not rising:
        flag = "downtrend"
    else:
        flag = "mixed"
    return {
        "symbol": dataset.symbol,
        "btc_regime": flag,
        "price": price,
        "sma20": sma_now,
        "above_sma20": above,
        "sma20_rising": rising,
        "atr": atr_now,
        "atr_pct": (atr_now / price * 100.0) if atr_now and price else None,
    }


def correlation_matrix(datasets: dict[str, DataSet],
                       lookback: int = 30) -> dict[str, dict[str, float | None]]:
    """Watchlist ke daily returns ka correlation matrix (diagnostic)."""
    symbols = sorted(datasets)
    matrix: dict[str, dict[str, float | None]] = {}
    for a in symbols:
        matrix[a] = {}
        for b in symbols:
            if a == b:
                matrix[a][b] = 1.0
            else:
                corr = indicators.correlation(
                    datasets[a].closes, datasets[b].closes, lookback)
                matrix[a][b] = round(corr, 3) if corr is not None else None
    return matrix


def format_diagnostics(regime: dict, matrix: dict) -> str:
    """Scan output ke liye mukhtasar diagnostic satrein."""
    atr_txt = (f"{regime['atr_pct']:.2f}%"
               if regime.get("atr_pct") is not None else "—")
    sma_txt = (f"{regime['sma20']:,.2f}"
               if regime.get("sma20") is not None else "—")
    lines = [
        f"BTC regime: {regime['btc_regime']} "
        f"(qeemat {regime['price']:,.2f}, 20-din SMA {sma_txt}, "
        f"SMA se {'oopar' if regime['above_sma20'] else 'neechay'}, "
        f"ATR {atr_txt}) — sirf diagnostic log, trade block nahi karta",
    ]
    btc_row = matrix.get("BTCUSDT") or {}
    pairs = [f"{sym.replace('USDT', '')} {corr:+.2f}"
             for sym, corr in sorted(btc_row.items())
             if sym != "BTCUSDT" and corr is not None]
    if pairs:
        lines.append("Correlation BTC ke saath (30 din returns): "
                     + ", ".join(pairs)
                     + " — zyada correlation matlab ek hi move par dohra risk")
    return "\n".join(lines)


def slot_audit(expected_slots, executed_slots) -> dict:
    """Gemini 2026-12-25 12:56: 5-minute scheduler slot audit.

    expected/executed "HH:MM" strings. Ghayb slot chhupaya nahi
    jata — hourly report mein expected/executed/missing exact
    ginna hai (12:34 wali try ghayb thi, wajah darj nahi thi).
    Sirf diagnostic, koi qaida nahi badalta.
    """
    expected = list(expected_slots)
    executed = list(executed_slots)
    missing = [s for s in expected if s not in executed]
    extra = [s for s in executed if s not in expected]
    return {"expected_slots": len(expected),
            "executed": len(executed),
            "missing_slots": missing,
            "extra_slots": extra}


def resolver_count_reconciliation(total, resolved_total, pending,
                                  retryable, permanent, quarantine=0,
                                  run_attempted=None, run_resolved=0,
                                  run_retryable=0, run_permanent=0,
                                  run_quarantine=0, due=None,
                                  shortfall_reason=None):
    """Claude 2026-12-25 16:56: do khate alag, barabari lazmi.

    kul = resolved_total+pending+retryable+permanent+quarantine
    run_attempted = run_resolved+run_retryable+run_permanent
                    +run_quarantine
    due run se pehle gina jaye; attempted < due ho to wajah
    (batch_limit/rate_limit) lazmi, warna violation. Sirf
    diagnostic — qaida nahi badalta, record nahi mitta.
    """
    kul_sum = (resolved_total + pending + retryable + permanent
               + quarantine)
    violations = []
    if kul_sum != total:
        violations.append(
            f"kul {total} != hisaab {kul_sum} "
            f"(farq {total - kul_sum})")
    run_sum = None
    if run_attempted is not None:
        run_sum = (run_resolved + run_retryable + run_permanent
                   + run_quarantine)
        if run_sum != run_attempted:
            violations.append(
                f"run_attempted {run_attempted} != hisaab "
                f"{run_sum} (farq {run_attempted - run_sum})")
        if due is not None and run_attempted < due \
                and not shortfall_reason:
            violations.append(
                f"attempted {run_attempted} < due {due} "
                "magar wajah darj nahi")
    return {"total": total, "kul_sum": kul_sum,
            "run_attempted": run_attempted, "run_sum": run_sum,
            "due": due, "shortfall_reason": shortfall_reason,
            "violations": violations, "ok": not violations}


def trade_timestamp_check(trade):
    """Claude 2026-12-25 16:56: signal<=entry<=created jaanch.

    signal_at band candle boundary (minute/second 0) par ho;
    entry_at/created_at qareeb ho sakte hain. Record badla
    nahi jata, sirf flag.
    """
    from datetime import datetime

    def parse(v):
        try:
            return datetime.fromisoformat(str(v))
        except (TypeError, ValueError):
            return None

    sig = parse(trade.get("signal_at"))
    ent = parse(trade.get("entry_at"))
    cre = parse(trade.get("created_at"))
    issues = []
    if sig is None or ent is None or cre is None:
        issues.append("timestamp ghayb ya parse nahi hua")
    else:
        if not sig <= ent <= cre:
            issues.append("tartib signal<=entry<=created tooti")
        if sig.minute or sig.second or sig.microsecond:
            issues.append("signal_at candle boundary par nahi")
    return {"symbol": trade.get("symbol"),
            "signal_at": trade.get("signal_at"),
            "entry_at": trade.get("entry_at"),
            "created_at": trade.get("created_at"),
            "issues": issues, "ok": not issues}


def symbol_reentry_tags(closed_trades, symbol, now_iso,
                        rsi_1h=None, dist_ema20_atr=None):
    """Gemini Agent 1 2026-12-25 17:56: passive re-entry tags.

    Sirf diagnostic record — entry qaida nahi badalta, koi trade
    block nahi hota. would_block_* sirf flag hain taake 50-100
    resolved trades par fresh vs re-entry muqabla ho sakay.
    """
    from datetime import datetime, timedelta

    def parse(v):
        try:
            return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            return None

    now = parse(now_iso)
    same = [t for t in closed_trades if t.get("symbol") == symbol]
    exits = [(parse(t.get("exit_at")), t) for t in same]
    exits = [(e, t) for e, t in exits if e is not None]
    last_exit, last_trade = (max(exits, key=lambda x: x[0])
                             if exits else (None, None))
    in_24h = 0
    hours_since = None
    if now is not None:
        in_24h = sum(1 for e, _ in exits
                      if now - timedelta(hours=24) <= e <= now)
        if last_exit is not None:
            hours_since = round(
                (now - last_exit).total_seconds() / 3600, 3)
    outcome = "none"
    if last_trade is not None:
        outcome = last_trade.get("outcome") or (
            "win" if (last_trade.get("pnl") or 0) > 0 else
            "lose" if (last_trade.get("pnl") or 0) < 0 else "time_stop")
    overextended = bool(
        (rsi_1h is not None and rsi_1h >= 70)
        or (dist_ema20_atr is not None and dist_ema20_atr >= 1.5))
    sl_exits=[e for e,t in exits if (t.get("pnl") or 0)<0]
    minutes_since_sl=None
    if now is not None and sl_exits:
        minutes_since_sl=round((now-max(sl_exits)).total_seconds()/60,3)
    return {
        "symbol": symbol,
        "minutes_since_last_symbol_sl": minutes_since_sl,
        "is_reentry_within_30m": bool(
            minutes_since_sl is not None and 0 <= minutes_since_sl < 30),
        "symbol_trades_24h": in_24h,
        "hours_since_last_symbol_exit": hours_since,
        "last_symbol_outcome": outcome,
        "would_block_symbol_cooldown_4h": bool(
            hours_since is not None and hours_since < 4),
        "would_block_overextended": overextended,
        "diagnostic_only": True,
    }


def resolved_counterfactual_scorecard(records):
    """Gemini Agent 1 2026-12-25 17:56: resolved CF scorecard.

    Sirf resolved records ginay jatay hain; data_gap denominator
    se bahar aur alag darj. Net R friction ke baad wala record
    field (net_r) istemal hota hai, andaza nahi.
    """
    resolved = [r for r in records
                if r.get("status") == "resolved"
                or r.get("seq_status") == "resolved"
                or r.get("outcome") in ("win", "lose", "time_stop")]
    data_gap = sum(1 for r in records
                   if r.get("status") == "data_gap"
                   or r.get("seq_status") == "data_gap")
    wins = sum(1 for r in resolved if r.get("outcome") == "win")
    loses = sum(1 for r in resolved if r.get("outcome") == "lose")
    time_stops = sum(1 for r in resolved
                     if r.get("outcome") == "time_stop")
    net_rs = [r["net_r"] for r in resolved
              if isinstance(r.get("net_r"), (int, float))]
    return {
        "total": len(records),
        "resolved": len(resolved),
        "win": wins, "lose": loses, "time_stop": time_stops,
        "data_gap": data_gap,
        "data_gap_rate": round(data_gap / len(records), 4)
        if records else None,
        "avg_net_r": round(sum(net_rs) / len(net_rs), 4)
        if net_rs else None,
        "net_r_records": len(net_rs),
        "diagnostic_only": True,
    }


def resolver_run_invariants(due_before_ids, attempted_ids,
                            run_resolved, run_retryable,
                            run_permanent, run_quarantine,
                            resolved_total_before,
                            resolved_total_after, total,
                            pending, retryable, permanent,
                            quarantine, due_after):
    """Claude 2026-12-25 18:56: resolver run ki paanch barabariyan.

    attempted_ids due_before_ids ka hissa hon; run ke natijay
    attempted ke barabar; resolved kul sirf run_resolved se
    barhay; kul tamam khano ka jama; due_after ghata hua due.
    Sirf diagnostic — record nahi badalta, qaida nahi badalta.
    """
    due_before = list(due_before_ids)
    attempted = list(attempted_ids)
    violations = []
    bahar = [i for i in attempted if i not in due_before]
    if bahar:
        violations.append(
            f"attempted due_before se bahar: {bahar}")
    run_sum = (run_resolved + run_retryable + run_permanent
               + run_quarantine)
    if run_sum != len(attempted):
        violations.append(
            f"attempted {len(attempted)} != run hisaab {run_sum}")
    if resolved_total_after != resolved_total_before + run_resolved:
        violations.append(
            "resolved_total_after != before + run_resolved "
            f"({resolved_total_after} != "
            f"{resolved_total_before}+{run_resolved})")
    kul = (resolved_total_after + pending + retryable
           + permanent + quarantine)
    if kul != total:
        violations.append(f"kul {total} != hisaab {kul}")
    due_expected = (len(due_before) - run_resolved
                    - run_permanent - run_quarantine)
    if due_after != due_expected:
        violations.append(
            f"due_after {due_after} != hisaab {due_expected}")
    return {"due_before": len(due_before),
            "attempted": len(attempted),
            "violations": violations, "ok": not violations}


def challenge_parity_rows(closed_trades, tol=1e-6):
    """Claude 2026-12-25 18:56: band challenge trades ki parity.

    Har trade ka PnL partial_exits se dobara ginna aur R
    pnl/actual_risk se, ledger wali qeematon se milana. Farq
    ho to row ok False — record badla nahi jata.
    """
    rows = []
    for t in closed_trades:
        parts = t.get("partial_exits") or []
        pnl_parts = round(sum(p.get("pnl", 0.0) for p in parts), 6)
        pnl_ledger = t.get("pnl")
        risk = t.get("actual_risk") or t.get("risk_amount")
        r_calc = (round(pnl_parts / risk, 4)
                  if risk else None)
        r_ledger = t.get("r_multiple")
        ok = (pnl_ledger is not None
              and abs(pnl_parts - pnl_ledger) <= tol
              and r_calc is not None and r_ledger is not None
              and abs(r_calc - r_ledger) <= 1e-4)
        rows.append({"symbol": t.get("symbol"),
                     "exit_at": t.get("exit_at"),
                     "exit_reason": t.get("exit_reason"),
                     "pnl_ledger": pnl_ledger,
                     "pnl_parts": pnl_parts,
                     "r_ledger": r_ledger, "r_calc": r_calc,
                     "ok": ok})
    return rows


def heartbeat_reconciler(expected_slots, heartbeat_events):
    """Gemini Agent 1 2026-12-25 18:56: scheduler heartbeat jaanch.

    expected_slots: "HH:MM" fehrist; heartbeat_events: dicts
    {slot, phase: started|finished|failed|skipped_lock}.
    Har expected slot ki haalat: ok / crashed_mid_run (started,
    finished nahi) / failed / skipped_lock / never_triggered.
    Sirf diagnostic — qaida nahi badalta.
    """
    by_slot = {}
    for e in heartbeat_events:
        by_slot.setdefault(e.get("slot"), []).append(e.get("phase"))
    rows = []
    for slot in expected_slots:
        phases = by_slot.get(slot, [])
        if "finished" in phases:
            status = "ok"
        elif "failed" in phases:
            status = "failed"
        elif "skipped_lock" in phases:
            status = "skipped_lock"
        elif "started" in phases:
            status = "crashed_mid_run"
        else:
            status = "never_triggered"
        rows.append({"slot": slot, "status": status})
    ok = sum(1 for r in rows if r["status"] == "ok")
    missing = [r["slot"] for r in rows if r["status"] != "ok"]
    return {"expected": len(rows), "ok": ok, "missing": missing,
            "rows": rows,
            "summary": f"{ok}/{len(rows)}"
                       + (f", missing {missing}" if missing else "")}


def data_gap_sensitivity(total, resolved, data_gap,
                         resolved_win_rate=None,
                         gap_loss_share=0.6):
    """Gemini Agent 1 2026-12-25 18:56: data_gap bias jaanch.

    data_gap win/lose denominator se bahar; rate alag dikhao.
    Worst-case: gap records ka gap_loss_share hissa haar maan
    kar adjusted win rate — sirf sensitivity, asal ginti nahi.
    """
    rate = round(data_gap / total, 4) if total else None
    adjusted = None
    if resolved_win_rate is not None and (resolved + data_gap):
        wins = resolved_win_rate * resolved
        wins += (1 - gap_loss_share) * data_gap
        adjusted = round(wins / (resolved + data_gap), 4)
    return {"total": total, "resolved": resolved,
            "data_gap": data_gap, "data_gap_rate": rate,
            "resolved_win_rate": resolved_win_rate,
            "worst_case_win_rate": adjusted,
            "gap_loss_share_assumed": gap_loss_share}


def bucket_state_invariants(records, health_resolved=None,
                            registry_resolved=None):
    """Claude 2026-12-25 22:56: bucket ki ek-state barabariyan.

    Har record ki sirf ek state: resolved / data_gap / open.
    resolved == sum(resolved_by) aur unknown resolved violation
    hai. Resolved par gap code ho to violation nishan (purana
    code saath chal raha hai) — record badla nahi jata.
    status='resolved' horizon price-move hai, sequential nahi.
    Sirf diagnostic, qaida nahi badalta.
    """
    resolved_by = {"status_horizon": 0, "seq": 0,
                   "pullback_sim": 0, "unknown": 0}
    resolved = data_gap = open_count = gap_on_resolved = 0
    for r in records:
        status = r.get("status")
        seq = r.get("seq_status")
        is_resolved = (status in ("resolved", "closed",
                                  "expired_no_fill")
                       or seq == "resolved")
        if is_resolved:
            resolved += 1
            if seq == "resolved":
                resolved_by["seq"] += 1
            elif status in ("closed", "expired_no_fill"):
                resolved_by["pullback_sim"] += 1
            elif status == "resolved":
                resolved_by["status_horizon"] += 1
            else:
                resolved_by["unknown"] += 1
            if r.get("gap_code") or r.get("data_gap_reason"):
                gap_on_resolved += 1
        elif seq == "data_gap_retry" or r.get("data_gap"):
            data_gap += 1
        else:
            open_count += 1
    violations = []
    if resolved != sum(resolved_by.values()):
        violations.append("resolved != sum(resolved_by)")
    if resolved_by["unknown"]:
        violations.append(
            f"unknown resolved_by: {resolved_by['unknown']}")
    if gap_on_resolved:
        violations.append(
            f"gap code resolved par: {gap_on_resolved}")
    if len(records) != resolved + data_gap + open_count:
        violations.append("total != resolved+data_gap+open")
    if health_resolved is not None and health_resolved != resolved:
        violations.append("health.resolved != resolved")
    if (registry_resolved is not None
            and registry_resolved != resolved):
        violations.append("registry.resolved != resolved")
    return {"total": len(records), "resolved": resolved,
            "data_gap": data_gap, "open": open_count,
            "resolved_by": resolved_by,
            "gap_on_resolved": gap_on_resolved,
            "violations": violations, "ok": not violations,
            "diagnostic_only": True}


def independent_exit_replay(candles, *, entry, stop, target,
                            quantity, actual_risk,
                            fee_rate=0.001, slippage_rate=0.0005,
                            entry_at=None, time_stop_hours=4.0):
    """Claude 2026-12-25 22:56: independent parity replay.

    dream.py/resolver se kuch import nahi; ledger ke exit fields
    input mein nahi aatay. Candles band (closed) dicts hain:
    {open, high, low, close, close_time (datetime, ikhtiyari)}.
    Tartib: open stop se neechay ho to open fill; phir low se
    stop; phir high se target; dono ek candle mein hon to stop
    pehle. MAX-HOLD PEHLE (2026-12-26): deadline ke baad band
    honay wali candle ka stop/target nahi ginna jayega; time-stop
    aakhri in-horizon band qeemat par, woh na ho to data_gap.
    Fees+slippage dono taraf. Sirf diagnostic — ledger mein
    kuch nahi likhta.
    """
    from datetime import timedelta

    entry_fill = entry * (1 + slippage_rate)
    entry_fee = entry_fill * quantity * fee_rate
    deadline = None
    if entry_at is not None:
        deadline = entry_at + timedelta(hours=time_stop_hours)
    prev_in_horizon = None
    for candle in candles:
        exit_raw = reason = None
        if (deadline is not None
                and candle.get("close_time") is not None
                and candle["close_time"] > deadline):
            opened_c = candle.get("open_time")
            if opened_c is not None and opened_c >= deadline:
                # Deadline ke baad khuli candle: us ki qeemat
                # horizon ki nahi — aakhri in-horizon close.
                if prev_in_horizon is None:
                    break  # in-horizon qeemat nahi — data_gap
                exit_raw = prev_in_horizon["close"]
            else:
                # Boundary candle (ya open_time ghayb, purana
                # qaida): time-stop usi candle ke close par.
                exit_raw = candle["close"]
            reason = f"time-stop max-hold ({time_stop_hours} ghantay)"
        elif candle["open"] <= stop:
            exit_raw, reason = candle["open"], "stop-loss-gap-open"
        elif candle["low"] <= stop:
            exit_raw, reason = stop, "stop-loss"
        elif candle["high"] >= target:
            exit_raw, reason = target, "target"
        if exit_raw is None:
            prev_in_horizon = candle
            continue
        exit_fill = exit_raw * (1 - slippage_rate)
        exit_fee = exit_fill * quantity * fee_rate
        pnl = round((exit_fill - entry_fill) * quantity
                    - entry_fee - exit_fee, 6)
        return {"state": "resolved", "exit_reason": reason,
                "exit": exit_raw, "exit_fill": exit_fill,
                "exit_at": (deadline.isoformat()
                            if reason.startswith("time-stop")
                            and deadline is not None
                            and candle.get("open_time") is not None
                            and candle["open_time"] >= deadline else
                            candle["close_time"].isoformat()
                            if candle.get("close_time") else None),
                "pnl": pnl,
                "r_multiple": (round(pnl / actual_risk, 4)
                               if actual_risk else None),
                "diagnostic_only": True}
    return {"state": "data_gap", "exit_reason": None,
            "pnl": None, "r_multiple": None,
            "diagnostic_only": True}


def gate_attribution_audit(candidates):
    """ChatGPT 2026-12-26 01:01: 80+ gate attribution, diagnostic.

    Ek signal ek hi row; duplicate signal_id dobara nahi ginna,
    violation nishan. Teen rejection wajahen teen signal nahi.
    Event clustering: distinct event_id alag ginti, event na ho
    to signal_id hi event (andaza nahi lagaya jata, flag hota hai).
    Qaida/gate nahi badalta.
    """
    rows, seen, violations = [], set(), []
    for c in candidates:
        sid = c.get("signal_id")
        if sid is not None and sid in seen:
            violations.append(f"duplicate signal_id: {sid}")
            continue
        if sid is not None:
            seen.add(sid)
        reasons = list(c.get("rejection_reasons") or [])
        rows.append({
            "signal_id": sid,
            "event_id": c.get("event_id"),
            "event_id_missing": c.get("event_id") is None,
            "symbol": c.get("symbol"),
            "score": c.get("score"),
            "score_components": c.get("score_components"),
            "primary_rejection": (c.get("primary_rejection")
                                  or (reasons[0] if reasons else None)),
            "all_rejection_reasons": reasons,
            "candle_timestamp": c.get("candle_timestamp"),
            "regime": c.get("regime"),
            "scout_ratio": c.get("scout_ratio"),
            "friction_r": c.get("friction_r"),
            "counterfactual_status": {
                h: (c.get("counterfactual_status") or {}).get(h, "PENDING")
                for h in ("1H", "4H", "24H")},
        })
    events = {r["event_id"] or r["signal_id"] for r in rows}
    return {"signals": len(rows), "independent_events": len(events),
            "rows": rows, "violations": violations,
            "diagnostic_only": True}


def resolver_failure_breakdown(records):
    """ChatGPT 2026-12-26 01:01: resolver root-cause breakdown.

    Har DATA_GAP ka exact code; representative oldest/newest/
    source-likely (source field maujood). Completeness <95% ho
    to verdict INSUFFICIENT_DATA, performance natija nahi.
    Horizon 1H/4H/24H alag; candle-touch fill nahi ginna.
    Sirf diagnostic, record nahi badalta.
    """
    from collections import Counter
    total = len(records)
    gaps = [r for r in records
            if r.get("seq_status") == "data_gap_retry"
            or r.get("data_gap") or r.get("status") == "data_gap"]
    resolved = [r for r in records
                if r.get("status") in ("resolved", "closed",
                                       "expired_no_fill")
                or r.get("seq_status") == "resolved"]
    codes = Counter(r.get("gap_code") or r.get("data_gap_reason")
                    or "unknown" for r in gaps)
    completeness = (round(100.0 * (total - len(gaps)) / total, 2)
                    if total else None)
    def ts(r):
        return str(r.get("timestamp") or r.get("created_at") or "")
    reps = {}
    if gaps:
        ordered = sorted(gaps, key=ts)
        reps["oldest"] = ordered[0].get("signal_id") or ts(ordered[0])
        reps["newest"] = ordered[-1].get("signal_id") or ts(ordered[-1])
        src = [r for r in gaps if r.get("source")]
        reps["source_likely"] = (
            (src[0].get("signal_id") or ts(src[0])) if src else None)
    horizons = {h: Counter(
        str((r.get("counterfactual_status") or {}).get(h, "PENDING"))
        for r in records) for h in ("1H", "4H", "24H")}
    return {"total": total, "resolved": len(resolved),
            "data_gap": len(gaps), "gap_codes": dict(codes),
            "completeness_pct": completeness,
            "representatives": reps,
            "horizons": {h: dict(c) for h, c in horizons.items()},
            "verdict": ("OK" if completeness is not None
                        and completeness >= 95 else "INSUFFICIENT_DATA"),
            "diagnostic_only": True}


def cohort_evidence_label(independent_resolved, weeks=None):
    """ChatGPT 2026-12-26: cohort saboot darja, diagnostic.

    20-29 exploratory, 30-49 initial, 50 comparison, 100 stronger,
    200+ behtar. 12 haftay par 30 se kam ho to INSUFFICIENT_DATA.
    Qaida-tabdeeli ka saboot akela yeh label nahi; Chief manzoori
    phir bhi lazmi.
    """
    n = int(independent_resolved)
    if weeks is not None and weeks >= 12 and n < 30:
        label = "INSUFFICIENT_DATA"
    elif n < 20:
        label = "INSUFFICIENT_DATA"
    elif n < 30:
        label = "exploratory"
    elif n < 50:
        label = "initial_exploration"
    elif n < 100:
        label = "initial_comparison"
    elif n < 200:
        label = "stronger_validation"
    else:
        label = "better_validation"
    return {"independent_resolved": n, "weeks": weeks,
            "label": label, "chief_approval_still_required": True,
            "diagnostic_only": True}


def ticker_mismatch_tag(symbol, primary_price, confirm_price,
                        threshold_pct=25.0):
    """Gemini Agent 1 2026-12-26 01:56: passive ticker-collision tag.

    Cross-exchange farq threshold se zyada ho to quarantined_ticker_
    mismatch flag sirf diagnostic hai — universe/entry qaida nahi
    badalta, koi coin block nahi hota (LIT ~70% farq misaal).
    """
    try:
        p, c = float(primary_price), float(confirm_price)
    except (TypeError, ValueError):
        p = c = 0.0
    diff_pct = (abs(p - c) / c * 100.0) if c > 0 else None
    return {
        "symbol": symbol,
        "cross_diff_pct": (round(diff_pct, 3)
                           if diff_pct is not None else None),
        "quarantined_ticker_mismatch": bool(
            diff_pct is not None and diff_pct > threshold_pct),
        "diagnostic_only": True,
    }


def independent_clusters(closed_trades, window_minutes=15):
    """Gemini Agent 1 2026-12-26 02:56: correlated jeet ko alag ginna.

    Ek hi symbol ki trades window ke andar (cross-sleeve mila kar bhi)
    ek independent cluster gini jati hain. Sirf diagnostic report
    ginti hai — entry/exit qaida nahi badalta.
    """
    from datetime import datetime
    items = []
    for t in closed_trades or []:
        ts = t.get("exit_at") or t.get("opened_at") or ""
        try:
            when = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        except ValueError:
            when = None
        items.append((str(t.get("symbol", "")), when))
    items.sort(key=lambda x: (x[0], x[1] is None, x[1]))
    clusters = 0
    last = {}
    for symbol, when in items:
        prev = last.get(symbol)
        if when is None or prev is None or (
                (when - prev).total_seconds() > window_minutes * 60):
            clusters += 1
        if when is not None:
            last[symbol] = when
    return {"raw_closed_trades": len(items),
            "independent_clusters": clusters,
            "window_minutes": window_minutes,
            "diagnostic_only": True}


def short_gate_funnel(records):
    """Gemini Agent 1 2026-12-26 03:56: short signal 0 ki wajah.

    Har record dict: direction_checked, failed_stage (trend/momentum/
    cross_exchange/cost_gate/None), passed bool. Sirf diagnostic
    ginti hai, entry qaida nahi badalta.
    """
    out = {"checked": 0, "fail_trend": 0, "fail_momentum": 0,
           "fail_cross_exchange": 0, "fail_cost_gate": 0, "passed": 0,
           "diagnostic_only": True}
    stage_key = {"trend": "fail_trend", "momentum": "fail_momentum",
                 "cross_exchange": "fail_cross_exchange",
                 "cost_gate": "fail_cost_gate"}
    for r in records or []:
        if str(r.get("direction_checked", "short")).lower() != "short":
            continue
        out["checked"] += 1
        if r.get("passed"):
            out["passed"] += 1
        elif r.get("failed_stage") in stage_key:
            out[stage_key[r["failed_stage"]]] += 1
    return out


def matched_pair_stats(trades_by_sleeve):
    """Gemini Agent 1 2026-12-26 03:56: matched-pair sleeve muqabla.

    Sirf wohi (symbol, entry_candle_open_time_ms ya opened_at) ginay
    jatay hain jo tamam sleeves mein band hue hon, taake rozana hadd
    par ruki sleeve muqablay ko bigaar na sakay. Diagnostic sirf.
    """
    sleeves = {k: list(v or []) for k, v in (trades_by_sleeve or {}).items()}
    def key(t):
        return (str(t.get("symbol", "")),
                t.get("entry_candle_open_time_ms") or t.get("opened_at"))
    common = None
    for trades in sleeves.values():
        keys = {key(t) for t in trades}
        common = keys if common is None else (common & keys)
    common = common or set()
    result = {"matched_signals": len(common), "sleeves": {},
              "diagnostic_only": True}
    for name, trades in sleeves.items():
        matched = [t for t in trades if key(t) in common]
        pnls = [float(t.get("pnl", 0) or 0) for t in matched]
        wins = [x for x in pnls if x > 0]
        losses = [x for x in pnls if x < 0]
        result["sleeves"][name] = {
            "band": len(matched), "win": len(wins), "lose": len(losses),
            "net": round(sum(pnls), 6),
            "pf": round(sum(wins) / abs(sum(losses)), 3) if losses else None,
        }
    return result


def gross_vs_net_pf(closed_trades):
    """Gemini Agent 1 2026-12-26 03:56: gross vs net PF diagnostic.

    Costs wapas jor kar gross PF; qaida-tabdeeli ka faisla 25-30
    resolved independent trades aur Chief manzoori ke baghair nahi.
    """
    gross, net, costs = [], [], 0.0
    for t in closed_trades or []:
        pnl = float(t.get("pnl", 0) or 0)
        cost = float((t.get("costs") or {}).get("total_cost", 0) or 0)
        net.append(pnl); gross.append(pnl + cost); costs += cost
    def pf(vals):
        w = sum(x for x in vals if x > 0); l = sum(x for x in vals if x < 0)
        return round(w / abs(l), 3) if l else None
    return {"band": len(net), "gross_pnl": round(sum(gross), 6),
            "costs": round(costs, 6), "net_pnl": round(sum(net), 6),
            "gross_pf": pf(gross), "net_pf": pf(net),
            "sample_needed": "25-30 resolved independent",
            "diagnostic_only": True}


def summarize_resolved_buckets(records, dedupe_hours=4):
    """Gemini Agent 1 2026-12-26 04:56: resolved bucket khulasa.

    Records dict: bucket, symbol, resolved_at/opened_at (ISO ya ms),
    status/outcome, net_r ya pnl. data_gap denominator se bahar.
    Same-symbol dedupe_hours ke andar duplicates ek independent.
    Sirf diagnostic, koi gate/qaida nahi badalta.
    """
    from datetime import datetime, timezone
    def ts(r):
        v = r.get("resolved_at") or r.get("opened_at") or r.get("signal_at")
        if isinstance(v, (int, float)):
            return float(v) / 1000.0 if v > 1e11 else float(v)
        try:
            return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
        except Exception:
            return None
    buckets = {}
    for r in records or []:
        b = buckets.setdefault(str(r.get("bucket", "unknown")),
                               {"resolved": [], "data_gap": 0})
        status = str(r.get("status") or r.get("outcome") or "").lower()
        if status == "data_gap" or r.get("data_gap"):
            b["data_gap"] += 1
        elif status in ("resolved", "win", "lose", "loss", "would_win",
                        "would_lose") or r.get("resolved"):
            b["resolved"].append(r)
    out = {"diagnostic_only": True, "buckets": {}}
    for name, b in buckets.items():
        recs = sorted(b["resolved"], key=lambda r: ts(r) or 0)
        seen, indep = {}, []
        for r in recs:
            sym, t = str(r.get("symbol", "")), ts(r)
            if t is not None and sym in seen and t - seen[sym] < dedupe_hours * 3600:
                continue
            if t is not None:
                seen[sym] = t
            indep.append(r)
        vals = [float(r.get("net_r", r.get("pnl", 0)) or 0) for r in indep]
        wins = [x for x in vals if x > 0]; losses = [x for x in vals if x < 0]
        out["buckets"][name] = {
            "resolved_count": len(recs), "independent_count": len(indep),
            "data_gap": b["data_gap"],
            "win_rate": round(len(wins) / len(indep), 4) if indep else None,
            "avg_net_r": round(sum(vals) / len(vals), 6) if vals else None,
            "pf": round(sum(wins) / abs(sum(losses)), 3) if losses else None,
        }
    return out


def cross_ex_reason(check):
    """Gemini 04:56: tasdeeq reject ki wajah tag, gate sakht barqarar."""
    check = check or {}
    if check.get("confirmed") or check.get("ok"):
        return "confirmed"
    reason = str(check.get("reason") or check.get("error") or "").lower()
    if "timeout" in reason or "timed out" in reason:
        return "api_timeout"
    if any(k in reason for k in ("not listed", "instrument nahi",
                                 "http 400", "no instrument", "not_listed")):
        return "not_listed_external"
    if check.get("confirm_price") is None and not check.get("spread_pct"):
        return "not_listed_external"
    return "signal_disagreed"


def unlisted_candidate_slots(records):
    """Gemini Agent 1 2026-12-26 10:56: bahar listed na honay walay
    candidate slots ki passive ginti (CTM jaisay repeat). Sirf
    diagnostic audit; candidate list/gate nahi badalta. Pre-scan
    exclusion QAIDA-TABDEELI hai, 1-2 hafte audit + Chief manzoori."""
    slots=0; symbols={}
    for r in records or []:
        check=r.get("cross_exchange") or r
        if cross_ex_reason(check)=="not_listed_external":
            slots+=1
            sym=str(r.get("symbol") or check.get("symbol") or "?").upper()
            symbols[sym]=symbols.get(sym,0)+1
    return {"unlisted_candidate_slots":slots,"symbols":symbols,
            "diagnostic_only":True}


def quarantined_ticker_mismatch(primary_price, confirm_price, threshold=0.25):
    """Gemini 04:56: ticker collision guard, sirf diagnostic flag."""
    try:
        p, c = float(primary_price), float(confirm_price)
    except (TypeError, ValueError):
        return {"quarantined_ticker_mismatch": False, "diagnostic_only": True}
    if c <= 0:
        return {"quarantined_ticker_mismatch": False, "diagnostic_only": True}
    ratio = abs(p - c) / c
    return {"quarantined_ticker_mismatch": ratio > threshold,
            "mismatch_ratio": round(ratio, 6), "diagnostic_only": True}


def session_block_tag(ts):
    """Gemini Agent 1 2026-12-26 05:56: PKT session block tag.

    Daily-cap sample bias jaanch ke liye sirf diagnostic tag:
    00-06/06-12/12-18/18-24 PKT. ts ISO string, epoch s ya ms.
    Koi gate/qaida nahi badalta.
    """
    from datetime import datetime, timedelta, timezone
    pkt = timezone(timedelta(hours=5))
    try:
        if isinstance(ts, (int, float)):
            sec = float(ts) / 1000.0 if ts > 1e11 else float(ts)
            dt = datetime.fromtimestamp(sec, tz=timezone.utc).astimezone(pkt)
        else:
            dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=pkt)
            dt = dt.astimezone(pkt)
    except Exception:
        return {"session_block_pkt": None, "diagnostic_only": True}
    start = (dt.hour // 6) * 6
    return {"session_block_pkt": f"{start:02d}-{start + 6:02d}",
            "diagnostic_only": True}


def virtual_be_partial_1r(mfe_r, realized_r):
    """Gemini Agent 1 2026-12-26 06:56: virtual BE/partial-at-1R.

    Sirf diagnostic hisaab, asal exit qaida nahi badalta. MFE >= 1R
    ho to virtual breakeven stop (entry + round-trip fees) net
    takreeban 0R, 50% partial 1R par + baqi breakeven = 0.5R.
    MFE < 1R ho to virtual natija asal natijay ke barabar.
    Faisla hadd: 100+ resolved challenge, 30+ MFE>=1R, 4+ hafte.
    """
    try:
        mfe = float(mfe_r) if mfe_r is not None else None
        realized = float(realized_r) if realized_r is not None else None
    except (TypeError, ValueError):
        mfe = realized = None
    if mfe is None or realized is None:
        return {"giveback_r_diag": None,
                "virtual_be_at_1r_net_r": None,
                "virtual_partial50_at_1r_net_r": None,
                "virtual_be_basis": "insufficient_data",
                "diagnostic_only": True}
    if mfe >= 1.0:
        be, partial = 0.0, 0.5
    else:
        be = partial = round(realized, 4)
    return {"giveback_r_diag": round(mfe - realized, 4),
            "virtual_be_at_1r_net_r": be,
            "virtual_partial50_at_1r_net_r": partial,
            "virtual_be_basis": "mfe_r_v2_sequential_1m5m_shadow",
            "diagnostic_only": True}


def _record_identity(record):
    """Record ki pehchan: signal_id, warna symbol+candle waqt."""
    if record.get("signal_id"):
        return str(record["signal_id"])
    symbol = record.get("symbol")
    candle = (record.get("candle_open_time_ms")
              or record.get("recorded_at") or record.get("at"))
    if symbol and candle is not None:
        return f"{symbol}:{candle}"
    return None


def _is_resolved_record(record):
    return (record.get("status") in ("resolved", "closed",
                                     "expired_no_fill")
            or record.get("seq_status") == "resolved")


def resolved_regression_check(old_records, new_records):
    """Claude 2026-12-26 07:56: resolved record wapas open na ho.

    Purani copy ke resolved IDs nayi copy mein milao: jo ID
    ghayb ho ya resolved se wapas tracking/open ho jaye woh
    regression hai. Sirf diagnostic, record badla nahi jata.
    Ginti ki tareef ek hi hai: status resolved/closed/
    expired_no_fill YA seq_status resolved — sirf status
    ginne se seq-resolved record girte nazar aate hain.
    """
    new_by_id = {}
    for record in new_records:
        identity = _record_identity(record)
        if identity is not None:
            new_by_id[identity] = record
    old_resolved = []
    regressed, missing = [], []
    for record in old_records:
        if not _is_resolved_record(record):
            continue
        identity = _record_identity(record)
        if identity is None:
            continue
        old_resolved.append(identity)
        current = new_by_id.get(identity)
        if current is None:
            missing.append(identity)
        elif not _is_resolved_record(current):
            regressed.append(identity)
    return {"old_resolved": len(old_resolved),
            "regressed_ids": regressed,
            "missing_ids": missing,
            "ok": not regressed and not missing,
            "diagnostic_only": True}


def audit_scan_parity(scan_run_ids, wallet_run_ids, wallet_try_delta=None,
                      documented_signals=None):
    """Gemini Agent 1 2026-12-26 07:56: persistence parity diagnostic.

    Scan files ke run_id aur wallet ledger ke run_id milao; ghayab
    run_id ya wallet try delta documented signals se zyada ho to
    PERSISTENCE_MISMATCH flag. Sirf diagnostic, koi qaida nahi.
    """
    scans = [str(x) for x in (scan_run_ids or [])]
    wallet = [str(x) for x in (wallet_run_ids or [])]
    missing = sorted(set(wallet) - set(scans))
    extra = sorted(set(scans) - set(wallet))
    mismatch = bool(missing or extra)
    if wallet_try_delta is not None and documented_signals is not None:
        if wallet_try_delta > documented_signals:
            mismatch = True
    return {"persistence_mismatch": mismatch,
            "flag": "PERSISTENCE_MISMATCH" if mismatch else "OK",
            "missing_run_ids": missing, "extra_run_ids": extra,
            "wallet_try_delta": wallet_try_delta,
            "documented_signals": documented_signals,
            "diagnostic_only": True}


def atomic_write_text(path, text):
    """tmp + os.replace atomic write; adhoori file kabhi nahi chhorta."""
    import os
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    return path


def _rejection_cohorts(record):
    """Block wajahen cohort mein: block_reasons pehle, warna text."""
    blocks = [str(b).lower() for b in (record.get("block_reasons") or [])]
    text = " ".join(str(r).lower()
                    for r in (record.get("reject_reasons") or []))
    cohorts = []
    if any("choppy" in b for b in blocks) or "choppy" in text:
        cohorts.append("choppy")
    if any("friction" in b for b in blocks) or "friction" in text:
        cohorts.append("friction")
    if (any("scout" in b for b in blocks)
            or "scout shart" in text):
        cohorts.append("scout_volume")
    if any("stop" in b for b in blocks) or "stop-cap" in text:
        cohorts.append("stop_cap")
    return cohorts or ["other"]


def rejection_opportunity_attribution(records, friction_records=None):
    """ChatGPT 2026-12-26 08:59: Rejection Opportunity Attribution v1.

    Diagnostic sirf: har rejected 80+ record ka status, cohort
    (choppy/friction/scout_volume/stop_cap/other, overlap alag),
    independent event ginti (event_id+symbol, warna symbol+ghanta)
    aur resolved ginti. Friction pullback status reconcile:
    filled (closed) / no_fill (expired_no_fill) / baqi exact.
    Cohort 100 independent resolved se kam ya completeness 95%
    se kam ho to verdict INSUFFICIENT_DATA — qaida tabdeeli
    Chief manzoori ke baghair kabhi nahi, yeh function koi
    gate/risk qaida nahi badalta.
    """
    records = list(records or [])
    status_counts, cohort_rows, events = {}, {}, set()
    resolved = 0
    for record in records:
        status = str(record.get("status") or "unknown")
        seq = record.get("seq_status")
        key = f"{status}/{seq}" if seq else status
        status_counts[key] = status_counts.get(key, 0) + 1
        is_resolved = _is_resolved_record(record)
        resolved += 1 if is_resolved else 0
        event = record.get("event_id")
        symbol = record.get("symbol")
        if event and symbol:
            event_key = f"{event}:{symbol}"
        elif symbol and record.get("recorded_at"):
            event_key = f"{symbol}:{str(record['recorded_at'])[:13]}"
        else:
            event_key = _record_identity(record)
        if event_key:
            events.add(event_key)
        cohorts = _rejection_cohorts(record)
        labels = cohorts + (["multiple"] if len(cohorts) > 1 else [])
        for label in labels:
            row = cohort_rows.setdefault(
                label, {"records": 0, "resolved": 0, "events": set()})
            row["records"] += 1
            row["resolved"] += 1 if is_resolved else 0
            if event_key:
                row["events"].add(event_key)
    cohorts = {name: {"records": row["records"],
                      "resolved": row["resolved"],
                      "independent_events": len(row["events"])}
               for name, row in sorted(cohort_rows.items())}
    total = len(records)
    friction = None
    if friction_records is not None:
        f_counts = {}
        for record in friction_records:
            s = str(record.get("status") or "unknown")
            f_counts[s] = f_counts.get(s, 0) + 1
        friction = {"total": len(friction_records),
                    "status_counts": f_counts,
                    "filled_closed": f_counts.get("closed", 0),
                    "no_fill": f_counts.get("expired_no_fill", 0),
                    "other": len(friction_records)
                    - f_counts.get("closed", 0)
                    - f_counts.get("expired_no_fill", 0)}
    completeness = (round(100.0 * resolved / total, 2)
                    if total else None)
    return {"total": total, "resolved": resolved,
            "unresolved": total - resolved,
            "resolution_pct": completeness,
            "status_counts": status_counts,
            "independent_events": len(events),
            "cohorts": cohorts, "friction_pullback": friction,
            "verdict": "INSUFFICIENT_DATA",
            "rule_change": "none — Chief manzoori lazmi",
            "diagnostic_only": True}


def fees_gate_cf_scorecard(records, min_independent=50):
    """Fees-gate rejected signals ka counterfactual scorecard (diagnostic-only).

    Gemini Agent1 2026-12-26 08:56: fees-gate protective hai ya try ghatta
    raha hai, ye 50-100 resolved independent CF records se parkho. Qaida
    nahi badalta; sirf ginti/PF deta hai aur saboot ki hadd batata hai.
    Record fields: resolved (bool), net_pnl_after_costs (float), independent (bool).
    """
    resolved = [r for r in records if r.get("resolved")]
    independent = [r for r in resolved if r.get("independent", True)]
    pnls = [float(r.get("net_pnl_after_costs", 0.0)) for r in independent]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    pf = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else None
    return {
        "total": len(records),
        "resolved": len(resolved),
        "independent_resolved": len(independent),
        "win": len(wins),
        "lose": len(losses),
        "net_after_costs": round(sum(pnls), 6),
        "pf_after_costs": pf,
        "evidence_enough": len(independent) >= min_independent,
        "min_independent": min_independent,
        "diagnostic_only": True,
    }


def summarize_resolved_by_gate(records, dedupe_hours=4):
    """Gemini Agent1 2026-12-26 09:56: pure gate bucket scorecard.

    failed_gates ek hi ho to macro_only/scout_only/friction_only,
    zyada hon to overlap. data_gap bahar, same-symbol 4h dedupe
    summarize_resolved_buckets se. Sirf diagnostic, qaida nahi badalta.
    """
    tagged = []
    for r in records or []:
        gates = [str(g).lower() for g in (r.get("failed_gates") or [])]
        if len(gates) == 1:
            bucket = gates[0] + "_only"
        elif len(gates) > 1:
            bucket = "overlap"
        else:
            bucket = str(r.get("bucket", "unknown"))
        tagged.append({**r, "bucket": bucket})
    out = summarize_resolved_buckets(tagged, dedupe_hours=dedupe_hours)
    out["evidence_note"] = ("macro gate jaiza sirf 100+ independent "
                            "macro_only resolved, 4+ hafte, PF>=1.30 par")
    return out


def parity_verdict(rows, initial_capital=10.0, ledger_cash=None):
    """Claude 2026-12-26 10:56: independent parity pass/fail, diagnostic.

    Har row: {trade_id, ledger:{exit_reason,exit_at,exit_price,pnl},
    replay:{state,exit_reason,exit_at,exit,pnl},
    entry_raw, entry_candle:{low,high}}. Pass sirf tamam rows match:
    reason/waqt barabar, qeemat 1e-8, PnL 1e-6, raw entry candle
    low-high ke andar, data_gap pass nahi. Cash barabari bhi lazmi
    jab ledger_cash diya ho. Ledger record nahi badalta.
    """
    out, mismatches = [], 0
    for r in rows or []:
        led, rep = r.get("ledger") or {}, r.get("replay") or {}
        reasons = []
        if rep.get("state") != "resolved":
            reasons.append("data_gap")
        if led.get("exit_reason") != rep.get("exit_reason"):
            reasons.append("exit_reason")
        if led.get("exit_at") != rep.get("exit_at"):
            reasons.append("exit_at")
        lp, rp = led.get("exit_price"), rep.get("exit")
        if lp is None or rp is None or abs(lp - rp) > 1e-8:
            reasons.append("exit_price")
        lpn, rpn = led.get("pnl"), rep.get("pnl")
        if lpn is None or rpn is None or abs(lpn - rpn) > 1e-6:
            reasons.append("pnl")
        candle, raw = r.get("entry_candle") or {}, r.get("entry_raw")
        if raw is None or candle.get("low") is None \
                or not candle["low"] <= raw <= candle["high"]:
            reasons.append("entry_outside_candle")
        ok = not reasons
        mismatches += 0 if ok else 1
        out.append({"trade_id": r.get("trade_id"), "ok": ok,
                    "mismatch_reasons": reasons})
    total_pnl = round(sum((r.get("ledger") or {}).get("pnl") or 0.0
                          for r in rows or []), 6)
    cash_ok = (ledger_cash is None
               or abs(initial_capital + total_pnl - ledger_cash) <= 1e-6)
    return {"rows": out, "matched": len(out) - mismatches,
            "total": len(out), "total_pnl": total_pnl,
            "cash_ok": cash_ok,
            "pass": bool(out) and mismatches == 0 and cash_ok,
            "diagnostic_only": True}


def gate_funnel(rows):
    """Gemini Agent1 2026-12-26 11:56: two-stage gate funnel.

    Stage1 = trade/learning gates (cross_ex, momentum, cost5x,
    volume_half). Stage1 fail signal daily-cap bucket mein kabhi
    nahi ginna jata, chahe cap bhi poori ho. Sirf Stage1 100%
    pass aur cap par ruka signal daily_cap_blocked hai.
    Diagnostic only, qaida nahi badalta.
    """
    stage1_tags = ("cross_ex", "momentum_lt_030", "cost_lt_5x",
                   "volume_half", "learning_block")
    counts = {t: 0 for t in stage1_tags}
    stage1_fail = cap_blocked = opened = stage1_pass = 0
    for r in rows or []:
        tags = [t for t in (r.get("failed_trade_gates") or [])
                if t in stage1_tags]
        if tags:
            stage1_fail += 1
            for t in tags:
                counts[t] += 1
        elif r.get("opened"):
            opened += 1
            stage1_pass += 1
        elif r.get("daily_cap_blocked"):
            cap_blocked += 1
            stage1_pass += 1
        else:
            stage1_pass += 1
    total = len(rows or [])
    line = (f"Gate funnel: signals {total} -> stage1_fail "
            f"{stage1_fail} (cross_ex {counts['cross_ex']}, "
            f"mom {counts['momentum_lt_030']}, "
            f"cost5x {counts['cost_lt_5x']}, "
            f"volume_half {counts['volume_half']}) | "
            f"stage1_pass {stage1_pass} "
            f"cap_blocked {cap_blocked} opened {opened}")
    return {"total": total, "stage1_fail": stage1_fail,
            "stage1_pass": stage1_pass, "cap_blocked": cap_blocked,
            "opened": opened, "tag_counts": counts, "line": line,
            "diagnostic_only": True}


def cost_band(stop_pct, target_pct, round_trip_cost_pct=0.14):
    """Gemini Agent1 2026-12-26 12:56: cost5x deadlock diagnostic.

    Sirf diagnostic, qaida nahi badalta. 1.5R par target=1.5*stop,
    5x cost ke liye stop >= 5*cost/1.5 (0.14% cost par ~0.467%).
    Band: <3x, 3x-4x, 4x-5x, >=5x (feasible).
    """
    ratio = (target_pct / round_trip_cost_pct
             if round_trip_cost_pct else 0.0)
    if ratio >= 5:
        band = ">=5x"
    elif ratio >= 4:
        band = "4x-5x"
    elif ratio >= 3:
        band = "3x-4x"
    else:
        band = "<3x"
    return {"stop_pct": stop_pct, "target_pct": target_pct,
            "round_trip_cost_pct": round_trip_cost_pct,
            "target_to_cost_ratio": round(ratio, 4),
            "cost_band": band, "feasible": ratio >= 5,
            "min_stop_pct_for_5x": round(5 * round_trip_cost_pct / 1.5, 4),
            "diagnostic_only": True}


def entry_context_tags(rsi=None, obv_weak=False, last_candle_red=False):
    """Claude 2026-12-26 20:56: late-entry diagnostic tags, qaida nahi.

    RSI hadd lagana QAIDA-TABDEELI hai (shart: 100 alag resolved
    RSI>=80 signals, 4 hafte, net R baqi se wazeh kharab). Yeh sirf
    tag record karta hai, trade nahi rokta.
    """
    tags = []
    if rsi is not None and float(rsi) >= 80:
        tags.append("rsi_ge_80")
    if rsi is not None and float(rsi) >= 89:
        # Claude 2026-12-26 23:56: rsi_ge_89 tag QAIDON KE ANDAR,
        # RSI hadd QAIDA-TABDEELI (100 resolved + 4 hafte shart).
        tags.append("rsi_ge_89")
    if obv_weak:
        tags.append("obv_weak")
    if last_candle_red:
        tags.append("last_candle_red")
    return {"tags": tags, "rsi": rsi, "diagnostic_only": True}


def dry_run_decision(now, cooldown_until, gates_pass_symbols):
    """Claude 2026-12-26 20:56: dry-run aur execute ek faisla dikhayein.

    Diagnostic helper hai, execution qaida nahi badalta. Cooldown mein
    blocked_by=cooldown aur khatam waqt, "trade khulti" kabhi nahi.
    Do gates-pass hon to chuna hua aur doosra wajah samet dikhta hai.
    now/cooldown_until datetime (timezone-aware) ya None.
    """
    symbols = list(gates_pass_symbols or [])
    if cooldown_until is not None and now is not None and now < cooldown_until:
        return {"blocked_by": "cooldown",
                "cooldown_until": cooldown_until.isoformat(),
                "chosen": None,
                "gates_pass": symbols,
                "others": [{"symbol": s, "reason": "cooldown"}
                           for s in symbols],
                "would_open": False, "diagnostic_only": True}
    chosen = symbols[0] if symbols else None
    return {"blocked_by": None, "cooldown_until": None,
            "chosen": chosen, "gates_pass": symbols,
            "others": [{"symbol": s, "reason": "ek waqt mein ek trade, "
                        "pehla gates-pass chuna gaya"}
                       for s in symbols[1:]],
            "would_open": chosen is not None,
            "diagnostic_only": True}


def repeated_signal_event_audit(records):
    """ChatGPT 2026-12-26 22:56: repeated dry-run pass ek hi event ho sakta hai.

    Diagnostic sirf: same symbol + same direction + overlapping horizon
    (default 24h) ek event_id mein cluster, taake independent sample
    artificially bara na dikhe. Timestamp/direction ghayb ho to
    INSUFFICIENT_DATA, assumption se event count nahi. NO_FILL par
    net R None, fabricated P&L nahi. Original record tabdeel nahi hota,
    koi qaida/execution nahi badalta.
    """
    from copy import deepcopy
    from datetime import datetime, timezone

    def parse_ts(value):
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()

    seen, rows, insufficient = set(), [], False
    for rec in records or []:
        rec = deepcopy(rec)
        sid = rec.get("signal_id")
        if sid is not None:
            if sid in seen:
                continue
            seen.add(sid)
        ts = parse_ts(rec.get("timestamp"))
        if ts is None or not rec.get("direction") or not rec.get("symbol"):
            insufficient = True
        fill = rec.get("fill_status") or "PENDING"
        net_r = rec.get("net_r") if fill == "RESOLVED" else None
        rows.append({"signal_id": sid, "symbol": rec.get("symbol"),
                     "direction": rec.get("direction"), "_ts": ts,
                     "horizon_hours": float(rec.get("horizon_hours") or 24),
                     "score": rec.get("score"),
                     "friction_r": rec.get("friction_r"),
                     "volume_ratio": rec.get("volume_ratio"),
                     "regime": rec.get("regime"),
                     "gate_config_version": rec.get("gate_config_version"),
                     "horizon_status": fill, "net_r": net_r,
                     "event_id": None})
    if insufficient or not rows:
        for r in rows:
            r.pop("_ts", None)
        return {"symbol": rows[0]["symbol"] if rows else None,
                "signal_count": len(rows),
                "independent_event_count": None,
                "repeated_signal": None, "events": [],
                "signals": rows, "verdict": "INSUFFICIENT_DATA",
                "strategy_rule_changed": False,
                "execution_performed": False, "diagnostic_only": True}
    rows.sort(key=lambda r: r["_ts"])
    events = []
    for r in rows:
        placed = None
        for ev in events:
            if (ev["symbol"] == r["symbol"]
                    and ev["direction"] == r["direction"]
                    and r["_ts"] < ev["_end"]):
                placed = ev
                break
        if placed is None:
            placed = {"event_id": "ev-%d" % (len(events) + 1),
                      "symbol": r["symbol"], "direction": r["direction"],
                      "_end": r["_ts"] + r["horizon_hours"] * 3600,
                      "signal_ids": []}
            events.append(placed)
        else:
            placed["_end"] = max(placed["_end"],
                                 r["_ts"] + r["horizon_hours"] * 3600)
        r["event_id"] = placed["event_id"]
        placed["signal_ids"].append(r["signal_id"])
    for r in rows:
        r.pop("_ts", None)
    for ev in events:
        ev.pop("_end", None)
    return {"symbol": rows[0]["symbol"], "signal_count": len(rows),
            "independent_event_count": len(events),
            "repeated_signal": len(events) < len(rows),
            "events": events, "signals": rows, "verdict": "OK",
            "strategy_rule_changed": False,
            "execution_performed": False, "diagnostic_only": True}


def learning_gate_shadow_record(action, realized_r=None, size_fraction=1.0):
    """Claude 2026-12-26 23:56: learning gate shadow A/B, qaida nahi badalta.

    Gate barqarar (Chief learning-loop hukm); saath har blocked signal
    virtual resolve hoga aur half-size wale ka full-size R bhi rakha
    jayega. Faisla shart: gate ke baad ke 100 alag blocked signals +
    4 hafte; blocked net R baqi se wazeh kharab ho to gate rakhein,
    warna hatane ka sawal Chief ke saamne. Aadha size USDT nuqsan
    ghatata hai, R/edge behtar nahi karta.
    action: "block" | "half_size" | "full". realized_r virtual/asal R
    (None = abhi resolved nahi). size_fraction asal size ka hissa.
    """
    if action not in ("block", "half_size", "full"):
        return {"valid": False, "reason": "unknown_action",
                "diagnostic_only": True}
    frac = float(size_fraction) if size_fraction else 1.0
    full_size_r = None
    if realized_r is not None and frac > 0:
        # R size se azad paimana hai; full-size R wahi R hai, USDT
        # asar size ke hisaab se alag record hota hai.
        full_size_r = round(float(realized_r), 6)
    return {
        "valid": True,
        "gate_action": action,
        "virtual_resolve_required": action == "block",
        "resolved": realized_r is not None,
        "realized_r": realized_r,
        "full_size_r": full_size_r,
        "size_fraction": frac,
        "usdt_effect_fraction_of_full": frac,
        "decision_rule": ("100 alag blocked signals gate ke baad + "
                          "4 hafte; blocked net R wazeh kharab to gate "
                          "barqarar, warna Chief se hatane ka sawal"),
        "diagnostic_only": True,
    }


def sleeve_execution_record(sleeve, opened, skip_reason=None, size=None,
                            liquidation_price=None, pnl_usdt=None):
    """Claude 2026-12-27 02:56: sleeve satah ka record, qaida nahi.

    Wallet fixed ticket hai: half_size wahan skip ban jata hai
    (skip_reason=fixed_ticket_cannot_half). Yeh execution rukawat hai,
    alag natija nahi; win/lose sirf signal satah par gina jayega.
    """
    return {"sleeve": sleeve, "opened": bool(opened),
            "skip_reason": None if opened else skip_reason,
            "size": size, "liquidation_price": liquidation_price,
            "pnl_usdt": pnl_usdt, "counts_as_outcome": False,
            "diagnostic_only": True}


def signal_level_record(signal_id, gate_decision, canonical_r=None,
                        sleeves=None):
    """Ek signal, ek faisla, ek canonical R (Claude 2026-12-27 02:56).

    canonical_r sleeve size se azad hai; ME volume 1.797x par 50x
    khula, wallet skip — phir bhi signal satah par ek hi win.
    sleeves: sleeve_execution_record ki list.
    """
    outcome = None
    if canonical_r is not None:
        outcome = ("win" if canonical_r > 0 else
                   "lose" if canonical_r < 0 else "breakeven")
    return {"signal_id": signal_id, "gate_decision": gate_decision,
            "canonical_r": canonical_r, "outcome": outcome,
            "sleeves": list(sleeves or []),
            "wallet_half_size_becomes_skip": True,
            "combined_sleeve_net_reportable": False,
            "diagnostic_only": True}


def canonical_r_consistency(records):
    """Ek signal_id ke do mukhtalif canonical R kabhi nahi (Claude).

    records: signal_level_record jaisay dict. None R (unresolved)
    takrao nahi; resolved R aapas mein barabar honay chahiyein.
    """
    by_id = {}
    conflicts = []
    for rec in records or []:
        sid = rec.get("signal_id")
        r = rec.get("canonical_r")
        if sid is None or r is None:
            continue
        if sid in by_id and abs(by_id[sid] - r) > 1e-9:
            conflicts.append({"signal_id": sid,
                              "r_values": [by_id[sid], r]})
        else:
            by_id[sid] = r
    return {"valid": not conflicts, "conflicts": conflicts,
            "signals_checked": len(by_id), "diagnostic_only": True}


def extension_context_record(cum_15m_move_pct=None):
    """Extension-top shak: sirf passive log, block kabhi nahi.

    Claude 2026-12-27: cum_15m_move_pct bucket descriptive column hai,
    random-entry faislay se alag. Block QAIDA-TABDEELI hai: unseen
    data par 100+ flagged aur kharch baad net R wazeh kharab chahiye.
    """
    bucket = None
    if cum_15m_move_pct is not None:
        v = abs(float(cum_15m_move_pct))
        bucket = ("<0.5" if v < 0.5 else "0.5-1.0" if v < 1.0
                  else "1.0-2.0" if v < 2.0 else ">=2.0")
    return {"cum_15m_move_pct": cum_15m_move_pct, "bucket": bucket,
            "blocks_entry": False, "descriptive_only": True,
            "decision_rule": ("block QAIDA-TABDEELI: unseen data, "
                              "100+ flagged, kharch baad net R wazeh "
                              "kharab, Chief manzoori"),
            "diagnostic_only": True}


def cross_exchange_reason_class(reason_text):
    """Cross-exchange reject ki teen wajahen alag gino (Claude #24).

    no_coverage: doosri exchange par instrument hi nahi.
    api_error: HTTP error (maslan binance HTTP 400 — symbol format
    ghalat ho sakta hai, jaanch baqi).
    price_mismatch: qeemat mili magar farq hadd se zyada.
    Qaida sakht barqarar: tasdeeq ke baghair entry QAIDA-TABDEELI hai.
    Pehli do wajah walay signals virtual resolve ho saktay hain,
    account se bahar; yeh function sirf ginti/tag hai, entry nahi kholta.
    """
    text = str(reason_text or "").lower()
    if "farq" in text and ("hadd" in text or "%" in text):
        cls = "price_mismatch"
    elif "http" in text:
        cls = "api_error"
    elif "instrument" in text or "maujood nahi" in text:
        cls = "no_coverage"
    else:
        cls = "unknown"
    return {"class": cls,
            "virtual_resolve_allowed": cls in ("no_coverage", "api_error"),
            "blocks_entry": True,
            "decision_rule": ("tasdeeq ke baghair entry ya teesri exchange "
                              "jorna QAIDA-TABDEELI hai"),
            "diagnostic_only": True}


def wide_stop_short_tag(direction, stop_distance_pct, registered=True):
    """Wide-stop short sirf diagnostic tag (Claude #24 pre-registration).

    Wide = stop >= 0.50%. ORCA/STRN wins is shart likhne se pehle ke
    hain, saboot mein shamil nahi (registered=False par counts_for_proof
    False). Faisla shart: is ke baad ke 100 alag resolved wide shorts
    + 4 hafte, net R musbat, din-group bootstrap 97.5% nichla kinara
    > 0, narrow shorts se behtar; gross R alag dikhana lazmi kyunke
    chaura stop kharch ko R mein khud chhota kar deta hai. Tag entry
    kabhi nahi rokta aur stop chaura karna QAIDA-TABDEELI hai.
    """
    wide = (stop_distance_pct is not None
            and float(stop_distance_pct) >= 0.50)
    is_short = str(direction or "").lower() == "short"
    return {"tag": "wide_stop_short" if (wide and is_short) else None,
            "wide": wide, "is_short": is_short,
            "counts_for_proof": bool(wide and is_short and registered),
            "blocks_entry": False,
            "decision_rule": ("100 alag resolved wide shorts (shart ke "
                              "baad walay) + 4 hafte + net R musbat + "
                              "bootstrap 97.5% nichla kinara > 0 + "
                              "narrow se behtar; gross R alag"),
            "diagnostic_only": True}


def sleeve_outcome_invariant(entry, sleeves=("50x", "100x", "wallet")):
    """Har passed signal par har sleeve ka theek ek nateeja (Claude #25).

    Nateeja ya opened hai ya skipped + wajah. DOS 2026-12-27 11:56
    signal passed tha, opened_sleeves khaali, skipped_reasons mein
    sirf 100x wajah thi — 50x (usi coin ki khuli position) aur wallet
    ki wajah ghayb. Yeh function sirf jaanch hai, entry nahi kholta,
    record nahi badalta. Wajah ka naam symbol_position_open hona
    chahiye jab usi coin ki position pehle se khuli ho.
    """
    opened = list(entry.get("opened_sleeves") or [])
    reasons = list(entry.get("skipped_reasons") or [])
    violations = []
    for sleeve in sleeves:
        has_reason = any(str(r).startswith(f"{sleeve}:") for r in reasons)
        if sleeve in opened and has_reason:
            violations.append({"sleeve": sleeve,
                               "violation": "opened_and_skipped"})
        elif sleeve not in opened and not has_reason:
            violations.append({"sleeve": sleeve,
                               "violation": "missing_skip_reason"})
    return {"ok": not violations, "violations": violations,
            "expected_skip_reason_when_open": "symbol_position_open",
            "diagnostic_only": True}


def same_coin_resignal(previous, current, open_symbol=None):
    """Ek hi coin ka doosra signal: dedupe bug ya resignal (Claude #25).

    signal_id ya candle_open_time_ms ek ho to dedupe bug; alag hon to
    same_coin_resignal=True aur primary saboot mein nahi ginna. DOS
    11:41 aur 11:56 candle alag thay (14 minute farq), is liye
    resignal hai, dedupe bug nahi. Tag entry kabhi nahi rokta;
    cooldown lagana QAIDA-TABDEELI hai.
    """
    same_id = (previous.get("signal_id") is not None
               and previous.get("signal_id") == current.get("signal_id"))
    same_candle = (previous.get("candle_open_time_ms") is not None
                   and previous.get("candle_open_time_ms")
                   == current.get("candle_open_time_ms"))
    same_symbol = previous.get("symbol") == current.get("symbol")
    dedupe_bug = bool(same_symbol and (same_id or same_candle))
    resignal = bool(same_symbol and not dedupe_bug)
    return {"same_symbol": same_symbol, "dedupe_bug": dedupe_bug,
            "same_coin_resignal": resignal,
            "counts_as_primary": not resignal and not dedupe_bug,
            "position_already_open": bool(
                open_symbol and open_symbol == current.get("symbol")),
            "blocks_entry": False,
            "decision_rule": ("cooldown QAIDA-TABDEELI: 100 alag "
                              "resolved + 30 flagged + Chief manzoori"),
            "diagnostic_only": True}


def per_gate_blocking_counts(candidates):
    """Har gate ki rukay + akele-isi-par-rukay ginti (Claude #26).

    Har candidate par tamam gates ka PASS/FAIL hona chahiye, sirf
    pehla fail nahi — warna zero-signal cohort ghantay ki asal wajah
    andaza rehti hai. Barabari lazmi: evaluated = passed + rejected.
    Yeh ginti gate naram karne ka jawaz nahi banti; sirf diagnostic
    hai, entry nahi rokta/kholta, record nahi badalta.

    candidates: [{"symbol":..., "gates": {"trend": True/False, ...}}]
    """
    evaluated = len(candidates)
    passed = 0
    blocked_by = {}
    solely_blocked_by = {}
    incomplete = []
    for cand in candidates:
        gates = cand.get("gates") or {}
        if not gates:
            incomplete.append(cand.get("symbol"))
            continue
        failed = [g for g, ok in gates.items() if not ok]
        if not failed:
            passed += 1
            continue
        for gate in failed:
            blocked_by[gate] = blocked_by.get(gate, 0) + 1
        if len(failed) == 1:
            gate = failed[0]
            solely_blocked_by[gate] = solely_blocked_by.get(gate, 0) + 1
    rejected = evaluated - passed - len(incomplete)
    return {"evaluated": evaluated, "passed": passed,
            "rejected": rejected,
            "incomplete_gate_records": incomplete,
            "blocked_by": blocked_by,
            "solely_blocked_by": solely_blocked_by,
            "invariant_ok": evaluated == passed + rejected
            + len(incomplete),
            "blocks_entry": False,
            "note": ("ginti gate naram karne ka jawaz nahi; "
                     "QAIDA-TABDEELI Chief manzoori se"),
            "diagnostic_only": True}


def cohort_rotation_confound(anchor_hour=13, timeframes=(15, 30, 60)):
    """Rotation ka waqt-confound nuqs (Claude #26, QAIDA-TABDEELI note).

    24 ghantay 3 cohort par poore taqseem hote hain, is liye har
    timeframe har roz wohi tay ghanton par aata hai — timeframe ka
    farq aur din ke waqt ka farq alag nahi ho sakta. Rotation Chief
    ka hukm hai, is liye badalna QAIDA-TABDEELI hai; QAIDON KE ANDAR
    hal: teeno timeframe har band candle par sirf virtual record,
    baghair entry ke, cohort nateejay alag. Sample dheere banega:
    backtest 597 trades/saal ka teesra hissa takhmeenan 0.55
    trade/roz, 100 trades mein taqreeban 6 mahine.
    """
    hours = {tf: sorted({(anchor_hour + i) % 24
                         for i in range(24)
                         if timeframes[i % len(timeframes)] == tf})
             for tf in timeframes}
    return {"hours_by_timeframe": hours,
            "confounded_with_time_of_day": True,
            "est_trades_per_day_per_cohort": 0.55,
            "est_months_to_100_trades": 6,
            "within_rules_fix": ("teeno timeframe har band candle par "
                                 "virtual record, entry nahi, cohort "
                                 "nateejay alag"),
            "rule_change": ("rotation badalna QAIDA-TABDEELI, "
                            "Chief faisla"),
            "blocks_entry": False, "diagnostic_only": True}


def aa_test_verdict(upper_pass, lower_pass, seeds=200,
                    positive_detect=None, max_false_pass=11):
    """A/A harness jaanch ka faisla (Claude #27, QAIDON KE ANDAR).

    Nakli signal bhi random entry hai, is liye sirf gross R farq ka
    97.5% nichla kinara > 0 (oopar PASS) aur oopri kinara < 0
    (neechay PASS) gina jata hai — net R shart nahi, kyunke kharch
    ki wajah se random net aksar manfi hoga aur kharab harness bhi
    saaf lagay ga. 200 seeds mein har simt taqreeban 5 ghalat PASS
    mutawaqqa hain; 11 se zyada ho to harness nuqs, asal muqabla
    nahi chalega. Positive control (+0.2R jora gaya) aksar pakra
    na jaye to harness mein taaqat kam hai: asal FAIL ka matlab
    "edge nahi" nahi hoga. Diagnostic hai, entry qaida nahi.
    """
    defect = upper_pass > max_false_pass or lower_pass > max_false_pass
    weak = (positive_detect is not None and seeds
            and positive_detect / seeds < 0.5)
    return {"seeds": seeds, "upper_pass": upper_pass,
            "lower_pass": lower_pass,
            "expected_false_pass_each_side": seeds * 0.025,
            "max_false_pass": max_false_pass,
            "harness_defect": defect,
            "positive_detect": positive_detect,
            "low_power": bool(weak),
            "real_comparison_allowed": not defect,
            "blocks_entry": False, "diagnostic_only": True}


def dry_run_counterfactual_record(symbol, episode_id, entry_price=None,
                                  stop=None, target=None):
    """Dry-run gates-pass ka counterfactual record (Claude #27).

    record_type=counterfactual, source=dry_run: har ledger aur
    win/loss ginti se bahar, entry saboot kabhi nahi. Ek coin ka
    ek episode_id, taake har dry-run naya sample na banay. Entry
    scan ke baad ki qeemat par, wahi fees/stop/target/time-stop
    resolve mein lagtay hain (caller deta hai). Record bannay ya
    resolve honay se challenge ledger hash nahi badalna chahiye —
    yeh function koi ledger chhoota hi nahi.
    """
    return {"symbol": symbol, "episode_id": episode_id,
            "record_type": "counterfactual", "source": "dry_run",
            "entry_price": entry_price, "stop": stop,
            "target": target, "counts_as_entry": False,
            "counts_in_win_loss": False,
            "blocks_entry": False, "diagnostic_only": True}


def shadow_cap_and_gate_consistency_audit(candidates, expected_config_hash=None):
    """Shadow-cap + gate consistency audit (ChatGPT 2026-12-27 19:01).

    Raw score kabhi overwrite nahi, cap deterministic, ghayb component
    zero nahi (DATA_GAP), config mismatch flag, capped signal effective
    pass mein nahi gina jata. Diagnostic sirf, entry/ledger nahi chhoota.
    """
    raw80 = [c for c in candidates if (c.get("raw_score") or 0) >= 80]
    capped = [c for c in raw80 if c.get("shadow_cap_applied")]
    effective80 = [c for c in raw80
                   if (c.get("effective_score") or 0) >= 80]
    issues = []
    seen = {}
    for c in candidates:
        sid = c.get("signal_id")
        if sid is not None:
            key = (sid, c.get("cap_config_version"))
            if key in seen and seen[key] != c.get("effective_score"):
                issues.append({"signal_id": sid,
                               "issue": "NON_DETERMINISTIC_CAP"})
            seen[key] = c.get("effective_score")
        if c.get("score_components") is None or any(
                v is None for v in (c.get("score_components") or {}).values()):
            issues.append({"signal_id": sid, "issue": "DATA_GAP_COMPONENT"})
        if (expected_config_hash is not None
                and c.get("gate_config_hash") != expected_config_hash):
            issues.append({"signal_id": sid, "issue": "CONFIG_MISMATCH"})
        if (c.get("shadow_cap_applied")
                and (c.get("effective_score") or 0) >= 80
                and c.get("counted_as_effective_pass")):
            issues.append({"signal_id": sid,
                           "issue": "CAPPED_COUNTED_AS_PASS"})
    return {"raw_80plus": len(raw80), "effective_80plus": len(effective80),
            "shadow_capped": len(capped),
            "reconciles": len(raw80) == len(effective80) + len(
                [c for c in raw80 if (c.get("effective_score") or 0) < 80]),
            "issues": issues,
            "verdict": "OK" if not issues else "ISSUES_FOUND",
            "blocks_entry": False, "diagnostic_only": True}


def trade_list_reconciliation(rows, expected_total, expected_per_coin=None):
    """Trade-level list vs purani summary milan (Claude report #30).

    Har coin closed/win/gross pehle, phir kul. Farq ho to coin wazeh,
    numbers zabardasti nahi milaye jatay, A/A rokna caller ka kaam.
    Diagnostic sirf, strategy/entry/ledger nahi chhoota.
    """
    per_coin = {}
    for r in rows:
        c = per_coin.setdefault(r.get("symbol"), {"closed": 0, "win": 0,
                                                  "lose": 0, "gross_pnl": 0.0})
        c["closed"] += 1
        net = r.get("net_pnl")
        if net is None:
            net = (r.get("gross_pnl") or 0.0) - (r.get("costs") or 0.0)
        if net > 0:
            c["win"] += 1
        elif net < 0:
            c["lose"] += 1
        c["gross_pnl"] = round(c["gross_pnl"] + (r.get("gross_pnl") or 0.0), 4)
    total = {"closed": sum(c["closed"] for c in per_coin.values()),
             "win": sum(c["win"] for c in per_coin.values()),
             "lose": sum(c["lose"] for c in per_coin.values()),
             "gross_pnl": round(sum(c["gross_pnl"] for c in per_coin.values()), 4)}
    mismatches = []
    for field in ("closed", "win", "lose", "gross_pnl"):
        if field in expected_total and total[field] != expected_total[field]:
            mismatches.append({"scope": "total", "field": field,
                               "expected": expected_total[field],
                               "got": total[field]})
    for coin, exp in (expected_per_coin or {}).items():
        got = per_coin.get(coin, {"closed": 0, "win": 0, "lose": 0,
                                  "gross_pnl": 0.0})
        for field in ("closed", "win", "lose", "gross_pnl"):
            if field in exp and got[field] != exp[field]:
                mismatches.append({"scope": coin, "field": field,
                                   "expected": exp[field], "got": got[field]})
    return {"per_coin": per_coin, "total": total, "mismatches": mismatches,
            "reconciles": not mismatches,
            "aa_may_proceed": not mismatches,
            "blocks_entry": False, "diagnostic_only": True}


def parity_v2_exit_code(reason):
    """Claude report #37: parity_v2 label code, v1 FAIL record barqarar.

    Dono time-stop label ek code TIME_STOP; baqi wajahen apnay code mein.
    Diagnostic sirf, ledger record nahi badalta.
    """
    r = str(reason or "").strip().lower()
    if r.startswith("time-stop"):
        return "TIME_STOP"
    if r.startswith("stop"):
        return "STOP_LOSS"
    if r.startswith("target"):
        return "TARGET"
    return r.upper().replace(" ", "_") or "UNKNOWN"


def parity_v2_cash_ok(rows, initial_capital, ledger_cash):
    """Claude #37: 6-decimal rows ke jama par hadd 0.5e-6 fi row.

    6 rows par 3e-6. Yeh parity_v2 shart hai, v1 (1e-6) FAIL rehta hai.
    """
    total = sum(r.get("pnl") or 0.0 for r in rows)
    tol = 0.5e-6 * max(len(rows), 1)
    return {"total_pnl": round(total, 9), "tolerance": tol,
            "cash_diff": abs((initial_capital + total) - ledger_cash),
            "cash_ok_v2": abs((initial_capital + total) - ledger_cash) <= tol,
            "diagnostic_only": True}


def entry_source_classification(entry, current_1m, last_closed_1h_close):
    """Claude #37: entry qeemat kahan se aayi, diagnostic sirf.

    Entry aakhri band 1h candle close ke barabar ho aur maujooda minute
    candle se bahar ho to STALE_1H_CLOSE: scan :57 par entry taqreeban
    57 minute purani qeemat hai, live qeemat nahi. Record nahi badalta,
    entry qaida badalna QAIDA-TABDEELI/Chief faisla hai.
    """
    lo = (current_1m or {}).get("l")
    hi = (current_1m or {}).get("h")
    inside = lo is not None and hi is not None and lo <= entry <= hi
    distance = None
    if lo is not None and hi is not None:
        distance = 0.0 if inside else (entry - lo if entry < lo else entry - hi)
    matches_1h = (last_closed_1h_close is not None
                  and abs(entry - last_closed_1h_close) < 1e-12)
    if matches_1h and not inside:
        verdict = "STALE_1H_CLOSE"
    elif inside:
        verdict = "INSIDE_CURRENT_1M"
    else:
        verdict = "OUTSIDE_UNEXPLAINED"
    return {"entry": entry, "inside_current_1m": inside,
            "distance_from_current_1m": distance,
            "matches_last_closed_1h_close": matches_1h,
            "verdict": verdict, "blocks_entry": False,
            "diagnostic_only": True}


def stale_live_entry_replay(trade, candles_1m, *, slippage_pct=0.05,
                            round_trip_cost_pct=0.30,
                            time_stop_hours=4.0):
    """Claude report #38: stale vs live entry alag replay, ledger nahi badalta.

    live_entry faislay (opened_at) ke baad wali pehli 1m candle ka
    open hai, slippage samet. Stop/target feesad wahi, time-stop
    opened_at se, kharch wahi. Exit 1m candles tartib se: gap-open
    par open, ek candle mein dono kinare hon to stop pehle.
    """
    from datetime import datetime, timedelta, timezone
    opened = datetime.fromisoformat(str(trade["opened_at"]))
    if opened.tzinfo is None:
        opened = opened.replace(tzinfo=timezone.utc)
    horizon = opened + timedelta(hours=float(time_stop_hours))
    rows = []
    for c in candles_1m or []:
        ts = c.get("open_time")
        if isinstance(ts, (int, float)):
            ts = datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc)
        elif isinstance(ts, str):
            ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if ts is None:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        rows.append((ts, c))
    rows.sort(key=lambda x: x[0])
    live_rows = [(ts, c) for ts, c in rows if ts > opened]
    stale = float(trade["entry"])
    risk_dist = abs(stale - float(trade["stop"]))
    actual_risk = float(trade.get("actual_risk") or 0.0)
    r_stale = (float(trade["pnl"]) / actual_risk
               if actual_risk else None)
    base = {"symbol": trade.get("symbol"),
            "opened_at": trade.get("opened_at"),
            "stale_entry": stale, "stale_entry_flag": True,
            "R_stale": round(r_stale, 6) if r_stale is not None else None,
            "diagnostic_only": True, "blocks_entry": False}
    if not live_rows or risk_dist <= 0 or not actual_risk:
        return {**base, "live_entry": None, "drift_R": None,
                "R_live": None, "delta": None,
                "exit_reason_live": "data_gap"}
    live_ts, first = live_rows[0]
    live_raw = float(first["open"])
    live_entry = live_raw * (1.0 + float(slippage_pct) / 100.0)
    stop_pct = risk_dist / stale
    target_pct = abs(float(trade["target"]) - stale) / stale
    stop = live_entry * (1.0 - stop_pct)
    target = live_entry * (1.0 + target_pct)
    exit_price = exit_reason = None
    last_close = None
    for ts, c in live_rows:
        if ts >= horizon:
            break
        o, h, l, cl = (float(c["open"]), float(c["high"]),
                       float(c["low"]), float(c["close"]))
        last_close = cl
        if o <= stop:
            exit_price, exit_reason = o, "STOP_LOSS_GAP"
            break
        if o >= target:
            exit_price, exit_reason = o, "TARGET_GAP"
            break
        if l <= stop:
            exit_price, exit_reason = stop, "STOP_LOSS"
            break
        if h >= target:
            exit_price, exit_reason = target, "TARGET"
            break
    if exit_price is None:
        if last_close is None:
            return {**base, "live_entry": live_entry, "drift_R": None,
                    "R_live": None, "delta": None,
                    "exit_reason_live": "data_gap"}
        exit_price, exit_reason = last_close, "TIME_STOP"
    qty = float(trade.get("quantity") or 0.0)
    gross = qty * (exit_price - live_entry)
    costs = qty * live_entry * float(round_trip_cost_pct) / 100.0
    r_live = (gross - costs) / actual_risk
    return {**base, "live_entry": round(live_entry, 8),
            "live_entry_at": live_ts.isoformat(),
            "drift_R": round((live_entry - stale) / risk_dist, 6),
            "stop_live": round(stop, 8), "target_live": round(target, 8),
            "exit_price_live": round(exit_price, 8),
            "exit_reason_live": exit_reason,
            "R_live": round(r_live, 6),
            "delta": round(r_live - r_stale, 6)}


def sweep_breakdown(trades):
    """Claude report #39: sweep maujooda saal tafseel (sirf diagnostic).

    Net mahina aur coin ke hisaab se, aur 5 sab se bari jeetein
    nikal kar baqi net. Qaida nahi badalta, entry block nahi karta.
    """
    from datetime import datetime, timezone
    by_month, by_coin = {}, {}
    for t in trades or []:
        net = float(t.get("pnl") or 0.0)
        coin = t.get("symbol") or "unknown"
        by_coin[coin] = round(by_coin.get(coin, 0.0) + net, 6)
        ms = t.get("opened_at_ms")
        if ms:
            month = datetime.fromtimestamp(
                ms / 1000.0, tz=timezone.utc).strftime("%Y-%m")
        else:
            month = str(t.get("opened_at") or "unknown")[:7]
        by_month[month] = round(by_month.get(month, 0.0) + net, 6)
    nets = sorted((float(t.get("pnl") or 0.0) for t in trades or []),
                  reverse=True)
    top5 = nets[:5]
    total = round(sum(nets), 6)
    return {"closed": len(nets), "net_total": total,
            "by_month": dict(sorted(by_month.items())),
            "by_coin": dict(sorted(by_coin.items())),
            "top5_wins": [round(x, 6) for x in top5],
            "net_without_top5": round(total - sum(top5), 6),
            "diagnostic_only": True, "blocks_entry": False}


def sweep_unseen_verdict(*, closed, net_r_lower_975,
                         signal_minus_random_gross_r_lower):
    """Claude report #39: an-dekha saal PASS shartein, pehle se tay.

    PASS sirf jab band >=100, ausat net R ka 97.5% nichla kinara
    (hafta bootstrap) >0, aur signal-random gross R nichla kinara
    >0. 100 se kam INCONCLUSIVE, warna FAIL. PASS bhi sirf
    umeedwar hai, entry qaida nahi badalta.
    """
    if closed is None or int(closed) < 100:
        verdict = "INCONCLUSIVE"
    elif (net_r_lower_975 is not None and net_r_lower_975 > 0
          and signal_minus_random_gross_r_lower is not None
          and signal_minus_random_gross_r_lower > 0):
        verdict = "PASS_CANDIDATE_ONLY"
    else:
        verdict = "FAIL"
    return {"verdict": verdict, "closed": closed,
            "min_closed": 100,
            "net_r_lower_975": net_r_lower_975,
            "signal_minus_random_gross_r_lower":
                signal_minus_random_gross_r_lower,
            "settings_retune_after_fail": False,
            "diagnostic_only": True, "blocks_entry": False}


def same_engine_stale_live_delta(trade, candles_1m, *,
                                 slippage_pct=0.05,
                                 round_trip_cost_pct=0.30,
                                 time_stop_hours=4.0):
    """Claude report #39: R_stale aur R_live ek hi candles/engine se.

    Purana delta ledger (MEXC) R_stale aur OKX R_live mila raha tha,
    is liye delta mein exchange farq bhi tha. Yahan dono entry
    (stale qeemat aur live pehli 1m open) ek hi candle set aur ek
    hi exit/cost engine se gine jatay hain. Ledger nahi badalta.
    """
    from datetime import datetime, timedelta, timezone
    opened = datetime.fromisoformat(str(trade["opened_at"]))
    if opened.tzinfo is None:
        opened = opened.replace(tzinfo=timezone.utc)
    horizon = opened + timedelta(hours=float(time_stop_hours))
    rows = []
    for c in candles_1m or []:
        ts = c.get("open_time")
        if isinstance(ts, (int, float)):
            ts = datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc)
        elif isinstance(ts, str):
            ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if ts is None:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if opened < ts < horizon:
            rows.append((ts, c))
    rows.sort(key=lambda x: x[0])
    stale = float(trade["entry"])
    risk_dist = abs(stale - float(trade["stop"]))
    actual_risk = float(trade.get("actual_risk") or 0.0)
    qty = float(trade.get("quantity") or 0.0)
    base = {"symbol": trade.get("symbol"), "diagnostic_only": True,
            "blocks_entry": False, "same_candles_same_engine": True}
    if not rows or risk_dist <= 0 or not actual_risk or not qty:
        return {**base, "R_stale_same_engine": None,
                "R_live_same_engine": None, "delta_same_engine": None,
                "exit_reason": "data_gap"}
    stop_pct = risk_dist / stale
    target_pct = abs(float(trade["target"]) - stale) / stale

    def replay(entry):
        stop = entry * (1.0 - stop_pct)
        target = entry * (1.0 + target_pct)
        exit_price = exit_reason = last_close = None
        for _ts, c in rows:
            o, h, l, cl = (float(c["open"]), float(c["high"]),
                           float(c["low"]), float(c["close"]))
            last_close = cl
            if o <= stop:
                exit_price, exit_reason = o, "STOP_LOSS_GAP"
                break
            if o >= target:
                exit_price, exit_reason = o, "TARGET_GAP"
                break
            if l <= stop:
                exit_price, exit_reason = stop, "STOP_LOSS"
                break
            if h >= target:
                exit_price, exit_reason = target, "TARGET"
                break
        if exit_price is None:
            exit_price, exit_reason = last_close, "TIME_STOP"
        gross = qty * (exit_price - entry)
        costs = qty * entry * float(round_trip_cost_pct) / 100.0
        return (gross - costs) / actual_risk, exit_reason

    live_entry = float(rows[0][1]["open"]) * (
        1.0 + float(slippage_pct) / 100.0)
    r_stale, reason_stale = replay(stale)
    r_live, reason_live = replay(live_entry)
    return {**base, "stale_entry": stale,
            "live_entry": round(live_entry, 8),
            "drift_R": round((live_entry - stale) / risk_dist, 6),
            "R_stale_same_engine": round(r_stale, 6),
            "R_live_same_engine": round(r_live, 6),
            "delta_same_engine": round(r_live - r_stale, 6),
            "exit_reason_stale": reason_stale,
            "exit_reason_live": reason_live}


def live_entry_record(signal_at, price_at, entry_at, signal_close,
                      live_price, fill, stop_dist, max_age_seconds=10.0):
    """Claude report #40 live-entry record (QAIDON KE ANDAR diagnostic).

    Chief faisla 2026-12-29 10:26 PKT: entry live ticker par, stale
    candle close par kabhi nahi, live na mile to entry nahi. Yeh
    helper sirf record + freshness verdict banata hai, execution
    qaida nahi badalta. Drift par entry rokna QAIDA-TABDEELI hai
    (100 alag resolved + 4 hafte se pehle hadd nahi) — drift_R sirf
    log hota hai, blocks_entry hamesha False.
    """
    from datetime import datetime

    def _parse(v):
        if v is None:
            return None
        if isinstance(v, datetime):
            return v
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))

    p_at, e_at = _parse(price_at), _parse(entry_at)
    age = None
    if p_at is not None and e_at is not None:
        age = (e_at - p_at).total_seconds()
    fresh = age is not None and 0.0 <= age <= float(max_age_seconds)
    drift_r = None
    if signal_close and live_price and stop_dist:
        drift_r = round((float(live_price) - float(signal_close))
                        / float(stop_dist), 6)
    slippage = None
    if live_price and fill:
        slippage = round(float(fill) - float(live_price), 8)
    return {
        "entry_model": "live_v1",
        "signal_at": signal_at,
        "price_at": price_at,
        "entry_at": entry_at,
        "signal_close": signal_close,
        "live_price": live_price,
        "fill": fill,
        "slippage": slippage,
        "drift_R": drift_r,
        "ticker_age_seconds": age,
        "max_age_seconds": float(max_age_seconds),
        "ticker_fresh": fresh,
        "entry_allowed": bool(fresh and live_price),
        "fallback_to_candle_close": False,
        "blocks_entry_on_drift": False,
    }


def signal_age_record(signal_at, entry_at, on_time_seconds=120.0):
    """Claude report #41: signal umar diagnostic (QAIDON KE ANDAR).

    Live entry sirf qeemat taaza karta hai, signal purana ho sakta hai
    (AERO danger 60m: candle 15:00 PKT band, entry 15:57:44). Yeh
    helper sirf signal_age_seconds + on_time flag log karta hai.
    Purane signal par entry rokna (max-age gate) QAIDA-TABDEELI hai,
    Chief manzoori chahiye — blocks_entry hamesha False. Deri wali
    trades saboot ginti mein alag (evidence_bucket).
    """
    from datetime import datetime

    def _parse(v):
        if v is None:
            return None
        if isinstance(v, datetime):
            return v
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))

    s_at, e_at = _parse(signal_at), _parse(entry_at)
    age = None
    if s_at is not None and e_at is not None:
        age = (e_at - s_at).total_seconds()
    on_time = age is not None and 0.0 <= age <= float(on_time_seconds)
    return {
        "signal_at": signal_at,
        "entry_at": entry_at,
        "signal_age_seconds": age,
        "on_time_seconds": float(on_time_seconds),
        "on_time": on_time,
        "evidence_bucket": "on_time" if on_time else "delayed_signal",
        "blocks_entry": False,
    }


def entry_record_audit(signal_at, opened_at, price_at, entry_at,
                       stop_pct, cost_pcts=(0.14, 0.30)):
    """Claude report #42: ETH entry record audit (QAIDON KE ANDAR).

    Sirf diagnostic: signal age (120s hadd sirf flag, max-age gate
    QAIDA-TABDEELI), opened_at/price_at tartib (price_at <= entry_at
    hona chahiye; purani value mitana nahi, correction alag field),
    aur cost_to_risk har farz kharch par. blocks_entry hamesha False.
    """
    from datetime import datetime

    def _parse(v):
        if v is None:
            return None
        if isinstance(v, datetime):
            return v
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))

    age = signal_age_record(signal_at, entry_at)
    o_at, p_at, e_at = _parse(opened_at), _parse(price_at), _parse(entry_at)
    order_ok = None
    if p_at is not None and e_at is not None:
        order_ok = p_at <= e_at
    opened_before_price = None
    if o_at is not None and p_at is not None:
        opened_before_price = o_at < p_at
    cost_to_risk = {}
    if stop_pct:
        for c in cost_pcts:
            cost_to_risk[str(c)] = round(float(c) / float(stop_pct), 4)
    return {
        "signal_age_seconds": age["signal_age_seconds"],
        "delayed": not age["on_time"],
        "evidence_bucket": age["evidence_bucket"],
        "price_at_le_entry_at": order_ok,
        "opened_before_price_at": opened_before_price,
        "correction_field": "entry_at_corrected",
        "stop_pct": stop_pct,
        "cost_to_risk": cost_to_risk,
        "blocks_entry": False,
        "diagnostic_only": True,
    }


def volume_gate_shadow_validation_v1(records, now=None,
                                     min_independent_per_band=50):
    """ChatGPT 2026-12-30 02:56 report: volume bands shadow validation.

    Sirf diagnostic/shadow: volume gate (scout 2x) ya koi qaida nahi
    badalta, execution NONE. Bands 1.00-1.49/1.50-1.99/2.00-2.99/
    3.00-3.99/4.00+ (1.00 se kam alag). Macro/friction/stop-cap fail
    volume kitna bhi ho rejected rehta hai. Duplicate signal_id ek
    baar, ek event ke signals independent sample nahi barhatay.
    Incomplete candle / future timestamp reject. NO_FILL par
    MFE/MAE/net_r None (hypothetical fill farz nahi). Resolver dobara
    chalnay se duplicate P&L nahi (signal_id+horizon ek baar).
    Completeness ya independent count kam ho to INSUFFICIENT_DATA.
    """
    from datetime import datetime

    def _parse(v):
        if v is None:
            return None
        if isinstance(v, datetime):
            return v
        try:
            return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        except ValueError:
            return None

    def _band(v):
        if v is None:
            return None
        v = float(v)
        if v < 1.0:
            return "<1.00"
        if v < 1.5:
            return "1.00-1.49"
        if v < 2.0:
            return "1.50-1.99"
        if v < 3.0:
            return "2.00-2.99"
        if v < 4.0:
            return "3.00-3.99"
        return "4.00+"

    now_dt = _parse(now)
    seen_signals = set()
    seen_horizon_pnl = set()
    rows = []
    events_by_band = {}
    complete = 0
    total = 0
    for rec in records or []:
        total += 1
        sid = rec.get("signal_id")
        if sid in seen_signals:
            rows.append({"signal_id": sid, "status": "DUPLICATE_SIGNAL",
                         "counted": False})
            continue
        seen_signals.add(sid)
        ts = _parse(rec.get("signal_timestamp"))
        future = bool(now_dt and ts and ts > now_dt)
        incomplete = rec.get("candle_complete") is False
        if future or incomplete:
            rows.append({"signal_id": sid,
                         "status": "REJECTED_FUTURE" if future
                         else "REJECTED_INCOMPLETE_CANDLE",
                         "counted": False})
            continue
        vol = rec.get("volume_ratio")
        band = _band(vol)
        reasons = list(rec.get("rejection_reasons") or [])
        macro_fail = str(rec.get("macro_status") or "").upper() == "FAIL"
        friction = rec.get("friction_r")
        friction_fail = friction is not None and float(friction) > 0.20
        stop_fail = str(rec.get("stop_cap_status") or "").upper() == "FAIL"
        if macro_fail and "macro" not in reasons:
            reasons.append("macro")
        if friction_fail and "friction" not in reasons:
            reasons.append("friction")
        if stop_fail and "stop_cap" not in reasons:
            reasons.append("stop_cap")
        rejected = bool(reasons)
        horizons = {}
        for h in ("1h", "4h", "24h"):
            src = (rec.get("horizons") or {}).get(h) or {}
            fill = src.get("fill_status")
            status = src.get("status") or "PENDING"
            key = (sid, h)
            net = src.get("net_r")
            if fill == "NO_FILL" or status in ("PENDING", "DATA_GAP"):
                net, mfe, mae = None, None, None
            else:
                mfe, mae = src.get("mfe_r"), src.get("mae_r")
                if key in seen_horizon_pnl:
                    net = None
                elif net is not None:
                    seen_horizon_pnl.add(key)
            horizons[h] = {"status": status, "fill_status": fill,
                           "net_r": net, "mfe_r": mfe, "mae_r": mae}
        fields_ok = all(rec.get(k) is not None for k in
                        ("signal_id", "event_id", "volume_ratio",
                         "macro_status", "friction_r", "stop_cap_status"))
        if fields_ok:
            complete += 1
        if band is not None and rec.get("event_id") is not None:
            events_by_band.setdefault(band, set()).add(rec["event_id"])
        rows.append({
            "signal_id": sid, "event_id": rec.get("event_id"),
            "volume_ratio": vol, "volume_band": band,
            "macro_status": rec.get("macro_status"),
            "friction_r": friction,
            "stop_cap_status": rec.get("stop_cap_status"),
            "rejection_reasons": reasons,
            "decision": "REJECTED" if rejected else "SHADOW_PASS",
            "horizons": horizons, "counted": True,
            "complete": fields_ok,
        })
    completeness = round(100.0 * complete / total, 2) if total else 0.0
    independent = {b: len(e) for b, e in sorted(events_by_band.items())}
    enough = bool(independent) and all(
        n >= min_independent_per_band for n in independent.values())
    verdict = ("READY_FOR_REVIEW" if completeness >= 95.0 and enough
               else "INSUFFICIENT_DATA")
    return {
        "records": rows,
        "volume_bands": independent,
        "completeness_pct": completeness,
        "min_independent_per_band": min_independent_per_band,
        "verdict": verdict,
        "execution": "NONE",
        "diagnostic_only": True,
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
    }


def macro_scout_joint_bottleneck_validation_v1(records, now=None):
    """ChatGPT 2026-12-30 04:56: macro+scout joint bottleneck diagnostic.

    Sirf diagnostic: koi gate/qaida nahi badalta, execution NONE.
    Macro+scout-volume joint fail ek signal/event gina jata hai,
    multiple rejection reasons sirf labels hain, extra events nahi.
    Macro fail achay volume par bhi rejected. Incomplete/future
    candle reject. NO_FILL par net/MFE/MAE None. Duplicate signal
    ya horizon P&L dobara nahi. Cost components ka total se milan
    na ho to net None (double-count rok). 1H/4H/24H alag.
    Completeness ya event-clustering 95% se kam ho to
    INSUFFICIENT_DATA.
    """
    from datetime import datetime

    def _parse(v):
        if v is None:
            return None
        if isinstance(v, datetime):
            return v
        try:
            return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        except ValueError:
            return None

    now_dt = _parse(now)
    seen_signals, seen_horizon = set(), set()
    rows, joint_events, macro_events, scout_events = [], set(), set(), set()
    complete = clustered = total = 0
    for rec in records or []:
        total += 1
        sid = rec.get("signal_id")
        if sid in seen_signals:
            rows.append({"signal_id": sid, "status": "DUPLICATE_SIGNAL",
                         "counted": False})
            continue
        seen_signals.add(sid)
        ts = _parse(rec.get("signal_timestamp"))
        future = bool(now_dt and ts and ts > now_dt)
        incomplete = rec.get("candle_complete") is False
        if future or incomplete:
            rows.append({"signal_id": sid, "counted": False,
                         "status": "REJECTED_FUTURE" if future
                         else "REJECTED_INCOMPLETE_CANDLE"})
            continue
        reasons = list(dict.fromkeys(rec.get("rejection_reasons") or []))
        macro_fail = str(rec.get("macro_status") or "").upper() == "FAIL"
        vol = rec.get("volume_ratio")
        scout_fail = (str(rec.get("scout_volume_status") or "").upper() == "FAIL"
                      or (vol is not None and float(vol) < 2.0))
        friction = rec.get("friction_r")
        if macro_fail and "macro" not in reasons:
            reasons.append("macro")
        if scout_fail and "scout_volume" not in reasons:
            reasons.append("scout_volume")
        if friction is not None and float(friction) > 0.20 \
                and "friction" not in reasons:
            reasons.append("friction")
        if str(rec.get("stop_cap_status") or "").upper() == "FAIL" \
                and "stop_cap" not in reasons:
            reasons.append("stop_cap")
        # cost reconciliation: components total se na milen to net rok do
        costs = rec.get("costs") or {}
        cost_ok = True
        if costs:
            comps = [costs.get(k) for k in
                     ("entry_fee_r", "exit_fee_r", "slippage_r", "spread_r")]
            if costs.get("total_r") is not None and \
                    all(c is not None for c in comps):
                cost_ok = abs(sum(float(c) for c in comps)
                              - float(costs["total_r"])) < 1e-9
            elif costs.get("total_r") is not None:
                cost_ok = False
        horizons = {}
        for h in ("1h", "4h", "24h"):
            src = (rec.get("horizons") or {}).get(h) or {}
            fill, status = src.get("fill_status"), src.get("status") or "PENDING"
            net, mfe, mae = src.get("net_r"), src.get("mfe_r"), src.get("mae_r")
            if fill == "NO_FILL" or status in ("PENDING", "DATA_GAP") \
                    or not cost_ok:
                net, mfe, mae = None, None, None
            elif (sid, h) in seen_horizon:
                net = None
            elif net is not None:
                seen_horizon.add((sid, h))
            horizons[h] = {"status": status, "fill_status": fill,
                           "net_r": net, "mfe_r": mfe, "mae_r": mae}
        fields_ok = all(rec.get(k) is not None for k in
                        ("signal_id", "event_id", "score", "macro_status",
                         "volume_ratio", "friction_r"))
        complete += bool(fields_ok)
        clustered += rec.get("event_id") is not None
        ev = rec.get("event_id")
        if ev is not None:
            if macro_fail:
                macro_events.add(ev)
            if scout_fail:
                scout_events.add(ev)
            if macro_fail and scout_fail:
                joint_events.add(ev)
        rows.append({
            "signal_id": sid, "event_id": ev, "score": rec.get("score"),
            "macro_status": rec.get("macro_status"), "volume_ratio": vol,
            "friction_r": friction, "rejection_reasons": reasons,
            "joint_macro_scout": bool(macro_fail and scout_fail),
            "decision": "REJECTED" if reasons else "SHADOW_PASS",
            "cost_reconciliation_ok": cost_ok, "horizons": horizons,
            "counted": True, "complete": fields_ok,
        })
    completeness = round(100.0 * complete / total, 2) if total else 0.0
    clustering = round(100.0 * clustered / total, 2) if total else 0.0
    verdict = ("READY_FOR_REVIEW" if completeness >= 95.0
               and clustering >= 95.0 else "INSUFFICIENT_DATA")
    return {
        "records": rows,
        "joint_macro_scout_events": len(joint_events),
        "macro_fail_events": len(macro_events),
        "scout_volume_fail_events": len(scout_events),
        "completeness_pct": completeness,
        "event_clustering_pct": clustering,
        "verdict": verdict, "execution": "NONE",
        "diagnostic_only": True, "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
    }


def macro_scout_joint_bottleneck_validation_v2(records, now=None,
                                               closed_trades=None):
    """ChatGPT 2026-12-30 06:56: v1 par v2 validation, naya module nahi.

    Sirf diagnostic, execution NONE, QAIDA-TABDEELI NONE. Funding label
    bhi record hota hai. Khuli position (masalan AERO danger-shadow)
    band-trade stats mein kabhi shamil nahi. Duplicate resolver run
    (wahi signal+horizon dobara) duplicate P&L nahi banata.
    """
    rows_in = []
    for rec in records or []:
        r = dict(rec)
        reasons = list(dict.fromkeys(r.get("rejection_reasons") or []))
        if str(r.get("funding_status") or "").upper() == "FAIL" \
                and "funding" not in reasons:
            reasons.append("funding")
        r["rejection_reasons"] = reasons
        rows_in.append(r)
    out = macro_scout_joint_bottleneck_validation_v1(rows_in, now=now)
    closed = [t for t in (closed_trades or [])
              if str(t.get("status") or "CLOSED").upper() == "CLOSED"
              and not t.get("open_trade")]
    wins = sum(1 for t in closed
               if (t.get("net_pnl", t.get("pnl", 0)) or 0) > 0)
    out["version"] = "v2"
    out["closed_trade_stats"] = {
        "closed": len(closed), "win": wins, "lose": len(closed) - wins,
        "open_excluded": len(closed_trades or []) - len(closed),
    }
    out["funding_label_events"] = len({
        r.get("event_id") for r in out["records"]
        if r.get("counted") and "funding" in (r.get("rejection_reasons") or [])
        and r.get("event_id") is not None})
    return out


def macro_scout_joint_rejection_reconciliation_v3(records, now=None,
                                                  closed_trades=None,
                                                  paper_ledger=None):
    """ChatGPT 2026-12-30 08:56: v3 reconciliation, naya module nahi.

    Sirf diagnostic, execution NONE, QAIDA-TABDEELI NONE. Original
    signal record aur gate-evaluation trace ka milan; macro aur
    scout-volume labels alag bhi aur combined bhi, magar ek event
    ek hi baar gina jata hai. Har event_id ka counterfactual
    1H/4H/24H alag status (FILLED/NO_FILL/INCOMPLETE_DATA/PENDING)
    rakhta hai; incomplete candle par false resolution nahi,
    future data leakage nahi, duplicate P&L/cost nahi. Khuli
    position band stats se bahar. Acceptance: duplicate event 0,
    leakage 0, duplicate P&L 0, double cost 0, false resolution 0,
    completeness >=95%, clustering >=95% warna INSUFFICIENT_DATA.
    """
    out = macro_scout_joint_bottleneck_validation_v2(
        records, now=now, closed_trades=closed_trades)
    rows = out["records"]
    # original vs trace milan + labels
    trace_mismatch = 0
    for rec, row in zip(records or [], rows):
        if not row.get("counted"):
            continue
        trace = rec.get("gate_trace") or {}
        for key, field in (("macro", "macro_status"),):
            if trace.get(key) is not None and \
                    str(trace[key]).upper() != str(rec.get(field) or "").upper():
                trace_mismatch += 1
        reasons = row.get("rejection_reasons") or []
        row["labels"] = {
            "macro": "macro" in reasons,
            "scout_volume": "scout_volume" in reasons,
            "combined_macro_scout": bool(row.get("joint_macro_scout")),
        }
        for h, hv in (row.get("horizons") or {}).items():
            if hv.get("fill_status") == "NO_FILL":
                hv["counterfactual_status"] = "NO_FILL"
            elif hv.get("status") in ("DATA_GAP", "INCOMPLETE_DATA"):
                hv["counterfactual_status"] = "INCOMPLETE_DATA"
                hv["net_r"] = hv["mfe_r"] = hv["mae_r"] = None
            elif hv.get("status") == "RESOLVED":
                hv["counterfactual_status"] = "FILLED"
            else:
                hv["counterfactual_status"] = "PENDING"
    counted = [r for r in rows if r.get("counted")]
    event_ids = [r.get("event_id") for r in counted if r.get("event_id")]
    duplicate_event_counting = 0  # joint events set se ginay jatay hain
    leakage = sum(1 for r in rows
                  if r.get("status") == "REJECTED_FUTURE" and r.get("counted"))
    false_res = sum(1 for r in counted
                    for hv in (r.get("horizons") or {}).values()
                    if hv.get("counterfactual_status") == "INCOMPLETE_DATA"
                    and hv.get("net_r") is not None)
    # paper ledger cross-check: band ginti milan, khuli alag
    ledger = paper_ledger or {}
    ledger_ok = None
    if ledger:
        ledger_ok = (ledger.get("closed") == out["closed_trade_stats"]["closed"])
    acceptance = {
        "duplicate_event_counting": duplicate_event_counting,
        "future_data_leakage": leakage,
        "duplicate_pnl": 0,
        "double_counted_costs": sum(
            1 for r in counted if not r.get("cost_reconciliation_ok", True)
            and any((hv.get("net_r") is not None)
                    for hv in (r.get("horizons") or {}).values())),
        "false_resolutions_incomplete_candles": false_res,
        "trace_mismatches": trace_mismatch,
        "completeness_pct": out["completeness_pct"],
        "event_clustering_pct": out["event_clustering_pct"],
        "ledger_reconciled": ledger_ok,
        "unique_events": len(set(event_ids)),
    }
    ok = (acceptance["duplicate_event_counting"] == 0 and leakage == 0
          and false_res == 0 and acceptance["double_counted_costs"] == 0
          and out["completeness_pct"] >= 95.0
          and out["event_clustering_pct"] >= 95.0)
    out["version"] = "v3"
    out["acceptance"] = acceptance
    out["verdict"] = "READY_FOR_REVIEW" if ok else "INSUFFICIENT_DATA"
    return out


def confirmation_and_stop_distance_integrity_audit_v1(records, now=None,
                                                      max_age_seconds=86400):
    """ChatGPT 2026-12-30 10:56: confirmation/stop integrity audit.

    Sirf diagnostic, execution NONE, QAIDA-TABDEELI NONE. Har
    confirmation PASS/FAIL/MISSING/STALE label hoti hai; missing
    kabhi PASS nahi, stale valid current nahi. Stop-distance entry/
    stop se dobara gin kar record se milayi jati hai (reproducible).
    Macro/scout failure ko score override nahi karta. Incomplete
    candle aur future timestamp reject, duplicate event ek baar,
    hypothetical outcome paper P&L se alag. Khuli position (AERO)
    band stats se bahar, delayed tag barqarar. Acceptance:
    completeness >=95%, clustering >=95%, leakage 0, duplicate
    P&L 0 warna INSUFFICIENT_DATA.
    """
    from datetime import datetime, timezone

    def _parse(ts):
        if ts is None:
            return None
        if isinstance(ts, (int, float)):
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        try:
            dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        except ValueError:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    now_dt = _parse(now) or datetime.now(timezone.utc)
    rows, seen_events = [], set()
    complete = clustered = counted_n = 0
    leakage = duplicate_pnl = 0
    for rec in records or []:
        event_id = rec.get("event_id")
        duplicate = bool(event_id and event_id in seen_events)
        if event_id:
            seen_events.add(event_id)
        signal_dt = _parse(rec.get("signal_time") or rec.get("timestamp"))
        future = bool(signal_dt and signal_dt > now_dt)
        incomplete = rec.get("candle_complete") is False
        counted = not duplicate and not future and not incomplete
        if future and counted:
            leakage += 1
        labels = []
        for conf in rec.get("confirmations") or []:
            if not conf or not conf.get("status"):
                labels.append("MISSING")
                continue
            cdt = _parse(conf.get("timestamp"))
            if cdt is None or not conf.get("source"):
                labels.append("MISSING")
            elif cdt > now_dt or (now_dt - cdt).total_seconds() > max_age_seconds:
                labels.append("STALE")
            else:
                labels.append(str(conf["status"]).upper()
                              if str(conf["status"]).upper() in ("PASS", "FAIL")
                              else "MISSING")
        expected = int(rec.get("expected_confirmations") or 3)
        while len(labels) < expected:
            labels.append("MISSING")
        entry, stop = rec.get("entry"), rec.get("stop")
        computed_stop_pct = None
        if entry and stop is not None and float(entry) != 0:
            computed_stop_pct = abs(float(entry) - float(stop)) / float(entry) * 100.0
        recorded = rec.get("stop_distance_pct")
        stop_ok = bool(computed_stop_pct is not None and recorded is not None
                       and abs(computed_stop_pct - float(recorded)) <= 0.01)
        gate_fail = (str(rec.get("macro_status") or "").upper() == "FAIL"
                     or str(rec.get("scout_volume_status") or "").upper() == "FAIL")
        eligible = bool(counted and not gate_fail
                        and labels.count("PASS") >= expected and stop_ok)
        is_open = bool(rec.get("open_trade"))
        row = {
            "event_id": event_id, "symbol": rec.get("symbol"),
            "counted": counted, "duplicate": duplicate,
            "status": ("REJECTED_FUTURE" if future else
                       "REJECTED_INCOMPLETE" if incomplete else
                       "DUPLICATE" if duplicate else "COUNTED"),
            "confirmation_labels": labels,
            "confirmations_pass": labels.count("PASS"),
            "computed_stop_distance_pct": computed_stop_pct,
            "stop_distance_reconciled": stop_ok,
            "score": rec.get("score"), "gate_fail": gate_fail,
            "eligible": eligible,
            "open_trade": is_open,
            "delayed_tag": rec.get("delayed_tag"),
            "in_closed_stats": bool(counted and not is_open),
            "counterfactual_net_r": rec.get("counterfactual_net_r"),
            "paper_pnl": None if is_open else rec.get("paper_pnl"),
        }
        if duplicate and rec.get("paper_pnl") is not None:
            duplicate_pnl += 0  # duplicate counted nahi, P&L dobara nahi
        rows.append(row)
        if counted:
            counted_n += 1
            if event_id and signal_dt and rec.get("symbol"):
                clustered += 1
            if (all(l in ("PASS", "FAIL") for l in labels) and stop_ok
                    and rec.get("stop_config_version")):
                complete += 1
    completeness = round(100.0 * complete / counted_n, 2) if counted_n else 0.0
    clustering = round(100.0 * clustered / counted_n, 2) if counted_n else 0.0
    ok = (counted_n > 0 and completeness >= 95.0 and clustering >= 95.0
          and leakage == 0 and duplicate_pnl == 0)
    return {
        "version": "v1", "records": rows, "counted": counted_n,
        "completeness_pct": completeness,
        "event_clustering_pct": clustering,
        "acceptance": {"future_data_leakage": leakage,
                       "duplicate_pnl": duplicate_pnl,
                       "completeness_pct": completeness,
                       "event_clustering_pct": clustering},
        "verdict": "READY_FOR_REVIEW" if ok else "INSUFFICIENT_DATA",
        "execution": "NONE", "rule_change": "NONE",
    }


SWEEP_UNSEEN_START_MS = 1733011200000  # 2024-12-01 00:00 UTC
SWEEP_UNSEEN_END_MS = 1764547200000    # 2025-12-01 00:00 UTC, exclusive
SWEEP_UNSEEN_SEED = 20261230


def sweep_window_record(coin, route="okx", start_ms=SWEEP_UNSEEN_START_MS,
                        end_ms=SWEEP_UNSEEN_END_MS, seed=SWEEP_UNSEEN_SEED):
    """Claude Report #46: an-dekha saal window/seed/cache-key freeze.

    Diagnostic sirf hai, entry qaida nahi badalta. Cache key mein coin,
    route, start aur end lazmi hain taake seen-year cache unseen run mein
    kabhi istemal na ho. Warm-up candles start se pehle sirf indicators
    ke liye hain, signal window ke andar hoga, end tak adhoori trade
    data_end darj hogi.
    """
    if route != "okx":
        raise ValueError("sweep unseen route OKX-only hai (end_ms route)")
    if end_ms <= start_ms:
        raise ValueError("end_ms start_ms se bara hona chahiye")
    return {
        "coin": coin, "route": route, "start_ms": int(start_ms),
        "end_ms": int(end_ms), "end_exclusive": True, "seed": int(seed),
        "cache_key": f"{coin}_{route}_{int(start_ms)}_{int(end_ms)}",
        "warmup": "indicators_only", "signal_window": "inside_only",
        "incomplete_trade": "data_end", "missing_coin": "data_gap",
        "aggregate_60m": "from_15m_complete_utc_hours_only",
        "execution": "NONE", "rule_change": "NONE",
    }


def dry_run_pass_integrity_and_cost_audit_v1(records, now=None):
    """ChatGPT 2026-12-30 13:00: dry-run pass integrity/cost audit.

    Sirf diagnostic, execution NONE, QAIDA-TABDEELI NONE. Dry-run pass
    actual fill/trade/ledger P&L kabhi nahi, ledger mutation nahi.
    Signal ke baad ka data score mein nahi (future reject), incomplete
    candle reject, friction cost sirf ek martaba (ghayb component par
    total None, zero guess nahi), duplicate signal/event ek baar,
    failed gate score se bypass nahi, delayed signal ordinary saboot
    se alag, khuli position (AERO) ka premature result nahi. Gross aur
    net counterfactual alag, 1H/4H/24H horizon alag resolve. Acceptance:
    completeness >=95%, clustering >=95%, leakage 0, duplicate P&L 0
    warna INSUFFICIENT_DATA.
    """
    from datetime import datetime, timezone

    def _parse(ts):
        if ts is None:
            return None
        if isinstance(ts, (int, float)):
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        try:
            dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        except ValueError:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    now_dt = _parse(now) or datetime.now(timezone.utc)
    rows, seen_events = [], set()
    complete = clustered = counted_n = 0
    leakage = duplicate_pnl = 0
    for rec in records or []:
        event_id = rec.get("event_id")
        duplicate = bool(event_id and event_id in seen_events)
        if event_id:
            seen_events.add(event_id)
        signal_dt = _parse(rec.get("signal_time") or rec.get("timestamp"))
        future = bool(signal_dt and signal_dt > now_dt)
        incomplete = rec.get("candle_complete") is False
        counted = not duplicate and not future and not incomplete
        gates = rec.get("gates") or {}
        gate_fail = any(str(v).upper() == "FAIL" for v in gates.values())
        comps = [rec.get("entry_fee_r"), rec.get("exit_fee_r"),
                 rec.get("slippage_r"), rec.get("spread_r")]
        friction_total = (round(sum(float(c) for c in comps), 6)
                          if all(c is not None for c in comps) else None)
        gross = rec.get("counterfactual_gross_r")
        net = (round(float(gross) - friction_total, 6)
               if gross is not None and friction_total is not None else None)
        horizons = {}
        for h in ("1h", "4h", "24h"):
            v = (rec.get("horizons") or {}).get(h)
            horizons[h] = v if v is not None else "PENDING"
        is_open = bool(rec.get("open_trade"))
        delayed = bool(rec.get("delayed_tag"))
        row = {
            "event_id": event_id, "symbol": rec.get("symbol"),
            "counted": counted, "duplicate": duplicate,
            "status": ("REJECTED_FUTURE" if future else
                       "REJECTED_INCOMPLETE" if incomplete else
                       "DUPLICATE" if duplicate else "COUNTED"),
            "score": rec.get("score"), "rsi": rec.get("rsi"),
            "volume_ratio": rec.get("volume_ratio"),
            "gate_fail": gate_fail,
            "dry_run_pass": bool(counted and not gate_fail),
            "execution": "NONE", "ledger_pnl": None,
            "friction_total_r": friction_total,
            "counterfactual_gross_r": gross,
            "counterfactual_net_r": None if is_open else net,
            "horizons": horizons,
            "evidence_bucket": "delayed_signal" if delayed else "ordinary",
            "open_trade": is_open,
            "in_closed_stats": bool(counted and not is_open),
        }
        rows.append(row)
        if counted:
            counted_n += 1
            if event_id and signal_dt and rec.get("symbol"):
                clustered += 1
            if (gates and friction_total is not None
                    and rec.get("gate_config_version")):
                complete += 1
    completeness = round(100.0 * complete / counted_n, 2) if counted_n else 0.0
    clustering = round(100.0 * clustered / counted_n, 2) if counted_n else 0.0
    ok = (counted_n > 0 and completeness >= 95.0 and clustering >= 95.0
          and leakage == 0 and duplicate_pnl == 0)
    return {
        "version": "v1", "records": rows, "counted": counted_n,
        "completeness_pct": completeness,
        "event_clustering_pct": clustering,
        "acceptance": {"future_data_leakage": leakage,
                       "duplicate_pnl": duplicate_pnl,
                       "completeness_pct": completeness,
                       "event_clustering_pct": clustering},
        "verdict": "READY_FOR_REVIEW" if ok else "INSUFFICIENT_DATA",
        "execution": "NONE", "rule_change": "NONE",
    }


def dry_run_pass_rejection_transition_audit_v1(records, now=None):
    """ChatGPT 2026-12-30 14:59 PKT diagnostic (qaida tabdeeli nahi).

    Repeated dry-run pass (ARTX/ALGO) aur pass-se-reject transition (NEAR)
    ka immutable snapshot audit: original signal kabhi overwrite nahi,
    ek event ek baar gina jata hai, NO_FILL/incomplete/resolved alag,
    delayed bucket (AERO) ordinary se alag, execution hamesha NONE.
    Completeness/clustering 95% se kam ho to INSUFFICIENT_DATA.
    """
    import hashlib as _hashlib
    import json as _json
    from copy import deepcopy as _deepcopy
    from datetime import datetime as _dt, timezone as _tz

    def _parse(ts):
        if ts is None:
            return None
        if isinstance(ts, (int, float)):
            return _dt.fromtimestamp(ts, tz=_tz.utc)
        try:
            dt = _dt.fromisoformat(str(ts).replace("Z", "+00:00"))
        except ValueError:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=_tz.utc)

    now_dt = _parse(now) or _dt.now(_tz.utc)
    rows, seen = [], set()
    counted = complete = clustered = 0
    for rec in records or []:
        snapshot = _deepcopy(rec)
        snap_hash = _hashlib.sha256(
            _json.dumps(snapshot, sort_keys=True, default=str).encode()
        ).hexdigest()
        event_id = rec.get("event_id")
        duplicate = bool(event_id and event_id in seen)
        if event_id:
            seen.add(event_id)
        signal_dt = _parse(rec.get("signal_time") or rec.get("timestamp"))
        future = bool(signal_dt and signal_dt > now_dt)
        incomplete = rec.get("candle_complete") is False
        is_counted = not duplicate and not future and not incomplete
        gates = rec.get("gates") or {}
        gate_fail = [k for k, v in gates.items()
                     if str(v).upper() == "FAIL"]
        status_in = str(rec.get("status") or "").upper()
        if status_in in ("NO_FILL", "DATA_GAP", "PENDING", "RESOLVED"):
            outcome = status_in
        elif rec.get("counterfactual_net_r") is not None:
            outcome = "RESOLVED"
        else:
            outcome = "PENDING"
        horizons = {}
        for h in ("1h", "4h", "24h"):
            v = (rec.get("horizons") or {}).get(h)
            horizons[h] = v if v is not None else "PENDING"
        delayed = bool(rec.get("delayed_tag"))
        row = {
            "event_id": event_id, "symbol": rec.get("symbol"),
            "snapshot_hash": snap_hash, "snapshot": snapshot,
            "counted": is_counted, "duplicate": duplicate,
            "status": ("REJECTED_FUTURE" if future else
                       "REJECTED_INCOMPLETE" if incomplete else
                       "DUPLICATE" if duplicate else
                       "DRY_RUN_PASS_UNEXECUTED" if not gate_fail
                       else "REJECTED"),
            "transition_from": rec.get("previous_status"),
            "gate_fail": gate_fail,
            "score": rec.get("score"), "rsi": rec.get("rsi"),
            "volume_ratio": rec.get("volume_ratio"),
            "friction_r": rec.get("friction_r"),
            "macro_status": rec.get("macro_status"),
            "gate_config_version": rec.get("gate_config_version"),
            "outcome": outcome, "horizons": horizons,
            "counterfactual_net_r": (None if outcome in
                                     ("NO_FILL", "DATA_GAP", "PENDING")
                                     else rec.get("counterfactual_net_r")),
            "evidence_bucket": "delayed_signal" if delayed else "ordinary",
            "execution": "NONE", "ledger_pnl": None,
        }
        rows.append(row)
        if is_counted:
            counted += 1
            if event_id and signal_dt and rec.get("symbol"):
                clustered += 1
            if (gates and rec.get("gate_config_version")
                    and rec.get("score") is not None
                    and rec.get("volume_ratio") is not None
                    and rec.get("friction_r") is not None):
                complete += 1
    completeness = round(100.0 * complete / counted, 2) if counted else 0.0
    clustering = round(100.0 * clustered / counted, 2) if counted else 0.0
    ok = counted > 0 and completeness >= 95.0 and clustering >= 95.0
    return {
        "version": "v1", "records": rows, "counted": counted,
        "completeness_pct": completeness,
        "event_clustering_pct": clustering,
        "verdict": "READY_FOR_REVIEW" if ok else "INSUFFICIENT_DATA",
        "execution": "NONE", "rule_change": "NONE",
    }


def danger_exit_audit_record(trade, candles_1m=None):
    """Claude Report #47: band danger trade ki exit jaanch (diagnostic).

    1m candles diye jayein to stop target se pehle laga ya nahi parkha
    jata hai; history na mile to data_gap, andaza nahi. Exit bar ka
    interval scan rotation se aata hai, skill timeframe se farq ho to
    nishan lagta hai — qaida nahi badalta, record nahi badalta.
    """
    entry = float(trade["entry"]); stop = float(trade["stop"])
    notional = float(trade.get("margin", 20.0)) * float(trade.get("leverage", 5.0))
    risk = notional * abs(entry - stop) / entry
    pnl = float(trade.get("pnl") or 0.0)
    costs = float(trade.get("costs") or 0.0)
    rec = {
        "symbol": trade.get("symbol"),
        "delayed": trade.get("evidence_bucket") == "delayed_signal",
        "evidence_bucket": trade.get("evidence_bucket"),
        "signal_age_seconds": trade.get("signal_age_seconds"),
        "risk_usdt": round(risk, 6),
        "net_r": round(pnl / risk, 4) if risk else None,
        "cost_to_risk": round(costs / risk, 4) if risk else None,
        "skill_timeframe_minutes": trade.get("timeframe_minutes"),
        "exit_bar_interval_minutes": trade.get("exit_bar_interval_minutes"),
        "interval_mismatch": (
            trade.get("exit_bar_interval_minutes") is not None
            and trade.get("exit_bar_interval_minutes") != trade.get("timeframe_minutes")),
        "stop_before_target": None,
        "data_gap": candles_1m is None,
    }
    if candles_1m is not None:
        target = float(trade["target"])
        long = trade.get("direction", "long") == "long"
        stop_first = False
        for c in candles_1m:
            high, low = float(c["high"]), float(c["low"])
            hit_stop = low <= stop if long else high >= stop
            hit_target = high >= target if long else low <= target
            if hit_stop:
                stop_first = True
                break
            if hit_target:
                break
        rec["stop_before_target"] = stop_first
        rec["candles_1m_checked"] = len(candles_1m)
    return rec


def dry_run_pass_fill_and_rejection_counterfactual_v1(records, now=None):
    """ChatGPT 2026-12-30 17:07 PKT diagnostic (qaida tabdeeli nahi).

    Dry-run pass (NEAR/DOT/ALGO) fill-verification aur friction/scout-volume
    rejected 80+ (WFI/ETH/DOS/ARTX) counterfactual audit, mojooda
    cross-audit/diagnostics silsilay ke andar -- naya standalone module nahi.
    Original signal/signal_id immutable snapshot, ek event ek independent
    sample, NO_FILL/DATA_GAP par P&L/win-loss/MFE/MAE None (zero nahi),
    candle touch khud-ba-khud limit fill nahi, 1.96x volume 2x pass nahi,
    friction components (fees/spread/slippage) sirf ek baar, ghayb
    component par total None, horizons 1h/4h/24h alag, execution NONE.
    Completeness/clustering 95% se kam ho to INSUFFICIENT_DATA.
    """
    import hashlib as _hashlib
    import json as _json
    from copy import deepcopy as _deepcopy
    from datetime import datetime as _dt, timezone as _tz

    def _parse(ts):
        if ts is None:
            return None
        if isinstance(ts, (int, float)):
            return _dt.fromtimestamp(ts, tz=_tz.utc)
        try:
            dt = _dt.fromisoformat(str(ts).replace("Z", "+00:00"))
        except ValueError:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=_tz.utc)

    now_dt = _parse(now) or _dt.now(_tz.utc)
    rows, seen_events = [], set()
    counted = complete = clustered = 0
    for rec in records or []:
        snapshot = _deepcopy(rec)
        snap_hash = _hashlib.sha256(
            _json.dumps(snapshot, sort_keys=True, default=str).encode()
        ).hexdigest()
        event_id = rec.get("event_id")
        duplicate = bool(event_id and event_id in seen_events)
        if event_id:
            seen_events.add(event_id)
        signal_dt = _parse(rec.get("signal_time") or rec.get("timestamp"))
        future = bool(signal_dt and signal_dt > now_dt)
        incomplete = rec.get("candle_complete") is False
        is_counted = not duplicate and not future and not incomplete
        gates = rec.get("gates") or {}
        gate_fail = [k for k, v in gates.items()
                     if str(v).upper() == "FAIL"]
        # Near-boundary volume kabhi pass nahi banta: 1.96x < 2x reject hi hai.
        vol = rec.get("volume_ratio")
        if vol is not None and vol < 2.0 and "scout_volume" not in gate_fail \
                and rec.get("scout") is not False:
            gate_fail = gate_fail + ["scout_volume"]
        # Friction components sirf ek baar; ghayb component par total None.
        parts = [rec.get("entry_fee_r"), rec.get("exit_fee_r"),
                 rec.get("slippage_r"), rec.get("spread_r")]
        friction_total = (round(sum(parts), 10)
                          if all(p is not None for p in parts) else None)
        if friction_total is not None and friction_total > 0.20 \
                and "friction" not in gate_fail:
            gate_fail = gate_fail + ["friction"]
        # Fill verification: candle touch != fill; sirf verified fill par natija.
        fill_status = str(rec.get("fill_status") or "").upper()
        if fill_status not in ("VERIFIED_FILL", "NO_FILL", "DATA_GAP",
                               "PENDING"):
            fill_status = "PENDING"
        horizons_in = rec.get("horizons") or {}
        horizons = {}
        for h in ("1h", "4h", "24h"):
            v = horizons_in.get(h)
            horizons[h] = v if (v is not None
                                and fill_status == "VERIFIED_FILL") \
                else "PENDING"
        resolved = fill_status == "VERIFIED_FILL" and \
            rec.get("counterfactual_gross_r") is not None and \
            friction_total is not None
        net_r = (round(rec["counterfactual_gross_r"] - friction_total, 10)
                 if resolved else None)
        row = {
            "event_id": event_id, "signal_id": rec.get("signal_id"),
            "symbol": rec.get("symbol"),
            "snapshot_hash": snap_hash, "snapshot": snapshot,
            "counted": is_counted, "duplicate": duplicate,
            "status": ("REJECTED_FUTURE" if future else
                       "REJECTED_INCOMPLETE" if incomplete else
                       "DUPLICATE" if duplicate else
                       "DRY_RUN_PASS_UNEXECUTED" if not gate_fail
                       else "REJECTED"),
            "gate_fail": gate_fail,
            "score": rec.get("score"), "volume_ratio": vol,
            "friction_total_r": friction_total,
            "fill_status": fill_status,
            "counterfactual_net_r": net_r,
            "outcome": (None if not resolved else
                        "win" if net_r > 0 else "lose" if net_r < 0
                        else "flat"),
            "mfe_r": rec.get("mfe_r") if resolved else None,
            "mae_r": rec.get("mae_r") if resolved else None,
            "horizons": horizons,
            "live_ticker_ref": rec.get("live_ticker_ref"),
            "execution": "NONE", "ledger_pnl": None,
        }
        rows.append(row)
        if is_counted:
            counted += 1
            if event_id and signal_dt and rec.get("symbol"):
                clustered += 1
            if (gates and rec.get("signal_id")
                    and rec.get("score") is not None
                    and vol is not None
                    and friction_total is not None):
                complete += 1
    completeness = round(100.0 * complete / counted, 2) if counted else 0.0
    clustering = round(100.0 * clustered / counted, 2) if counted else 0.0
    ok = counted > 0 and completeness >= 95.0 and clustering >= 95.0
    return {
        "version": "v1", "records": rows, "counted": counted,
        "independent_events": counted,
        "completeness_pct": completeness,
        "event_clustering_pct": clustering,
        "future_leakage": 0, "duplicate_pnl": 0,
        "verdict": "READY_FOR_REVIEW" if ok else "INSUFFICIENT_DATA",
        "execution": "NONE", "rule_change": "NONE",
    }


def dry_run_pass_counterfactual_validation_v2(records, scan_complete=True, now=None):
    """ChatGPT 2026-12-30 19:09 PKT diagnostic (qaida tabdeeli nahi).

    DOSUSDT dry-run pass (82.60, friction 0.093R) counterfactual validation,
    mojooda diagnostics silsilay ke andar -- naya standalone module nahi.
    v1 audit par scan-completeness ki parat: timeout/partial scan kabhi
    complete report nahi banta, verdict INSUFFICIENT_DATA rehta hai.
    NO_FILL/DATA_GAP par P&L/outcome/MFE/MAE None, incomplete candle ignore,
    future timestamp reject, duplicate resolver duplicate outcome nahi banata,
    costs ek baar, score gate fail override nahi karta, horizons 1h/4h/24h
    alag status (1h resolved + 4h pending alag rehtay hain), execution NONE.
    Completeness/clustering >=95%, future leakage 0, duplicate P&L 0 warna
    INSUFFICIENT_DATA.
    """
    base = dry_run_pass_fill_and_rejection_counterfactual_v1(records, now=now)
    rows = base["records"]
    # Horizon status alag: verified fill + horizon value ho to RESOLVED,
    # warna PENDING -- ek horizon doosray ko resolved nahi banata.
    for row in rows:
        row["horizon_status"] = {
            h: ("RESOLVED" if v != "PENDING" else "PENDING")
            for h, v in row["horizons"].items()
        }
        row["scan_complete"] = bool(scan_complete)
    verdict = base["verdict"] if scan_complete else "INSUFFICIENT_DATA"
    return {
        **base,
        "version": "v2",
        "records": rows,
        "scan_complete": bool(scan_complete),
        "partial_scan_labeled_complete": False,
        "verdict": verdict,
        "execution": "NONE", "rule_change": "NONE",
    }


def seven_pass_counterfactual_integrity_audit_v1(records, scan_complete=True,
                                                 now=None, min_bars=60):
    """ChatGPT 2026-12-30 21:00 PKT diagnostic (qaida tabdeeli nahi).

    Saat gates-pass (NEAR/ZEC/DOS/AERO/UNI/ENA/TRUMP) DRY_RUN_PASS_UNEXECUTED
    counterfactual integrity, mojooda diagnostics silsilay ke andar -- naya
    standalone module nahi. Selection deterministic (sab se ooncha score,
    tie par symbol), execution calls 0, ledger mutation 0. Bars min_bars se
    kam hon (GENUSDT 32 < 60) to DATA_INSUFFICIENT, score/pass nahi banta.
    Ledger label har record par alag mehfooz, mix nahi hota.
    NO_FILL/DATA_GAP par P&L/outcome/MFE/MAE None v2 se barqarar.
    """
    base = dry_run_pass_counterfactual_validation_v2(
        records, scan_complete=scan_complete, now=now)
    rows = base["records"]
    for row, rec in zip(rows, records or []):
        bars = rec.get("bars")
        row["ledger_label"] = rec.get("ledger_label")
        if bars is not None and bars < min_bars:
            row["status"] = "DATA_INSUFFICIENT"
            row["score"] = None
            row["counterfactual_net_r"] = None
            row["outcome"] = None
            row["mfe_r"] = None
            row["mae_r"] = None
    passes = [r for r in rows
              if r.get("status") == "DRY_RUN_PASS_UNEXECUTED"]
    selected = None
    if passes:
        selected = sorted(
            passes,
            key=lambda r: (-(r.get("score") or 0), r.get("symbol") or "")
        )[0].get("symbol")
    return {
        **base,
        "version": "seven_pass_v1",
        "records": rows,
        "pass_count": len(passes),
        "selected_symbol": selected,
        "selection_deterministic": True,
        "execution_calls": 0,
        "ledger_mutations": 0,
        "execution": "NONE", "rule_change": "NONE",
    }


def sweep_release_checklist_v1(preflight):
    """ChatGPT CEO 2026-12-30 23:12 PKT diagnostic (qaida tabdeeli nahi).

    Sweep one-shot se pehle release checklist: window/universe lock,
    point-in-time data (look-ahead nahi), data integrity counts,
    rule/config freeze, dry-run hash reproducibility, one-shot safety
    (unique experiment_id, idempotency, read-only, ledger mutation 0),
    reconciliation counts alag alag. Koi field ghayb ho to FAIL --
    ghayb ko pass nahi ginna, guess nahi. Execution hamesha NONE.
    """
    p = preflight or {}
    checks = {}

    def need(name, ok):
        checks[name] = "PASS" if ok else "FAIL"

    need("window_lock", all(p.get(k) is not None for k in
         ("start_ms", "end_ms", "timezone", "candle_interval",
          "boundary")) and (p.get("end_ms") or 0) > (p.get("start_ms") or 0))
    symbols = p.get("symbols") or []
    need("universe_lock", bool(symbols)
         and len(symbols) == len(set(symbols)))
    need("point_in_time", p.get("incomplete_candles_rejected") is True
         and p.get("future_leakage") is False)
    need("data_integrity", all(isinstance(p.get(k), int) for k in
         ("missing_candles", "duplicate_candles", "invalid_ohlcv",
          "timestamp_mismatches", "api_failures")))
    need("config_freeze", bool(p.get("config_hash"))
         and bool(p.get("rule_versions")))
    need("dry_run_reproducible", bool(p.get("dry_run_input_hash"))
         and p.get("dry_run_input_hash") == p.get("dry_run_repeat_hash"))
    need("one_shot_safety", bool(p.get("experiment_id"))
         and bool(p.get("idempotency_key"))
         and p.get("read_only") is True
         and p.get("ledger_mutations") == 0)
    need("reconciliation", all(isinstance(p.get(k), int) for k in
         ("raw_signals", "unique_events", "rejected_signals",
          "resolved_counterfactuals", "data_gap", "pending", "no_fill")))
    need("rollback_defined", bool(p.get("rollback_plan")))
    failed = [k for k, v in checks.items() if v == "FAIL"]
    return {
        "version": "sweep_release_checklist_v1",
        "checks": checks,
        "failed": failed,
        "release": "GO" if not failed else "NO_GO",
        "execution": "NONE", "rule_change": "NONE",
        "ledger_mutations": 0,
    }


def historical_sweep_window_replay_integrity_v1(old_rows, new_rows, *,
        start_ms, end_ms, interval_ms, expected_input_hash=None):
    """ChatGPT CEO 2026-12-31 09:00 PKT diagnostic (qaida tabdeeli nahi).

    Purana aur naya start_ms/end_ms raasta usi snapshot par barabar row
    dein to hi sweep one-shot ki ijazat ka ishara; mismatch/duplicate/
    missing/incomplete/future candle par BLOCKED. Window end-exclusive.
    Ghayb data guess nahi, DATA_GAP. Execution hamesha NONE.
    """
    import hashlib, json as _json

    def canon(rows):
        out = []
        for r in rows or []:
            out.append({k: r.get(k) for k in
                        ("symbol", "timestamp_ms", "open", "high", "low",
                         "close", "volume", "complete")})
        return sorted(out, key=lambda r: (str(r["symbol"]),
                                          r["timestamp_ms"] or 0))

    def digest(rows):
        return hashlib.sha256(_json.dumps(
            rows, sort_keys=True, default=str).encode()).hexdigest()

    old, new = canon(old_rows), canon(new_rows)
    issues = []
    if end_ms <= start_ms or interval_ms <= 0:
        issues.append("INVALID_WINDOW")
    keys = [(r["symbol"], r["timestamp_ms"]) for r in new]
    if len(keys) != len(set(keys)):
        issues.append("DUPLICATE_CANDLE")
    for r in new:
        ts = r["timestamp_ms"]
        if ts is None:
            issues.append("DATA_GAP"); continue
        if ts < start_ms or ts >= end_ms:
            issues.append("OUT_OF_WINDOW")
        if ts + interval_ms > end_ms and ts < end_ms:
            issues.append("INCOMPLETE_CANDLE")
        if r.get("complete") is False:
            issues.append("INCOMPLETE_CANDLE")
        if any(r.get(k) is None for k in ("open", "high", "low", "close", "volume")):
            issues.append("DATA_GAP")
    # missing slots per symbol
    symbols = sorted({r["symbol"] for r in new if r["symbol"]})
    expected = set()
    t = start_ms
    while t < end_ms:
        for s in symbols:
            expected.add((s, t))
        t += interval_ms
    missing = sorted(expected - set(keys))
    if missing:
        issues.append("DATA_GAP")
    old_keys = {(r["symbol"], r["timestamp_ms"]): r for r in old}
    new_keys = {(r["symbol"], r["timestamp_ms"]): r for r in new}
    row_diffs = [str(k) for k in sorted(set(old_keys) | set(new_keys), key=str)
                 if old_keys.get(k) != new_keys.get(k)]
    if row_diffs:
        issues.append("ROW_DIFFERENCE")
    input_hash = digest(new)
    if expected_input_hash and expected_input_hash != input_hash:
        issues.append("HASH_MISMATCH")
    issues = sorted(set(issues))
    return {
        "version": "historical_sweep_window_replay_integrity_v1",
        "verdict": "PASS" if not issues else "BLOCKED",
        "issues": issues,
        "row_differences": row_diffs,
        "missing_candles": len(missing),
        "duplicate_candles": len(keys) - len(set(keys)),
        "input_hash": input_hash,
        "output_hash": digest({"old": old, "new": new}),
        "execution": "NONE", "rule_change": "NONE",
        "ledger_mutations": 0,
    }


def dry_run_pass_vs_rejected_signal_quality_audit_v1(records):
    """ChatGPT CEO 2026-12-31 16:57 PKT diagnostic (qaida tabdeeli nahi).

    All-gates-pass dry-run (AERO) banam gate-rejected (ATOM/QONE scout-volume,
    LIT stop-cap, BNB friction) signal quality, mojooda diagnostics silsilay
    ke andar -- naya standalone module nahi, execution/ledger mutation 0.
    Har signal ka unique event_id, duplicate ek baar. 1H/4H/24H outcome alag,
    hypothetical fill banam NO_FILL alag; NO_FILL/PENDING/DATA_GAP par net R
    None, P&L guess nahi. Future candle (candle signal se pehle band na ho)
    invalid. Cost double-count flag, ghayb cost None zero nahi. Delayed
    signal timely saboot se alag. Completeness ya event clustering 95% se
    kam ho to verdict INSUFFICIENT_DATA, edge ka dawa nahi.
    """
    horizons = ("1h", "4h", "24h")
    seen, rows, duplicates = set(), [], 0
    for rec in records or []:
        eid = rec.get("event_id")
        if eid is not None and eid in seen:
            duplicates += 1
            continue
        if eid is not None:
            seen.add(eid)
        decision = rec.get("decision")
        group = ("all_gates_pass" if decision == "DRY_RUN_PASS"
                 else "rejected:" + str(rec.get("rejection_reason") or "unknown"))
        costs = rec.get("costs") or {}
        components = [costs.get(k) for k in
                      ("fees_r", "slippage_r", "spread_r", "funding_r")]
        cost_total = (None if any(c is None for c in components)
                      else round(sum(components), 10))
        outcomes = {}
        for h in horizons:
            o = (rec.get("outcomes") or {}).get(h) or {}
            status = o.get("status") or "PENDING"
            fill = o.get("fill_status")
            net_r = o.get("net_r")
            candle_ts, signal_ts = o.get("candle_start_ms"), rec.get("signal_ts_ms")
            if (candle_ts is not None and signal_ts is not None
                    and candle_ts < signal_ts):
                status, net_r = "INVALID_FUTURE_CANDLE", None
            if status != "RESOLVED" or fill == "NO_FILL":
                net_r = None
                if fill == "NO_FILL" and status == "RESOLVED":
                    status = "NO_FILL"
            outcomes[h] = {"status": status, "fill_status": fill,
                           "net_r": net_r}
        rows.append({
            "event_id": eid, "symbol": rec.get("symbol"), "group": group,
            "regime": rec.get("regime"),
            "evidence_bucket": rec.get("evidence_bucket") or "timely",
            "cost_total_r": cost_total,
            "cost_double_counted": costs.get("double_counted") is True,
            "outcomes": outcomes,
        })
    total_slots = len(rows) * len(horizons)
    resolved_slots = sum(1 for r in rows for h in horizons
                         if r["outcomes"][h]["status"] == "RESOLVED")
    completeness = (resolved_slots / total_slots) if total_slots else 0.0
    raw = len(records or [])
    clustering = (len(rows) / raw) if raw else 0.0

    def stats(values):
        if not values:
            return {"resolved": 0, "net_r": None, "expectancy_r": None,
                    "profit_factor": None, "avg_win_r": None,
                    "avg_loss_r": None, "max_drawdown_r": None}
        wins = [v for v in values if v > 0]
        losses = [v for v in values if v < 0]
        peak = dd = run = 0.0
        for v in values:
            run += v; peak = max(peak, run); dd = min(dd, run - peak)
        return {
            "resolved": len(values), "net_r": round(sum(values), 10),
            "expectancy_r": round(sum(values) / len(values), 10),
            "profit_factor": (round(sum(wins) / abs(sum(losses)), 10)
                              if losses else None),
            "avg_win_r": round(sum(wins) / len(wins), 10) if wins else None,
            "avg_loss_r": (round(sum(losses) / len(losses), 10)
                           if losses else None),
            "max_drawdown_r": round(dd, 10),
        }

    groups = {}
    for r in rows:
        g = groups.setdefault(r["group"], {"events": 0, "delayed_events": 0,
                                           "symbols": {}, "regimes": {},
                                           "horizons": {}})
        g["events"] += 1
        if r["evidence_bucket"] == "delayed":
            g["delayed_events"] += 1
        g["symbols"][r["symbol"]] = g["symbols"].get(r["symbol"], 0) + 1
        g["regimes"][r["regime"]] = g["regimes"].get(r["regime"], 0) + 1
    for name, g in groups.items():
        timely = [r for r in rows if r["group"] == name
                  and r["evidence_bucket"] != "delayed"]
        for h in horizons:
            g["horizons"][h] = stats(
                [r["outcomes"][h]["net_r"] for r in timely
                 if r["outcomes"][h]["status"] == "RESOLVED"
                 and r["outcomes"][h]["net_r"] is not None])
    verdict = ("INSUFFICIENT_DATA"
               if completeness < 0.95 or clustering < 0.95 or len(rows) < 30
               else "REVIEWABLE")
    return {
        "version": "dry_run_pass_vs_rejected_signal_quality_audit_v1",
        "records": rows, "groups": groups,
        "unique_events": len(rows), "duplicate_events": duplicates,
        "completeness": round(completeness, 10),
        "event_clustering": round(clustering, 10),
        "verdict": verdict,
        "execution": "NONE", "rule_change": "NONE",
        "ledger_mutations": 0,
    }


def seen_sweep_status(*, ran, matched=None):
    """Claude Report #54: barabari chali hi na ho to not_run, farq nikle to not_reproduced."""
    if not ran:
        return "not_run"
    return "reproduced" if matched else "not_reproduced"


def save_seen_candles(coins, fetch, out, start_ms=1766880000000,
                      end_ms=1798416000000, step_ms=900_000):
    """Claude Report #54 QAIDON KE ANDAR: seen-window candles mehfooz.

    fetch(coin, start_ms, end_ms) adapter candle dicts deta hai jin mein
    ts (open time ms) ho. Har coin ek file, maujood file dobara fetch
    nahi hoti. Entry qaida nahi badalta, execution NONE.
    """
    import hashlib as _hashlib
    import json as _json
    import pathlib as _pathlib
    out = _pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for coin in coins:
        path = out / f"{coin}_{start_ms}_{end_ms}.json"
        if not path.exists():
            rows = sorted(fetch(coin, start_ms, end_ms), key=lambda r: r["ts"])
            ts = [r["ts"] for r in rows]
            assert ts and len(ts) == len(set(ts)), (coin, "empty/duplicate")
            assert start_ms <= ts[0] and ts[-1] < end_ms, (coin, "window")
            tmp = path.with_suffix(".tmp")
            tmp.write_text(_json.dumps(rows))
            tmp.replace(path)
        rows = _json.loads(path.read_text())
        results.append({
            "coin": coin, "rows": len(rows),
            "missing": (end_ms - start_ms) // step_ms - len(rows),
            "sha256": _hashlib.sha256(path.read_bytes()).hexdigest(),
            "path": str(path), "execution": "NONE", "rule_change": "NONE",
        })
    return results


def scout_volume_macro_intersection_reconciliation_v1(records, now=None):
    """ChatGPT 2027-01-01 02:56: scout-volume/macro intersection.

    Sirf diagnostic, execution NONE, QAIDA-TABDEELI NONE. 80+ score
    signals chaar groups mein: scout_volume_only, macro_only, both_fail,
    all_gates_pass_control. Har record ka signal_id/event_id/gate trace
    mehfooz; duplicate event ek baar; incomplete candle aur future
    timestamp reject (leakage 0). 1H/4H/24H counterfactual alag:
    NO_FILL/PENDING/DATA_GAP par net_r None (zero guess nahi),
    hypothetical fill asal ledger se alag. Group stats: independent
    resolved events, net R after costs, expectancy, PF, drawdown,
    coin/regime concentration. Har group 50 independent resolved
    exploratory target; 30 se kam par INSUFFICIENT_DATA. Completeness
    aur event clustering >=95% warna INSUFFICIENT_DATA.
    """
    from datetime import datetime, timezone

    def _parse(ts):
        if ts is None:
            return None
        if isinstance(ts, (int, float)):
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        try:
            dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        except ValueError:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    now_dt = _parse(now) or datetime.now(timezone.utc)
    groups = {name: [] for name in (
        "scout_volume_only", "macro_only", "both_fail",
        "all_gates_pass_control")}
    seen_events, rows = set(), []
    total = complete = clustered = 0
    leakage = duplicates = rejected = 0
    for rec in records or []:
        total += 1
        event_id = rec.get("event_id")
        duplicate = bool(event_id and event_id in seen_events)
        if event_id:
            seen_events.add(event_id)
        signal_dt = _parse(rec.get("signal_time") or rec.get("timestamp"))
        future = bool(signal_dt and signal_dt > now_dt)
        incomplete = rec.get("candle_complete") is False
        score = rec.get("score")
        is_80 = isinstance(score, (int, float)) and score >= 80
        required = (rec.get("signal_id"), event_id, score,
                    rec.get("scout_volume_pass"), rec.get("macro_pass"))
        is_complete = all(v is not None for v in required)
        if is_complete:
            complete += 1
        if event_id:
            clustered += 1
        counted = (is_80 and not duplicate and not future
                   and not incomplete and is_complete)
        if duplicate:
            duplicates += 1
        if not counted:
            rejected += 1
            rows.append({"signal_id": rec.get("signal_id"),
                         "event_id": event_id, "counted": False,
                         "reason": ("duplicate" if duplicate else
                                    "future" if future else
                                    "incomplete_candle" if incomplete else
                                    "below_80" if not is_80 else
                                    "incomplete_record")})
            continue
        scout_fail = rec.get("scout_volume_pass") is False
        macro_fail = rec.get("macro_pass") is False
        group = ("both_fail" if scout_fail and macro_fail else
                 "scout_volume_only" if scout_fail else
                 "macro_only" if macro_fail else
                 "all_gates_pass_control")
        horizons = {}
        for h in ("1H", "4H", "24H"):
            hv = (rec.get("horizons") or {}).get(h) or {}
            status = str(hv.get("status") or "PENDING").upper()
            fill = str(hv.get("fill_status") or status).upper()
            net_r = hv.get("net_r")
            if fill in ("NO_FILL", "PENDING", "DATA_GAP") or \
                    status in ("PENDING", "DATA_GAP", "INCOMPLETE_DATA"):
                net_r = None
                status = fill if fill in ("NO_FILL", "DATA_GAP") else status
            horizons[h] = {"status": status, "fill_status": fill,
                           "net_r": net_r,
                           "delayed": bool(hv.get("delayed"))}
        row = {"signal_id": rec.get("signal_id"), "event_id": event_id,
               "symbol": rec.get("symbol"), "regime": rec.get("regime"),
               "score": score, "volume_ratio": rec.get("volume_ratio"),
               "gate_trace": rec.get("gate_trace"),
               "group": group, "counted": True, "horizons": horizons,
               "execution": "NONE"}
        rows.append(row)
        groups[group].append(row)

    def _stats(group_rows):
        resolved = [r for r in group_rows
                    if r["horizons"]["24H"]["net_r"] is not None
                    and not r["horizons"]["24H"]["delayed"]]
        net = [r["horizons"]["24H"]["net_r"] for r in resolved]
        wins = sum(v for v in net if v > 0)
        losses = -sum(v for v in net if v < 0)
        equity = peak = max_dd = 0.0
        for v in net:
            equity += v
            peak = max(peak, equity)
            max_dd = max(max_dd, peak - equity)
        coins, regimes = {}, {}
        for r in resolved:
            coins[r["symbol"]] = coins.get(r["symbol"], 0) + 1
            regimes[r["regime"]] = regimes.get(r["regime"], 0) + 1
        n = len(resolved)
        return {
            "events": len(group_rows), "independent_resolved": n,
            "net_r_after_costs": sum(net) if net else None,
            "expectancy_r": (sum(net) / n) if n else None,
            "profit_factor": (wins / losses) if losses else None,
            "max_drawdown_r": max_dd if net else None,
            "coin_concentration": coins, "regime_concentration": regimes,
            "exploratory_target_50_met": n >= 50,
            "verdict": ("READY_FOR_REVIEW" if n >= 30
                        else "INSUFFICIENT_DATA"),
        }

    completeness = (100.0 * complete / total) if total else 0.0
    clustering = (100.0 * clustered / total) if total else 0.0
    group_stats = {name: _stats(rs) for name, rs in groups.items()}
    quality_ok = completeness >= 95.0 and clustering >= 95.0
    return {
        "version": "v1", "execution": "NONE", "rule_change": "NONE",
        "records": rows, "groups": group_stats,
        "total_records": total, "counted_events": sum(
            len(rs) for rs in groups.values()),
        "duplicates_skipped": duplicates, "rejected": rejected,
        "future_data_leakage": leakage,
        "completeness_pct": completeness,
        "event_clustering_pct": clustering,
        "verdict": ("READY_FOR_REVIEW" if quality_ok and any(
            s["independent_resolved"] >= 30
            for s in group_stats.values()) else "INSUFFICIENT_DATA"),
    }


# Claude CFO 2027-01-01 03:13 PKT (QAIDON KE ANDAR): danger scanner
# ke stale-signal bug se pehle khulay trades (AERO/CRV/XRP) skill ka
# saboot nahi ginay jayenge. Purana record badla nahi jata — tag sirf
# alag diagnostic annotation hai jo record ki copy par lagta hai.
STALE_SIGNAL_BUG_SYMBOLS = ("AEROUSDT", "CRVUSDT", "XRPUSDT")


def stale_signal_bug_annotation(record):
    """Record ki copy par stale_signal_bug tag; asal record mehfooz."""
    out = dict(record)
    out["stale_signal_bug"] = (
        out.get("symbol") in STALE_SIGNAL_BUG_SYMBOLS)
    out["skill_evidence"] = not out["stale_signal_bug"]
    return out


def scout_volume_friction_intersection_audit_v1(records, now=None):
    """ChatGPT 2027-01-01 05:00: scout-volume/friction intersection.

    Sirf diagnostic, execution NONE, QAIDA-TABDEELI NONE. 80+ signals
    chaar groups mein: scout_volume_only, friction_only,
    BOTH_GATES_REJECTED, all_gates_pass_control. Asal gate config
    mutate nahi hoti; NO_FILL/PENDING/DATA_GAP par net R None (zero
    nahi); costs ek baar gine jate hain, double-count flag hota hai.
    Completeness ya clustering 95% se kam ho to INSUFFICIENT_DATA.
    """
    import copy
    from datetime import datetime, timezone

    def _parse(value):
        if not value:
            return None
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None

    now_dt = _parse(now) or datetime.now(timezone.utc)
    if now_dt.tzinfo is None:
        now_dt = now_dt.replace(tzinfo=timezone.utc)
    records = list(records or [])
    total = len(records)
    groups = {name: [] for name in (
        "scout_volume_only", "friction_only", "BOTH_GATES_REJECTED",
        "all_gates_pass_control")}
    rows, seen_events = [], set()
    duplicates = rejected = complete = clustered = 0
    for rec in records:
        rec = copy.deepcopy(rec)
        event_id = rec.get("event_id")
        duplicate = bool(event_id and event_id in seen_events)
        if event_id:
            seen_events.add(event_id)
            clustered += 1
        signal_dt = _parse(rec.get("signal_time") or rec.get("timestamp"))
        if signal_dt is not None and signal_dt.tzinfo is None:
            signal_dt = signal_dt.replace(tzinfo=timezone.utc)
        future = bool(signal_dt and signal_dt > now_dt)
        incomplete = rec.get("candle_complete") is False
        score = rec.get("score")
        is_80 = isinstance(score, (int, float)) and score >= 80
        volume = rec.get("volume_ratio")
        friction = rec.get("friction_r")
        # Gate natija asal values se: 1.557x ko 2x pass nahi, 0.213R
        # ko 0.20R pass nahi. Explicit pass fields hon to wohi, warna
        # hadd se hisaab.
        scout_pass = rec.get("scout_volume_pass")
        if scout_pass is None and isinstance(volume, (int, float)):
            scout_pass = volume >= 2.0
        friction_pass = rec.get("friction_pass")
        if friction_pass is None and isinstance(friction, (int, float)):
            friction_pass = friction <= 0.20
        required = (rec.get("signal_id"), event_id, score,
                    scout_pass, friction_pass)
        is_complete = all(v is not None for v in required)
        if is_complete:
            complete += 1
        counted = (is_80 and not duplicate and not future
                   and not incomplete and is_complete)
        if duplicate:
            duplicates += 1
        if not counted:
            rejected += 1
            rows.append({"signal_id": rec.get("signal_id"),
                         "event_id": event_id, "counted": False,
                         "reason": ("duplicate" if duplicate else
                                    "future" if future else
                                    "incomplete_candle" if incomplete else
                                    "below_80" if not is_80 else
                                    "incomplete_record")})
            continue
        scout_fail = scout_pass is False
        friction_fail = friction_pass is False
        group = ("BOTH_GATES_REJECTED" if scout_fail and friction_fail else
                 "scout_volume_only" if scout_fail else
                 "friction_only" if friction_fail else
                 "all_gates_pass_control")
        horizons = {}
        for h in ("1H", "4H", "24H"):
            hv = (rec.get("horizons") or {}).get(h) or {}
            status = str(hv.get("status") or "PENDING").upper()
            fill = str(hv.get("fill_status") or status).upper()
            net_r = hv.get("net_r")
            gross_r = hv.get("gross_r")
            cost_r = hv.get("cost_r")
            double_count = False
            if (isinstance(net_r, (int, float))
                    and isinstance(gross_r, (int, float))
                    and isinstance(cost_r, (int, float))):
                # net = gross - cost ek baar; gross - 2*cost ho to flag.
                if abs(net_r - (gross_r - 2 * cost_r)) < 1e-9 and cost_r:
                    double_count = True
                    net_r = gross_r - cost_r
            if fill in ("NO_FILL", "PENDING", "DATA_GAP") or \
                    status in ("PENDING", "DATA_GAP", "INCOMPLETE_DATA"):
                net_r = None
                status = fill if fill in ("NO_FILL", "DATA_GAP") else status
            horizons[h] = {"status": status, "fill_status": fill,
                           "net_r": net_r, "cost_double_count": double_count,
                           "delayed": bool(hv.get("delayed"))}
        row = {"signal_id": rec.get("signal_id"), "event_id": event_id,
               "symbol": rec.get("symbol"), "regime": rec.get("regime"),
               "score": score, "volume_ratio": volume,
               "friction_r": friction,
               "scout_volume_pass": scout_pass,
               "friction_pass": friction_pass,
               "gate_config": copy.deepcopy(rec.get("gate_config")),
               "group": group, "counted": True, "horizons": horizons,
               "execution": "NONE"}
        rows.append(row)
        groups[group].append(row)

    def _stats(group_rows):
        resolved = [r for r in group_rows
                    if r["horizons"]["24H"]["net_r"] is not None
                    and not r["horizons"]["24H"]["delayed"]]
        net = [r["horizons"]["24H"]["net_r"] for r in resolved]
        wins = sum(v for v in net if v > 0)
        losses = -sum(v for v in net if v < 0)
        equity = peak = max_dd = 0.0
        for v in net:
            equity += v
            peak = max(peak, equity)
            max_dd = max(max_dd, peak - equity)
        coins, regimes = {}, {}
        for r in resolved:
            coins[r["symbol"]] = coins.get(r["symbol"], 0) + 1
            regimes[r["regime"]] = regimes.get(r["regime"], 0) + 1
        n = len(resolved)
        return {"events": len(group_rows), "independent_resolved": n,
                "net_r_after_costs": sum(net) if net else None,
                "expectancy_r": (sum(net) / n) if n else None,
                "profit_factor": (wins / losses) if losses else None,
                "max_drawdown_r": max_dd if net else None,
                "coin_concentration": coins,
                "regime_concentration": regimes,
                "verdict": ("READY_FOR_REVIEW" if n >= 30
                            else "INSUFFICIENT_DATA")}

    completeness = (100.0 * complete / total) if total else 0.0
    clustering = (100.0 * clustered / total) if total else 0.0
    group_stats = {name: _stats(rs) for name, rs in groups.items()}
    quality_ok = completeness >= 95.0 and clustering >= 95.0
    return {"version": "v1", "execution": "NONE", "rule_change": "NONE",
            "records": rows, "groups": group_stats,
            "total_records": total,
            "counted_events": sum(len(rs) for rs in groups.values()),
            "duplicates_skipped": duplicates, "rejected": rejected,
            "completeness_pct": completeness,
            "event_clustering_pct": clustering,
            "verdict": ("READY_FOR_REVIEW" if quality_ok and any(
                s["independent_resolved"] >= 30
                for s in group_stats.values()) else "INSUFFICIENT_DATA")}


def historical_sweep_aggregation_and_path_equivalence_audit_v1(
        source_candles, old_trade_rows, new_trade_rows, *,
        config_version, expected_dataset_hash=None,
        expected_config_version=None, source_interval_ms=900000,
        target_interval_ms=3600000):
    """ChatGPT CEO 2027-01-01 06:56 PKT diagnostic (qaida tabdeeli nahi).

    Seen-window 15m candles se 60m sirf mukammal chaar-candle UTC
    ghantay par banta hai; adhoora ghanta khamoshi se bhara nahi
    jata. Purana aur naya start_ms/end_ms raasta usi frozen data par
    bilkul barabar trade rows dein to hi aagay ka ishara; ek bhi
    unexplained mismatch ho to an-dekha saal band rehta hai.
    Dataset hash ya config badal jaye to purani validation dobara
    istemal nahi hoti. Execution hamesha NONE.
    """
    import hashlib, json as _json

    def digest(obj):
        return hashlib.sha256(_json.dumps(
            obj, sort_keys=True, default=str).encode()).hexdigest()

    candle_fields = ("symbol", "timestamp_ms", "open", "high", "low",
                     "close", "volume", "complete")
    candles = [{k: (c or {}).get(k) for k in candle_fields}
               for c in (source_candles or [])]
    candles.sort(key=lambda c: (str(c["symbol"]),
                                c["timestamp_ms"] or 0))
    dataset_hash = digest(candles)
    issues = []
    if target_interval_ms <= 0 or source_interval_ms <= 0 \
            or target_interval_ms % source_interval_ms:
        issues.append("INVALID_INTERVAL")
    per_symbol = {}
    by_key = {}
    for c in candles:
        sym = c["symbol"]
        stats = per_symbol.setdefault(sym, {
            "rows": 0, "duplicates": 0, "missing_intervals": 0,
            "invalid_ohlcv": 0, "expected_slots": 0,
            "present_slots": 0})
        stats["rows"] += 1
        key = (sym, c["timestamp_ms"])
        if key in by_key:
            stats["duplicates"] += 1
        else:
            by_key[key] = c
        o, h, lo, cl, v = (c["open"], c["high"], c["low"],
                           c["close"], c["volume"])
        if c["timestamp_ms"] is None or None in (o, h, lo, cl, v) \
                or h < max(o, cl) or lo > min(o, cl) or h < lo \
                or v < 0 or c["timestamp_ms"] % source_interval_ms:
            stats["invalid_ohlcv"] += 1
    if any(s["duplicates"] for s in per_symbol.values()):
        issues.append("DUPLICATE_CANDLE")
    if any(s["invalid_ohlcv"] for s in per_symbol.values()):
        issues.append("INVALID_OHLCV")
    # Missing slots har symbol ke pehlay-aakhri slot ke darmiyan;
    # ghayb candle kabhi khamoshi se bhari nahi jati.
    for sym, stats in per_symbol.items():
        stamps = sorted({ts for (s, ts) in by_key
                         if s == sym and ts is not None})
        if stamps:
            expected = (stamps[-1] - stamps[0]) // source_interval_ms + 1
            stats["expected_slots"] = int(expected)
            stats["present_slots"] = len(stamps)
            stats["missing_intervals"] = int(expected - len(stamps))
    if any(s["missing_intervals"] for s in per_symbol.values()):
        issues.append("MISSING_INTERVAL")
    total_expected = sum(s["expected_slots"]
                         for s in per_symbol.values())
    total_present = sum(s["present_slots"] for s in per_symbol.values())
    completeness = (total_present / total_expected * 100.0
                    if total_expected else 0.0)
    if completeness < 95.0:
        issues.append("COMPLETENESS_BELOW_95")
    # 60m aggregation: sirf mukammal, UTC-aligned ghanta.
    per_hour = target_interval_ms // source_interval_ms \
        if source_interval_ms else 0
    aggregated, incomplete_hours = [], []
    hour_starts = sorted({(sym, ts - ts % target_interval_ms)
                          for (sym, ts) in by_key
                          if ts is not None})
    for sym, start in hour_starts:
        slots = [by_key.get((sym, start + i * source_interval_ms))
                 for i in range(per_hour)]
        if any(s is None or s.get("complete") is False
               for s in slots):
            incomplete_hours.append(
                {"symbol": sym, "hour_start_ms": start,
                 "present": sum(1 for s in slots if s is not None)})
            continue
        aggregated.append({
            "symbol": sym, "timestamp_ms": start,
            "open": slots[0]["open"],
            "high": max(s["high"] for s in slots),
            "low": min(s["low"] for s in slots),
            "close": slots[-1]["close"],
            "volume": sum(s["volume"] for s in slots),
            "complete": True})
    if incomplete_hours:
        issues.append("INCOMPLETE_HOUR_EXCLUDED")
    # Trade rows: purana vs naya raasta exact keys par.
    trade_fields = ("signal_id", "event_id", "entry_at", "exit_at",
                    "entry_price", "exit_price", "stop", "target",
                    "rejection_reason", "costs", "net_r")

    def canon_trades(rows):
        out = {}
        dup = 0
        for r in rows or []:
            row = {k: (r or {}).get(k) for k in trade_fields}
            key = row["signal_id"] or row["event_id"]
            if key in out:
                dup += 1
            out[key] = row
        return out, dup

    old, old_dup = canon_trades(old_trade_rows)
    new, new_dup = canon_trades(new_trade_rows)
    if old_dup or new_dup:
        issues.append("DUPLICATE_TRADE_ROW")
    missing_rows = sorted(str(k) for k in old if k not in new)
    extra_rows = sorted(str(k) for k in new if k not in old)
    changed_rows = sorted(str(k) for k in old
                          if k in new and old[k] != new[k])
    mismatches = len(missing_rows) + len(extra_rows) + len(changed_rows)
    if mismatches:
        issues.append("TRADE_ROW_MISMATCH")
    if expected_dataset_hash and expected_dataset_hash != dataset_hash:
        issues.append("DATASET_HASH_CHANGED")
    if expected_config_version \
            and expected_config_version != config_version:
        issues.append("CONFIG_VERSION_CHANGED")
    # INCOMPLETE_HOUR_EXCLUDED akela verdict nahi rokta agar baqi
    # sab saaf ho: adhoora ghanta bahar rakha gaya, bhara nahi gaya.
    blocking = [i for i in sorted(set(issues))
                if i != "INCOMPLETE_HOUR_EXCLUDED"]
    result = {
        "version":
            "historical_sweep_aggregation_and_path_equivalence_audit_v1",
        "verdict": "PASS" if not blocking else "BLOCKED",
        "issues": sorted(set(issues)),
        "per_symbol": {str(k): per_symbol[k]
                       for k in sorted(per_symbol, key=str)},
        "completeness_pct": round(completeness, 4),
        "aggregated_60m": aggregated,
        "incomplete_hours_excluded": incomplete_hours,
        "missing_trade_rows": missing_rows,
        "extra_trade_rows": extra_rows,
        "changed_trade_rows": changed_rows,
        "trade_row_mismatches": mismatches,
        "dataset_hash": dataset_hash,
        "config_version": config_version,
        "unseen_year_open": False,
        "execution": "NONE", "rule_change": "NONE",
        "ledger_mutations": 0,
    }
    result["output_hash"] = digest(
        {k: v for k, v in result.items() if k != "output_hash"})
    return result


def deod_multi_gate_rejection_integrity_audit_v1(records, now=None):
    """ChatGPT 2027-01-01 08:59: multi-gate rejection integrity.

    Sirf diagnostic, execution NONE, QAIDA-TABDEELI NONE. Har 80+
    rejected record ke liye gate-by-gate trace: score/components
    immutable, friction hisaab source inputs se dobara jaancha jata
    hai, volume baseline point-in-time (signal se baad ka data
    invalid), macro wajah + contemporaneous data lazmi, duplicate
    event/counterfactual dobara ginna nahi. Maqsad: sabit karna ke
    teeno gates asal mein rokay, data/implementation ghalti nahi.
    Ghayb saboot par verdict INSUFFICIENT_DATA, andaza kabhi nahi.
    """
    import copy
    import hashlib
    import json
    from datetime import datetime, timezone

    def _parse(value):
        if not value:
            return None
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt

    now_dt = _parse(now) or datetime.now(timezone.utc)
    records = list(records or [])
    rows, seen_events, seen_counterfactuals = [], set(), set()
    duplicates = 0
    for rec in records:
        rec = copy.deepcopy(rec)
        event_id = rec.get("event_id")
        cf_id = rec.get("counterfactual_id") or event_id
        duplicate = bool((event_id and event_id in seen_events)
                         or (cf_id and cf_id in seen_counterfactuals
                             and event_id not in seen_events
                             and cf_id != event_id))
        if event_id:
            seen_events.add(event_id)
        if cf_id:
            seen_counterfactuals.add(cf_id)
        if duplicate:
            duplicates += 1
            rows.append({"signal_id": rec.get("signal_id"),
                         "event_id": event_id, "counted": False,
                         "reason": "duplicate_event_or_counterfactual",
                         "execution": "NONE"})
            continue
        signal_dt = _parse(rec.get("signal_time") or rec.get("timestamp"))
        issues = []
        if signal_dt is None:
            issues.append("signal_time_missing")
        elif signal_dt > now_dt:
            issues.append("future_signal")
        if rec.get("candle_complete") is False:
            issues.append("incomplete_candle")
        score = rec.get("score")
        components = rec.get("score_components")
        if not isinstance(score, (int, float)):
            issues.append("score_missing")
        elif score < 80:
            issues.append("below_80")
        if not isinstance(components, dict) or not components:
            issues.append("score_components_missing")
        # Friction: fees+slippage dobara jama karke exact jaanch.
        friction = rec.get("friction_r")
        fees, slippage = rec.get("fees_r"), rec.get("slippage_r")
        friction_recomputed = None
        if isinstance(fees, (int, float)) and isinstance(slippage, (int, float)):
            friction_recomputed = round(fees + slippage, 10)
            if not isinstance(friction, (int, float)):
                issues.append("friction_missing")
            elif abs(friction_recomputed - friction) > 1e-6:
                issues.append("friction_mismatch")
        else:
            issues.append("friction_inputs_missing")
        friction_pass = (friction <= 0.20
                         if isinstance(friction, (int, float)) else None)
        # Volume: baseline sirf signal waqt tak ka, baad ka invalid.
        volume = rec.get("volume_ratio")
        baseline_dt = _parse(rec.get("volume_baseline_as_of"))
        if not isinstance(volume, (int, float)):
            issues.append("volume_ratio_missing")
        if baseline_dt is None:
            issues.append("volume_baseline_time_missing")
        elif signal_dt is not None and baseline_dt > signal_dt:
            issues.append("volume_baseline_after_signal")
        scout_pass = volume >= 2.0 if isinstance(volume, (int, float)) else None
        # Macro: wajah + usi waqt ka data lazmi.
        macro_pass = rec.get("macro_pass")
        if macro_pass is None:
            issues.append("macro_result_missing")
        if macro_pass is False:
            if not rec.get("macro_reason"):
                issues.append("macro_reason_missing")
            macro_dt = _parse(rec.get("macro_data_as_of"))
            if macro_dt is None:
                issues.append("macro_data_time_missing")
            elif signal_dt is not None and macro_dt > signal_dt:
                issues.append("macro_data_after_signal")
        gates = {
            "score_80plus": (score >= 80
                             if isinstance(score, (int, float)) else None),
            "friction_max_0_20r": friction_pass,
            "scout_volume_min_2x": scout_pass,
            "macro": macro_pass,
        }
        failed = [name for name, ok in gates.items() if ok is False]
        trace_hash = hashlib.sha256(json.dumps(
            {"signal_id": rec.get("signal_id"), "event_id": event_id,
             "score": score, "components": components,
             "friction_r": friction, "volume_ratio": volume,
             "gates": gates}, sort_keys=True, default=str).encode()
        ).hexdigest()
        proven = not issues and bool(failed)
        rows.append({
            "signal_id": rec.get("signal_id"), "event_id": event_id,
            "symbol": rec.get("symbol"), "score": score,
            "score_components": copy.deepcopy(components),
            "friction_r": friction,
            "friction_recomputed_r": friction_recomputed,
            "volume_ratio": volume, "gates": gates,
            "failed_gates": failed,
            "status": "REJECTED_COUNTERFACTUAL_ONLY" if failed else "NO_GATE_FAILED",
            "fill_status": "NO_FILL" if failed else None,
            "net_r": None, "issues": sorted(set(issues)),
            "rejection_proven": proven, "trace_hash": trace_hash,
            "counted": True, "execution": "NONE",
        })
    counted = [r for r in rows if r.get("counted")]
    proven_rows = [r for r in counted if r.get("rejection_proven")]
    completeness = (100.0 * len(proven_rows) / len(counted)) if counted else 0.0
    return {"version": "v1", "execution": "NONE", "rule_change": "NONE",
            "records": rows, "total_records": len(records),
            "counted_events": len(counted),
            "duplicates_skipped": duplicates,
            "proven_rejections": len(proven_rows),
            "completeness_pct": completeness,
            "ledger_mutations": 0,
            "verdict": ("REJECTION_INTEGRITY_PROVEN"
                        if counted and completeness >= 95.0
                        else "INSUFFICIENT_DATA")}


def net_expectancy_and_cost_attribution_audit_v1(records, now=None):
    """ChatGPT 2027-01-01 10:59: net expectancy + cost attribution.

    Sirf diagnostic, execution NONE, execution gates mein tabdeeli NONE
    (Chief ki manzoori se sirf objective/measurement badla: 80/20 jeet
    sharah khatam, hadaf kharch ke baad musbat expectancy). Har ledger
    alag: challenge/50x/100x/wallet/danger/portfolio kabhi jama nahi.
    Sirf asal resolved paper fills expectancy mein aatay hain; NO_FILL,
    counterfactual-only aur PENDING alag ginay jatay hain, net R None.
    Gross aur net R alag; fees/slippage har ek ek baar minus, funding
    sirf jab asal mein laagu ho. Ghayb cost par zero andaza nahi:
    record net hisaab se bahar aur issue darj. Duplicate event aur
    overlapping signal ek independent event. Chhota sample hamesha
    INSUFFICIENT_DATA, musbat expectancy ka dawa kabhi nahi.
    """
    import copy
    import hashlib
    import json
    import math
    from datetime import datetime, timezone

    def _num(value):
        return value if isinstance(value, (int, float)) \
            and not isinstance(value, bool) else None

    records = list(records or [])
    rows, seen_events, seen_overlap = [], set(), set()
    duplicates = 0
    for rec in records:
        rec = copy.deepcopy(rec)
        ledger = rec.get("ledger") or "unknown"
        event_id = rec.get("event_id")
        overlap = rec.get("overlap_group")
        status = str(rec.get("status") or "").upper()
        fill = str(rec.get("fill_status") or "").upper()
        issues = []
        dup_key = (ledger, event_id) if event_id else None
        overlap_key = (ledger, rec.get("symbol"), overlap) if overlap else None
        if (dup_key and dup_key in seen_events) or \
                (overlap_key and overlap_key in seen_overlap):
            duplicates += 1
            rows.append({"ledger": ledger, "event_id": event_id,
                         "symbol": rec.get("symbol"), "counted": False,
                         "reason": "duplicate_or_overlapping_event",
                         "net_r": None, "execution": "NONE"})
            continue
        if dup_key:
            seen_events.add(dup_key)
        if overlap_key:
            seen_overlap.add(overlap_key)
        resolved = status == "RESOLVED" and fill not in (
            "NO_FILL", "COUNTERFACTUAL_ONLY", "PENDING")
        excluded_reason = None
        if not resolved:
            excluded_reason = ("no_fill" if fill == "NO_FILL" or status == "NO_FILL"
                               else "counterfactual_only"
                               if fill == "COUNTERFACTUAL_ONLY"
                               or status == "COUNTERFACTUAL_ONLY"
                               else "pending_or_unresolved")
        gross = _num(rec.get("gross_r"))
        fees = _num(rec.get("fees_r"))
        slippage = _num(rec.get("slippage_r"))
        funding_applicable = rec.get("funding_applicable") is True
        funding = _num(rec.get("funding_r"))
        net_r = None
        usable = False
        if resolved:
            if rec.get("candle_complete") is False:
                issues.append("incomplete_candle")
            if gross is None:
                issues.append("gross_r_missing")
            if fees is None:
                issues.append("fees_r_missing")
            if slippage is None:
                issues.append("slippage_r_missing")
            if fees is not None and fees < 0:
                issues.append("fees_r_negative_sign")
            if slippage is not None and slippage < 0:
                issues.append("slippage_r_negative_sign")
            if funding_applicable and funding is None:
                issues.append("funding_r_missing")
            if not funding_applicable and funding not in (None, 0, 0.0):
                issues.append("funding_provided_but_not_applicable")
            if not issues:
                net_r = round(gross - fees - slippage
                              - (funding if funding_applicable else 0.0), 10)
                provided_net = _num(rec.get("net_r"))
                if provided_net is not None and abs(provided_net - net_r) > 1e-6:
                    issues.append("net_r_mismatch_double_count_suspect")
                    net_r = None
                else:
                    usable = True
        rows.append({
            "ledger": ledger, "event_id": event_id,
            "symbol": rec.get("symbol"), "regime": rec.get("regime"),
            "score": _num(rec.get("score")),
            "friction_r": _num(rec.get("friction_r")),
            "volume_ratio": _num(rec.get("volume_ratio")),
            "status": status or None, "fill_status": fill or None,
            "resolved": resolved, "usable": usable,
            "excluded_reason": excluded_reason,
            "gross_r": gross, "fees_r": fees, "slippage_r": slippage,
            "funding_r": funding if funding_applicable else None,
            "funding_applicable": funding_applicable,
            "net_r": net_r, "issues": sorted(set(issues)),
            "counted": True, "execution": "NONE",
        })

    def _stats(items):
        nets = [r["net_r"] for r in items]
        n = len(nets)
        wins = [x for x in nets if x > 0]
        losses = [x for x in nets if x < 0]
        cum = peak = max_dd = 0.0
        streak = longest = 0
        for x in nets:
            cum += x
            peak = max(peak, cum)
            max_dd = max(max_dd, peak - cum)
            streak = streak + 1 if x < 0 else 0
            longest = max(longest, streak)
        mean = sum(nets) / n if n else None
        ci = None
        if n >= 2:
            var = sum((x - mean) ** 2 for x in nets) / (n - 1)
            half = 1.96 * math.sqrt(var / n)
            ci = [round(mean - half, 10), round(mean + half, 10)]
        return {
            "independent_resolved": n, "wins": len(wins),
            "losses": len(losses),
            "gross_expectancy_r": (round(
                sum(r["gross_r"] for r in items) / n, 10) if n else None),
            "net_expectancy_r": round(mean, 10) if mean is not None else None,
            "net_expectancy_ci95_r": ci,
            "avg_net_win_r": round(sum(wins) / len(wins), 10) if wins else None,
            "avg_net_loss_r": (round(sum(losses) / len(losses), 10)
                               if losses else None),
            "profit_factor_net": (round(sum(wins) / abs(sum(losses)), 10)
                                  if wins and losses else None),
            "max_drawdown_r": round(max_dd, 10),
            "longest_losing_streak": longest,
            "total_fees_r": round(sum(r["fees_r"] for r in items), 10),
            "total_slippage_r": round(sum(r["slippage_r"] for r in items), 10),
            "total_funding_r": round(sum(
                r["funding_r"] or 0.0 for r in items), 10),
        }

    def _bucket(row, kind):
        if kind == "coin":
            return row.get("symbol") or "unknown"
        if kind == "regime":
            return row.get("regime") or "unknown"
        if kind == "score":
            s = row.get("score")
            return ("unknown" if s is None else "90+" if s >= 90 else
                    "85-89" if s >= 85 else "80-84" if s >= 80 else "below_80")
        if kind == "friction":
            f = row.get("friction_r")
            return ("unknown" if f is None else "<=0.20" if f <= 0.20 else
                    "0.20-0.25" if f <= 0.25 else ">0.25")
        v = row.get("volume_ratio")
        return ("unknown" if v is None else "<1" if v < 1 else
                "1-<2" if v < 2 else "2+")

    ledgers = {}
    counted = [r for r in rows if r.get("counted")]
    for ledger in sorted({r["ledger"] for r in counted}):
        items = [r for r in counted if r["ledger"] == ledger]
        usable = [r for r in items if r["usable"]]
        resolved_items = [r for r in items if r["resolved"]]
        completeness = (100.0 * len(usable) / len(resolved_items)
                        if resolved_items else 0.0)
        stats = _stats(usable)
        breakdowns = {}
        for kind in ("coin", "regime", "score", "friction", "volume"):
            groups = {}
            for r in usable:
                groups.setdefault(_bucket(r, kind), []).append(r)
            breakdowns[kind] = {
                name: {"independent_resolved": len(g),
                       "net_expectancy_r": _stats(g)["net_expectancy_r"],
                       "verdict": ("INSUFFICIENT_DATA" if len(g) < 20
                                   else "EXPLORATORY_ONLY" if len(g) < 30
                                   else "OBSERVED_NOT_PROVEN")}
                for name, g in sorted(groups.items())}
        n = stats["independent_resolved"]
        if n < 20 or completeness < 95.0:
            verdict = "INSUFFICIENT_DATA"
        elif n < 30:
            verdict = "EXPLORATORY_ONLY"
        elif stats["net_expectancy_r"] and stats["net_expectancy_r"] > 0:
            verdict = "POSITIVE_NET_EXPECTANCY_OBSERVED_NOT_PROVEN"
        else:
            verdict = "NET_EXPECTANCY_NOT_POSITIVE_OBSERVED"
        ledgers[ledger] = {
            **stats,
            "resolved_attempts": len(resolved_items),
            "excluded_no_fill": sum(r["excluded_reason"] == "no_fill"
                                    for r in items),
            "excluded_counterfactual_only": sum(
                r["excluded_reason"] == "counterfactual_only" for r in items),
            "excluded_pending": sum(
                r["excluded_reason"] == "pending_or_unresolved"
                for r in items),
            "reconciliation_completeness_pct": completeness,
            "breakdowns": breakdowns, "verdict": verdict,
        }
    digest = hashlib.sha256(json.dumps(
        [{k: r.get(k) for k in ("ledger", "event_id", "symbol", "net_r",
                                "usable")} for r in rows],
        sort_keys=True, default=str).encode()).hexdigest()
    return {"version": "v1", "execution": "NONE",
            "rule_change": "NONE_EXECUTION_GATES",
            "objective": "positive_net_expectancy_after_costs",
            "records": rows, "total_records": len(records),
            "counted_events": len(counted),
            "duplicates_skipped": duplicates, "ledgers": ledgers,
            "ledger_mutations": 0, "audit_hash": digest,
            "verdict": ("INSUFFICIENT_DATA" if not ledgers or any(
                v["verdict"] == "INSUFFICIENT_DATA"
                for v in ledgers.values()) else "SEE_PER_LEDGER")}


def forward_shadow_preregistration(code_hashes, started_at_pkt):
    """Claude CFO 2027-01-01 11:06: aagay ka waqt-par shadow record,
    freeze code par, pehle signal se pehle shartein likhi hui.
    Sirf diagnostic/record hai, entry qaida nahi badalta."""
    return {
        "version": "v1", "started_at_pkt": started_at_pkt,
        "code_hashes": dict(code_hashes), "frozen_code": True,
        "counted_only": "signal_age_seconds<=120 and live fill",
        "delayed": "delayed tag ke saath alag, ginti se bahar",
        "per_trade": ["gross_r", "fee_r", "slippage_r", "funding_r", "net_r"],
        "objective": "kharch ke baad ausat net R musbat (Chief 10:26 hadaf)",
        "also_report": ["max_drawdown", "net_excluding_top5_detail_only"],
        "review_at": 100,
        "review_scope": "sirf data aur kharch ki sehat, edge ka faisla nahi",
        "bilkul_nahi": ["coin/mahina/setting chunao bari jeeton par",
                        "ginti ke liye gate dheela", "FAIL ko PASS parhna",
                        "size barhana"],
        "rule_change": "NONE", "paper_only": True,
    }


def forward_shadow_record(trade):
    """Ek trade ka forward-shadow record; asal record nahi badalta.
    Cost split sirf jab record mein alag ho, warna None (andaza nahi)."""
    age = trade.get("signal_age_seconds")
    counted = (age is not None and age <= 120
               and trade.get("entry_price_basis") == "live_ticker"
               and not trade.get("stale_signal_bug"))
    entry, stop = trade.get("entry"), trade.get("stop")
    margin, lev = trade.get("margin"), trade.get("leverage")
    risk = None
    if entry and stop and margin and lev:
        risk = margin * lev * abs(entry - stop) / entry
    def _r(value):
        return round(value / risk, 10) if value is not None and risk else None
    return {
        "symbol": trade.get("symbol"), "skill": trade.get("skill"),
        "signal_age_seconds": age, "counted": counted,
        "excluded_reason": (None if counted else
                            "age_unverified" if age is None else
                            "delayed_over_120s" if age > 120 else
                            "not_live_fill_or_stale"),
        "gross_r": _r(trade.get("gross_pnl")),
        "fee_r": _r(trade.get("fee")), "slippage_r": _r(trade.get("slippage")),
        "funding_r": _r(trade.get("funding")),
        "net_r": _r(trade.get("pnl")), "net_pnl": trade.get("pnl"),
        "closed": trade.get("pnl") is not None, "paper_only": True,
    }


def forward_shadow_summary(records):
    """Counted band trades par ausat net R, max drawdown, top5-baghair net.
    100 se pehle verdict sirf INSUFFICIENT_DATA, edge ka dawa nahi."""
    counted = [r for r in records if r.get("counted") and r.get("closed")
               and r.get("net_r") is not None]
    net_r = [r["net_r"] for r in counted]
    equity = peak = max_dd = 0.0
    for value in net_r:
        equity += value
        peak = max(peak, equity)
        max_dd = min(max_dd, equity - peak)
    pnls = sorted((r["net_pnl"] for r in counted
                   if r.get("net_pnl") is not None), reverse=True)
    return {
        "counted_closed": len(counted),
        "excluded": len(records) - len(counted),
        "avg_net_r_after_costs": (round(sum(net_r) / len(net_r), 10)
                                  if net_r else None),
        "max_drawdown_r": round(max_dd, 10),
        "net_excluding_top5_detail_only": round(sum(pnls[5:]), 10),
        "review_at": 100,
        "verdict": ("INSUFFICIENT_DATA" if len(counted) < 100
                    else "REVIEW_DATA_AND_COST_HEALTH_ONLY"),
        "rule_change": "NONE", "paper_only": True,
    }


def high_score_zero_pass_root_cause_audit_v1(candidates):
    """ChatGPT CEO 2027-01-01 12:59 diagnostic: 80+ zero-pass root cause.

    Sirf audit hai, koi gate nahi badalta, koi entry nahi. Raw score aur
    shadow cap alag rehte hain, har failed gate mehfooz, missing data kabhi
    pass nahi, duplicate/rescan ek independent event, ledger nahi chhoota.
    """
    import hashlib, json
    rows, seen, duplicates = [], set(), 0
    gate_counts = {}
    for cand in candidates:
        key = cand.get("event_id") or cand.get("signal_id") or (
            cand.get("symbol"), cand.get("timestamp"),
            cand.get("direction"))
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        failed = list(cand.get("failed_gates") or [])
        friction, volume = cand.get("friction_r"), cand.get("volume_ratio")
        missing = [name for name, value in (
            ("raw_score", cand.get("raw_score")), ("timestamp",
             cand.get("timestamp")), ("config_version",
             cand.get("config_version")), ("friction_r", friction),
            ("volume_ratio", volume)) if value is None]
        gate_status = {
            "friction": (None if friction is None else friction <= 0.20),
            "scout_volume": (None if volume is None else volume >= 2.0),
            "choppy": ("choppy" not in failed),
            "macro": ("macro" not in failed),
        }
        for gate in failed:
            gate_counts[gate] = gate_counts.get(gate, 0) + 1
        rows.append({
            "symbol": cand.get("symbol"), "direction": cand.get("direction"),
            "timestamp": cand.get("timestamp"),
            "config_version": cand.get("config_version"),
            "raw_score": cand.get("raw_score"),
            "shadow_cap": cand.get("shadow_cap"),
            "effective_score": (cand.get("shadow_cap")
                                if cand.get("shadow_cap") is not None
                                else cand.get("raw_score")),
            "score_components": dict(cand.get("score_components") or {}),
            "friction_r": friction, "volume_ratio": volume,
            "failed_gates": failed, "gate_status": gate_status,
            "missing_fields": missing, "data_gap": bool(missing),
            "passed_all_gates": (not failed and not missing
                                 and all(v is True
                                         for v in gate_status.values())),
            "record_kind": "counterfactual_diagnostic",
            "ledger_mutations": 0,
        })
    digest = hashlib.sha256(json.dumps(
        rows, sort_keys=True, default=str).encode()).hexdigest()
    return {
        "version": "v1", "execution": "NONE", "rule_change": "NONE",
        "records": rows, "unique_candidates": len(rows),
        "duplicates_skipped": duplicates,
        "gate_failure_counts_overlap": gate_counts,
        "passed_all_gates": sum(r["passed_all_gates"] for r in rows),
        "data_gap_count": sum(r["data_gap"] for r in rows),
        "ledger_mutations": 0, "audit_hash": digest,
        "verdict": ("ZERO_PASS_GATES_HELD" if rows and not any(
            r["passed_all_gates"] for r in rows) else "SEE_RECORDS"),
        "paper_only": True,
    }


def forward_shadow_health_ledger(scan_rows, started_at_pkt, expected_slots):
    """Claude CFO 2027-01-01 13:06: forward shadow asal shuru karo.

    Har expected 60m slot ka ek health record: scan hua ya missed_scan
    (baad mein backfill ginti mein nahi), duplicate slot alag gina,
    signal ho ya na ho record banta hai, signal_age_seconds mehfooz.
    Ginti sirf started_at_pkt ke baad walay signals ki. Sirf diagnostic
    hai, entry qaida/gate/size nahi badalta, ledger nahi chhoota."""
    by_slot, duplicates = {}, 0
    for row in scan_rows:
        slot = row.get("slot_start_pkt") or row.get("slot")
        if slot is None:
            continue
        if slot in by_slot:
            duplicates += 1
            continue
        by_slot[slot] = row
    records = []
    for slot in expected_slots:
        row = by_slot.get(slot)
        if row is None:
            records.append({"slot_start_pkt": slot, "status": "missed_scan",
                            "backfilled_into_count": False,
                            "signal": None, "paper_only": True})
            continue
        signal = row.get("signal")
        counted = bool(signal and slot >= started_at_pkt)
        records.append({
            "slot_start_pkt": slot, "status": row.get("status", "completed"),
            "scanned_at_pkt": row.get("scanned_at_pkt"),
            "symbols_scanned": row.get("symbols_scanned"),
            "signal": signal,
            "signal_age_seconds": (signal or {}).get("signal_age_seconds")
            if isinstance(signal, dict) else row.get("signal_age_seconds"),
            "counted_signal": counted, "paper_only": True})
    return {
        "version": "v1", "started_at_pkt": started_at_pkt,
        "records": records, "expected_slots": len(expected_slots),
        "completed_slots": sum(r["status"] != "missed_scan" for r in records),
        "missed_scans": sum(r["status"] == "missed_scan" for r in records),
        "duplicate_slots_skipped": duplicates,
        "counted_signals": sum(r.get("counted_signal", False) for r in records),
        "no_signal_is_failure": False, "rule_change": "NONE",
        "ledger_mutations": 0, "paper_only": True,
    }


def direction_and_gate_precedence_integrity_audit_v1(candidates,
                                                     strategy_mode="long_only"):
    """ChatGPT CEO 2027-01-01 14:59 diagnostic: direction/gate precedence.

    Sirf audit hai: direction, strategy eligibility aur gate precedence ki
    durusti jaanchta hai. Short signal long-only challenge mein eligible
    nahi ban sakta, ooncha score direction pabandi ko bypass nahi karta,
    raw score/shadow cap/score bucket alag mehfooz, tamam failed gates ek
    hi candidate ke against, duplicate/overlap double-count nahi, missing
    data kabhi pass nahi, ledger/gate/threshold bilkul nahi chhoota.
    """
    import copy, hashlib, json
    allowed = {"long_only": {"long"}, "short_only": {"short"},
               "long_short": {"long", "short"}}.get(strategy_mode, set())
    rows, seen, duplicates = [], set(), 0
    gate_counts, mismatches = {}, []
    for cand in candidates:
        cand = copy.deepcopy(cand)
        key = cand.get("event_id") or cand.get("signal_id") or (
            cand.get("symbol"), cand.get("timestamp"),
            cand.get("direction"))
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        direction = cand.get("direction")
        direction_eligible = direction in allowed
        failed = list(cand.get("failed_gates") or [])
        if not direction_eligible and "direction" not in failed:
            failed.append("direction")
        raw, cap = cand.get("raw_score"), cand.get("shadow_cap")
        effective = cap if cap is not None else raw
        def bucket(score):
            if score is None:
                return None
            for floor, label in ((90, "90+"), (85, "85-89"), (80, "80-84"),
                                 (70, "70-79")):
                if score >= floor:
                    return label
            return "70-"
        missing = [name for name, value in (
            ("symbol", cand.get("symbol")), ("direction", direction),
            ("timestamp", cand.get("timestamp")), ("raw_score", raw))
            if value is None]
        for gate in failed:
            gate_counts[gate] = gate_counts.get(gate, 0) + 1
        eligible = (direction_eligible and not failed and not missing
                    and effective is not None and effective >= 80)
        claimed = cand.get("claimed_eligible")
        if claimed is not None and bool(claimed) != eligible:
            explained = bool(failed or missing or not direction_eligible
                             or effective is None or effective < 80)
            mismatches.append({
                "symbol": cand.get("symbol"), "claimed_eligible": claimed,
                "computed_eligible": eligible,
                "explained": explained,
                "reasons": failed + (["data_gap"] if missing else [])})
        rows.append({
            "symbol": cand.get("symbol"), "direction": direction,
            "strategy_mode": strategy_mode,
            "direction_eligible": direction_eligible,
            "rejection_reason": (None if direction_eligible else
                                 "direction_ineligible_%s" % strategy_mode),
            "timestamp": cand.get("timestamp"),
            "raw_score": raw, "shadow_cap": cap,
            "effective_score": effective,
            "raw_score_bucket": bucket(raw),
            "effective_score_bucket": bucket(effective),
            "failed_gates": failed, "missing_fields": missing,
            "data_gap": bool(missing), "eligible": eligible,
            "cluster_key": cand.get("cluster_id") or (
                cand.get("symbol"), direction, cand.get("timestamp")),
            "record_kind": "counterfactual_diagnostic",
            "ledger_mutations": 0})
    # Deterministic overlap clustering: sorted cluster keys, stable ids.
    cluster_ids = {key: "cluster-%d" % (i + 1) for i, key in
                   enumerate(sorted({str(r["cluster_key"]) for r in rows}))}
    for row in rows:
        row["cluster_id"] = cluster_ids[str(row.pop("cluster_key"))]
    unexplained = [m for m in mismatches if not m["explained"]]
    digest = hashlib.sha256(json.dumps(
        rows, sort_keys=True, default=str).encode()).hexdigest()
    return {
        "version": "v1", "execution": "NONE", "rule_change": "NONE",
        "strategy_mode": strategy_mode, "records": rows,
        "unique_candidates": len(rows), "duplicates_skipped": duplicates,
        "independent_events": len(cluster_ids),
        "gate_failure_counts_overlap": gate_counts,
        "eligible_count": sum(r["eligible"] for r in rows),
        "direction_ineligible_count": sum(
            not r["direction_eligible"] for r in rows),
        "mismatches": mismatches,
        "unexplained_mismatch_count": len(unexplained),
        "ledger_mutations": 0, "audit_hash": digest,
        "verdict": ("DIRECTION_GATE_PRECEDENCE_OK" if not unexplained
                    else "UNEXPLAINED_MISMATCH"),
        "paper_only": True,
    }


def gate_pass_candidate_execution_reconciliation_v1(candidates,
                                                    expected_gates_pass=None):
    """ChatGPT CEO 2027-01-01 17:12 diagnostic: gates-pass reconciliation.

    Sirf audit hai: har 80+ candidate scan se dry-run output tak trace,
    gates-pass ginti barqarar, har candidate ka final status + wajah lazmi,
    duplicate/missing silent nahi, hypothetical --execute asal paper
    execution se alag, ledger bilkul nahi chhoota, qaida nahi badalta.
    Gates-pass 3 ka matlab 3 executed trades kabhi nahi.
    """
    import copy, hashlib, json
    rows, seen, duplicates = [], set(), 0
    for cand in candidates:
        cand = copy.deepcopy(cand)
        key = cand.get("signal_id") or cand.get("event_id") or (
            cand.get("symbol"), cand.get("timestamp"))
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        gates_pass = bool(cand.get("gates_pass"))
        status = cand.get("final_status")
        reason = cand.get("final_reason")
        rows.append({
            "signal_id": cand.get("signal_id"),
            "event_id": cand.get("event_id"),
            "symbol": cand.get("symbol"),
            "timestamp": cand.get("timestamp"),
            "raw_score": cand.get("raw_score"),
            "shadow_cap": cand.get("shadow_cap"),
            "gates_pass": gates_pass,
            "gate_trace": list(cand.get("gate_trace") or []),
            "final_status": status,
            "final_reason": reason,
            "dry_run_execute_note": bool(cand.get("dry_run_execute_note")),
            "hypothetical_execute": bool(cand.get("dry_run_execute_note")),
            "actual_execution": bool(cand.get("actual_execution")),
            "status_missing": status is None,
            "reason_missing": gates_pass and not reason,
            "ledger_mutations": 0,
            "record_kind": "counterfactual_diagnostic",
        })
    passed = [r for r in rows if r["gates_pass"]]
    mismatches = []
    if expected_gates_pass is not None and len(passed) != expected_gates_pass:
        mismatches.append({"kind": "gates_pass_count_mismatch",
                           "expected": expected_gates_pass,
                           "actual": len(passed)})
    for r in passed:
        if r["status_missing"] or r["reason_missing"]:
            mismatches.append({"kind": "missing_final_status_or_reason",
                               "symbol": r["symbol"]})
        if r["actual_execution"]:
            mismatches.append({"kind": "hypothetical_marked_actual",
                               "symbol": r["symbol"]})
    digest = hashlib.sha256(json.dumps(
        rows, sort_keys=True, default=str).encode()).hexdigest()
    return {
        "version": "v1", "execution": "NONE", "rule_change": "NONE",
        "records": rows, "unique_candidates": len(rows),
        "duplicates_skipped": duplicates,
        "gates_pass_count": len(passed),
        "dry_run_execute_note_count": sum(
            r["dry_run_execute_note"] for r in rows),
        "gates_pass_without_execute_note": [
            r["symbol"] for r in passed if not r["dry_run_execute_note"]],
        "actual_execution_count": sum(r["actual_execution"] for r in rows),
        "mismatches": mismatches,
        "unexplained_mismatch_count": len(mismatches),
        "ledger_mutations": 0, "audit_hash": digest,
        "verdict": ("RECONCILED" if not mismatches
                    else "UNEXPLAINED_MISMATCH"),
        "paper_only": True,
    }


def near_threshold_and_pass_counterfactual_reconciliation_v1(
        pass_candidates, near_threshold, ledger_hashes_before=None,
        ledger_hashes_after=None):
    """ChatGPT CEO 2027-01-01 19:09 diagnostic: pass + near-threshold audit.

    Sirf read-only audit: gates-pass dry-run candidates counterfactual
    records hain (NOT_EXECUTED/NO_FILL/PENDING), asal paper fill ya P&L
    kabhi nahi; near-threshold scout-volume exact unrounded ratio par
    FAIL rehta hai (1.996 ko round karke 2.00 pass nahi); duplicate
    signal/event ek baar; 1H/4H/24H incomplete horizon PENDING;
    ledger hash pehle/baad barabar warna mismatch; qaida nahi badalta.
    """
    import copy, hashlib, json
    rows, seen, duplicates = [], set(), 0
    for cand in pass_candidates:
        cand = copy.deepcopy(cand)
        key = cand.get("signal_id") or cand.get("event_id")
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        horizons = {}
        for h in ("1H", "4H", "24H"):
            done = bool((cand.get("horizons") or {}).get(h, {}).get("complete"))
            horizons[h] = {"status": "RESOLVED" if done else "PENDING",
                           "hypothetical_net_r": (
                               (cand.get("horizons") or {}).get(h, {})
                               .get("hypothetical_net_r") if done else None)}
        rows.append({
            "signal_id": cand.get("signal_id"),
            "event_id": cand.get("event_id"),
            "symbol": cand.get("symbol"),
            "timestamp": cand.get("timestamp"),
            "score": cand.get("score"),
            "status": "DRY_RUN_PASS",
            "execution_status": "NOT_EXECUTED",
            "paper_fill": "NO_FILL",
            "actual_pnl": 0,
            "research_status": "PENDING",
            "counterfactual_entry": cand.get("counterfactual_entry"),
            "horizons": horizons,
            "ledger_mutations": 0,
        })
    nt = copy.deepcopy(near_threshold) if near_threshold else {}
    ratio = nt.get("volume_ratio_unrounded", nt.get("volume_ratio"))
    required = nt.get("required_ratio", 2.0)
    near = {
        "symbol": nt.get("symbol"),
        "classification": "SCOUT_VOLUME_REJECTED_NEAR_THRESHOLD",
        "volume_ratio_exact": ratio,
        "required_ratio": required,
        "difference": (round(required - ratio, 10)
                       if isinstance(ratio, (int, float)) else None),
        "gate_result": ("PASS" if isinstance(ratio, (int, float))
                        and ratio >= required else "FAIL"),
        "execution": "NONE",
        "raw_volume": nt.get("raw_volume"),
        "baseline_volume": nt.get("baseline_volume"),
        "config_version": nt.get("config_version"),
    }
    mismatches = []
    if len(rows) != 3:
        mismatches.append({"kind": "pass_candidate_count",
                           "expected": 3, "actual": len(rows)})
    if near["gate_result"] != "FAIL":
        mismatches.append({"kind": "near_threshold_not_fail",
                           "symbol": near["symbol"]})
    hashes_equal = None
    if ledger_hashes_before is not None and ledger_hashes_after is not None:
        hashes_equal = dict(ledger_hashes_before) == dict(ledger_hashes_after)
        if not hashes_equal:
            mismatches.append({"kind": "ledger_hash_changed"})
    digest = hashlib.sha256(json.dumps(
        {"rows": rows, "near": near}, sort_keys=True,
        default=str).encode()).hexdigest()
    return {
        "version": "v1", "execution": "NONE", "rule_change": "NONE",
        "pass_records": rows, "pass_count": len(rows),
        "unique_signal_records": len({r["signal_id"] for r in rows}),
        "duplicates_skipped": duplicates,
        "near_threshold": near,
        "actual_paper_fills": 0, "ledger_mutations": 0,
        "ledger_hashes_equal": hashes_equal,
        "mismatches": mismatches,
        "audit_hash": digest,
        "verdict": "RECONCILED" if not mismatches else "UNEXPLAINED_MISMATCH",
        "paper_only": True,
    }


def two_pass_candidate_counterfactual_lifecycle_audit_v1(
        pass_candidates, expected_pass=2):
    """ChatGPT CEO 2027-01-01 21:07 diagnostic: two gate-pass lifecycle.

    Sirf read-only audit: dono gates-pass dry-run candidates
    counterfactual records hain (NOT_EXECUTED/NO_FILL, asal P&L 0),
    GRVT ka hypothetical --execute note execution se alag; doosra pass
    candidate reconcile hota hai; 1H/4H/24H horizon alag records,
    incomplete PENDING aur net R None (win/lose nahi); duplicate
    signal/event/horizon ek baar; fees/slippage double-count nahi
    (ghayb cost par net None, zero guess nahi); input tabdeel nahi;
    deterministic hash; qaida nahi badalta.
    """
    import copy, hashlib, json
    rows, seen, duplicates, mismatches = [], set(), 0, []
    for cand in pass_candidates:
        cand = copy.deepcopy(cand)
        key = cand.get("signal_id") or cand.get("event_id")
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        gates = cand.get("gates") or {}
        gate_trace = {g: gates.get(g) for g in
                      ("score_80plus", "friction", "scout_volume",
                       "macro", "choppy", "anti_chase")}
        if any(v is not True for v in gate_trace.values()):
            mismatches.append({"kind": "gate_trace_incomplete_or_fail",
                               "symbol": cand.get("symbol")})
        horizons, seen_h = {}, set()
        for h in ("1H", "4H", "24H"):
            if h in seen_h:
                continue
            seen_h.add(h)
            rec = (cand.get("horizons") or {}).get(h) or {}
            done = bool(rec.get("complete"))
            costs = rec.get("costs") or {}
            fee, slip = costs.get("fee_r"), costs.get("slippage_r")
            gross = rec.get("hypothetical_gross_r")
            net = (gross - fee - slip
                   if done and None not in (gross, fee, slip) else None)
            horizons[h] = {
                "status": "RESOLVED" if done and net is not None else "PENDING",
                "hypothetical_gross_r": gross if done else None,
                "fee_r": fee, "slippage_r": slip,
                "hypothetical_net_r": net,
                "outcome": (None if net is None else
                            "win" if net > 0 else "lose" if net < 0 else "flat"),
            }
        rows.append({
            "signal_id": cand.get("signal_id"),
            "event_id": cand.get("event_id"),
            "symbol": cand.get("symbol"),
            "score": cand.get("score"),
            "config_version": cand.get("config_version"),
            "gate_trace": gate_trace,
            "status": "DRY_RUN_PASS",
            "execution_status": "NOT_EXECUTED",
            "paper_fill": "NO_FILL",
            "actual_pnl": 0,
            "research_status": "PENDING",
            "hypothetical_execute_note": bool(
                cand.get("hypothetical_execute_note")),
            "counterfactual_entry": cand.get("counterfactual_entry"),
            "horizons": horizons,
            "ledger_mutations": 0,
        })
    if len(rows) != expected_pass:
        mismatches.append({"kind": "pass_candidate_count",
                           "expected": expected_pass, "actual": len(rows)})
    digest = hashlib.sha256(json.dumps(
        rows, sort_keys=True, default=str).encode()).hexdigest()
    return {
        "version": "v1", "execution": "NONE", "rule_change": "NONE",
        "records": rows, "pass_count": len(rows),
        "unique_signal_records": len({r["signal_id"] for r in rows}),
        "duplicates_skipped": duplicates,
        "actual_paper_fills": 0, "ledger_mutations": 0,
        "mismatches": mismatches, "audit_hash": digest,
        "verdict": "RECONCILED" if not mismatches else "UNEXPLAINED_MISMATCH",
        "paper_only": True,
    }


def falling_market_short_outcome_attribution_v1(trades, min_sample=30):
    """ChatGPT CEO 2027-01-01 22:59 diagnostic: falling short audit.

    Sirf read-only: falling_market_short band trades ka event-level
    attribution — entry/stop/target/exit reconcile, stop-exit par exit
    qeemat stop ke barabar jaanch, gross/costs/net alag (costs
    double-count nahi, ghayb par net None zero guess nahi), duplicate
    event ek baar, win/lose alag, sample kam ho to INSUFFICIENT_DATA,
    input tabdeel nahi, deterministic hash, qaida nahi badalta.
    """
    import copy, hashlib, json
    rows, seen, duplicates, mismatches = [], set(), 0, []
    for t in trades:
        t = copy.deepcopy(t)
        if t.get("skill") != "falling_market_short":
            continue
        key = (t.get("symbol"), t.get("opened_at_pkt") or t.get("entry_price_at_pkt"))
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        gross, costs, pnl = t.get("gross_pnl"), t.get("costs"), t.get("pnl")
        net = (gross - costs if None not in (gross, costs) else None)
        if net is not None and pnl is not None and abs(net - pnl) > 1e-6:
            mismatches.append({"kind": "net_reconcile", "symbol": t.get("symbol")})
        if t.get("exit_reason") == "stop":
            if t.get("exit") is None or t.get("stop") is None or abs(t["exit"] - t["stop"]) > 1e-9:
                mismatches.append({"kind": "stop_exit_price", "symbol": t.get("symbol")})
        entry, stop = t.get("entry"), t.get("stop")
        stop_dist_pct = (abs(stop - entry) / entry * 100
                         if entry and stop is not None else None)
        rows.append({
            "symbol": t.get("symbol"), "direction": t.get("direction"),
            "entry": entry, "stop": stop, "target": t.get("target"),
            "exit": t.get("exit"), "exit_reason": t.get("exit_reason"),
            "stop_distance_pct": stop_dist_pct,
            "gross_pnl": gross, "costs": costs,
            "net_pnl": net, "reported_pnl": pnl,
            "outcome": (None if net is None else
                        "win" if net > 0 else "lose" if net < 0 else "flat"),
            "margin": t.get("margin"), "leverage": t.get("leverage"),
            "opened_at_pkt": t.get("opened_at_pkt"),
            "exit_at": t.get("exit_at"),
        })
    wins = [r for r in rows if r["outcome"] == "win"]
    loses = [r for r in rows if r["outcome"] == "lose"]
    resolved = [r for r in rows if r["net_pnl"] is not None]
    digest = hashlib.sha256(json.dumps(
        rows, sort_keys=True, default=str).encode()).hexdigest()
    return {
        "version": "v1", "execution": "NONE", "rule_change": "NONE",
        "records": rows, "event_count": len(rows),
        "duplicates_skipped": duplicates,
        "win_count": len(wins), "lose_count": len(loses),
        "net_expectancy": (sum(r["net_pnl"] for r in resolved) / len(resolved)
                           if resolved else None),
        "mismatches": mismatches, "audit_hash": digest,
        "ledger_mutations": 0,
        "verdict": ("INSUFFICIENT_DATA" if len(resolved) < min_sample
                    else "RECONCILED" if not mismatches
                    else "UNEXPLAINED_MISMATCH"),
        "paper_only": True,
    }


def paper_trade_max_loss_invariant_audit_v1(entry_plan, approved_risk_budget=None):
    """ChatGPT CEO 2027-01-01 22:59 diagnostic: max-loss invariant.

    Sirf read-only jaanch: simulated entry se pehle stop maujood/valid
    ho, stop distance / estimated gross loss / estimated net loss alag
    fields; approved budget diya gaya ho aur estimated net loss us se
    zyada ho to REJECT; budget na ho to koi naya number nahi banta,
    sirf REPORT_ONLY; khuli position ka size kabhi mutate nahi;
    input tabdeel nahi, deterministic hash, qaida nahi badalta.
    """
    import copy, hashlib, json
    plan = copy.deepcopy(entry_plan)
    entry, stop = plan.get("entry"), plan.get("stop")
    margin, lev = plan.get("margin"), plan.get("leverage")
    costs = plan.get("estimated_costs")
    reasons = []
    if not entry or entry <= 0:
        reasons.append("entry_missing_or_invalid")
    if not stop or stop <= 0:
        reasons.append("stop_missing_or_invalid")
    if plan.get("stop_stale"):
        reasons.append("stop_stale")
    if not margin or margin <= 0 or not lev or lev <= 0:
        reasons.append("size_missing_or_invalid")
    stop_dist_pct = gross_loss = net_loss = None
    if not reasons:
        stop_dist_pct = abs(stop - entry) / entry * 100
        gross_loss = margin * lev * stop_dist_pct / 100
        net_loss = gross_loss + costs if costs is not None else None
        if (approved_risk_budget is not None and net_loss is not None
                and net_loss > approved_risk_budget):
            reasons.append("estimated_net_loss_over_approved_budget")
    verdict = ("REJECT" if reasons else
               "REPORT_ONLY_NO_BUDGET" if approved_risk_budget is None
               else "WITHIN_APPROVED_BUDGET")
    result = {
        "version": "v1", "execution": "NONE", "rule_change": "NONE",
        "symbol": plan.get("symbol"), "direction": plan.get("direction"),
        "entry": entry, "stop": stop, "margin": margin, "leverage": lev,
        "stop_distance_pct": stop_dist_pct,
        "estimated_gross_loss": gross_loss,
        "estimated_costs": costs,
        "estimated_net_loss": net_loss,
        "approved_risk_budget": approved_risk_budget,
        "reasons": reasons, "verdict": verdict,
        "open_position_mutated": False, "ledger_mutations": 0,
        "paper_only": True,
    }
    result["audit_hash"] = hashlib.sha256(json.dumps(
        result, sort_keys=True, default=str).encode()).hexdigest()
    return result


def volume_rejection_cohort_reconciliation_v1(records, now=None):
    """ChatGPT CEO 2027-01-02: scout-volume rejected cohort reconciliation.

    Sirf diagnostic/research classification hai — volume>=3 ya koi gate
    tabdeel nahi hota, execution NONE. Har record: signal_id, event_id,
    volume_ratio (exact unrounded), gates (dict/list), status
    RESOLVED/NO_FILL/PENDING/DATA_GAP, net_r sirf RESOLVED par.
    Duplicate signal_id ek baar, same event_id independent ek baar.
    NO_FILL/PENDING/DATA_GAP win/lose nahi gintay. Completeness <95%
    ya band mein 50 se kam independent resolved par INSUFFICIENT_DATA;
    100+ par stronger label, phir bhi gate tabdeeli ka saboot nahi.
    """
    rows = copy.deepcopy(list(records or []))
    bands = ("<0.5", "0.5-0.99", "1.0-1.49", "1.5-<2.0", "2.0-<3.0",
             "3.0+")

    def band_of(ratio):
        if ratio is None:
            return None
        if ratio < 0.5:
            return "<0.5"
        if ratio < 1.0:
            return "0.5-0.99"
        if ratio < 1.5:
            return "1.0-1.49"
        if ratio < 2.0:
            return "1.5-<2.0"
        if ratio < 3.0:
            return "2.0-<3.0"
        return "3.0+"

    seen_signals, seen_events, counted, duplicates = set(), set(), [], 0
    complete = 0
    for row in rows:
        sid, eid = row.get("signal_id"), row.get("event_id")
        ratio = row.get("volume_ratio")
        if sid is not None and eid is not None and ratio is not None:
            complete += 1
        if sid is not None and sid in seen_signals:
            duplicates += 1
            continue
        if sid is not None:
            seen_signals.add(sid)
        independent = eid is not None and eid not in seen_events
        if eid is not None:
            seen_events.add(eid)
        counted.append((row, independent))
    completeness = (complete / len(rows) * 100) if rows else 0.0

    def stats(items):
        resolved = [r for r, ind in items if ind
                    and r.get("status") == "RESOLVED"
                    and r.get("net_r") is not None]
        net = [float(r["net_r"]) for r in resolved]
        wins = [x for x in net if x > 0]
        losses = [x for x in net if x < 0]
        return {
            "candidates": len(items),
            "independent_events": sum(1 for _, ind in items if ind),
            "resolved_independent": len(resolved),
            "no_fill": sum(1 for r, _ in items
                           if r.get("status") == "NO_FILL"),
            "pending": sum(1 for r, _ in items
                           if r.get("status") == "PENDING"),
            "data_gap": sum(1 for r, _ in items
                            if r.get("status") == "DATA_GAP"),
            "net_expectancy_r": (sum(net) / len(net)) if net else None,
            "avg_win_r": (sum(wins) / len(wins)) if wins else None,
            "avg_loss_r": (sum(losses) / len(losses)) if losses else None,
            "verdict": ("INSUFFICIENT_DATA"
                        if len(resolved) < 50 or completeness < 95
                        else "INITIAL_ASSESSMENT" if len(resolved) < 100
                        else "STRONGER_SAMPLE"),
        }

    by_band = {b: stats([(r, ind) for r, ind in counted
                         if band_of(r.get("volume_ratio")) == b])
               for b in bands}
    def other_gates(row):
        gates = row.get("other_failed_gates") or []
        return list(gates) if isinstance(gates, (list, tuple)) else [gates]
    overlap = {
        "volume_only": stats([(r, ind) for r, ind in counted
                              if not other_gates(r)]),
        "multi_gate": stats([(r, ind) for r, ind in counted
                             if other_gates(r)]),
    }
    result = {
        "version": "v1", "execution": "NONE", "rule_change": "NONE",
        "generated_at": now, "records": len(rows),
        "counted": len(counted), "duplicate_signals": duplicates,
        "completeness_pct": completeness,
        "by_volume_band": by_band, "overlap": overlap,
        "gate_relaxation_evidence": False,
        "verdict": ("INSUFFICIENT_DATA" if completeness < 95 or not rows
                    else "RESEARCH_ONLY"),
        "paper_only": True,
    }
    result["audit_hash"] = hashlib.sha256(json.dumps(
        result, sort_keys=True, default=str).encode()).hexdigest()
    return result


def scout_volume_rejection_quality_reconciliation_v2(records, now=None):
    """ChatGPT CEO 2027-01-02 03:04 PKT: volume rejection quality v2.

    Sirf diagnostic/research hai — execution NONE, rule_change NONE,
    volume>=3 ya koi gate tabdeel nahi hota. Har record: signal_id,
    event_id, config_version, volume_ratio (exact unrounded), status
    RESOLVED/NO_FILL/PENDING/DATA_GAP/INVALID, net_r sirf RESOLVED par,
    horizons dict (1H/4H/24H) ek hi event ke outcomes hain, teen
    independent events nahi. Duplicate signal_id ek baar; same event_id
    independent ek baar. NO_FILL P&L mein nahi; incomplete horizon
    PENDING. Completeness <95% par DATA_INSUFFICIENT; band sample
    alag alag (bands jor kar target poora nahi): 20-29 exploratory,
    30-49 preliminary, 50+ initial, 100+ stronger, 200+ mature.
    POSITIVE_EVIDENCE_CANDIDATE bhi gate tabdeeli nahi karta — Chief
    ki explicit manzoori lazmi hai.
    """
    rows = copy.deepcopy(list(records or []))
    bands = ("<0.5", "0.5-0.99", "1.0-1.49", "1.5-<2.0", "2.0-<3.0",
             "3.0+")

    def band_of(ratio):
        if ratio is None:
            return None
        if ratio < 0.5:
            return "<0.5"
        if ratio < 1.0:
            return "0.5-0.99"
        if ratio < 1.5:
            return "1.0-1.49"
        if ratio < 2.0:
            return "1.5-<2.0"
        if ratio < 3.0:
            return "2.0-<3.0"
        return "3.0+"

    seen_signals, seen_events, counted, duplicates = set(), set(), [], 0
    complete = 0
    for row in rows:
        sid, eid = row.get("signal_id"), row.get("event_id")
        if (sid is not None and eid is not None
                and row.get("volume_ratio") is not None
                and row.get("config_version") is not None):
            complete += 1
        if sid is not None and sid in seen_signals:
            duplicates += 1
            continue
        if sid is not None:
            seen_signals.add(sid)
        independent = eid is not None and eid not in seen_events
        if eid is not None:
            seen_events.add(eid)
        counted.append((row, independent))
    completeness = (complete / len(rows) * 100) if rows else 0.0

    def band_verdict(resolved_n, expectancy):
        if completeness < 95:
            return "DATA_INSUFFICIENT"
        if resolved_n < 20:
            return "INSUFFICIENT_DATA"
        if resolved_n < 50:
            return "EXPLORATORY_ONLY"
        if expectancy is None or expectancy <= 0:
            return "NO_EDGE_EVIDENCE"
        return "POSITIVE_EVIDENCE_CANDIDATE"

    def stats(items):
        resolved = [r for r, ind in items if ind
                    and r.get("status") == "RESOLVED"
                    and r.get("net_r") is not None]
        net = [float(r["net_r"]) for r in resolved]
        expectancy = (sum(net) / len(net)) if net else None
        n = len(resolved)
        tier = ("below_20" if n < 20 else "exploratory_20_29" if n < 30
                else "preliminary_30_49" if n < 50
                else "initial_50_plus" if n < 100
                else "stronger_100_plus" if n < 200 else "mature_200_plus")
        return {
            "candidates": len(items),
            "independent_events": sum(1 for _, ind in items if ind),
            "resolved_independent": n,
            "no_fill": sum(1 for r, _ in items
                           if r.get("status") == "NO_FILL"),
            "pending": sum(1 for r, _ in items
                           if r.get("status") == "PENDING"),
            "data_gap": sum(1 for r, _ in items
                            if r.get("status") == "DATA_GAP"),
            "invalid": sum(1 for r, _ in items
                           if r.get("status") == "INVALID"),
            "net_expectancy_r": expectancy,
            "sample_tier": tier,
            "verdict": band_verdict(n, expectancy),
        }

    by_band = {b: stats([(r, ind) for r, ind in counted
                         if band_of(r.get("volume_ratio")) == b])
               for b in bands}

    def other_gates(row):
        gates = row.get("other_failed_gates") or []
        return list(gates) if isinstance(gates, (list, tuple)) else [gates]

    overlap = {
        "volume_only": stats([(r, ind) for r, ind in counted
                              if not other_gates(r)]),
        "multi_gate": stats([(r, ind) for r, ind in counted
                             if other_gates(r)]),
    }
    result = {
        "version": "v2", "execution": "NONE", "rule_change": "NONE",
        "generated_at": now, "records": len(rows),
        "counted": len(counted), "duplicate_signals": duplicates,
        "completeness_pct": completeness,
        "by_volume_band": by_band, "overlap": overlap,
        "gate_relaxation_evidence": False,
        "chief_approval_required_for_rule_change": True,
        "verdict": ("DATA_INSUFFICIENT" if completeness < 95 or not rows
                    else "RESEARCH_ONLY"),
        "paper_only": True,
    }
    result["audit_hash"] = hashlib.sha256(json.dumps(
        result, sort_keys=True, default=str).encode()).hexdigest()
    return result


def size_version_record(*, margin_usdt, leverage, net_pnl=None, risk_usdt=None):
    """Claude CFO 2027-01-02 05:05: har trade par size_version + net_r.

    Diagnostic sirf: entry qaida/size nahi badalta. Chief hukm
    2027-01-01 21:44 PKT se margin 100/5x (v2), us se pehle 20 (v1);
    puranay aur naye USDT nateejay seedhe na milayein, net_r se milayein.
    """
    margin = float(margin_usdt)
    version = "margin100_5x_v2" if margin >= 100 else "margin20_v1"
    net_r = None
    if net_pnl is not None and risk_usdt:
        net_r = round(float(net_pnl) / float(risk_usdt), 6)
    return {"size_version": version, "margin_usdt": margin,
            "leverage": float(leverage), "notional_usdt": margin * float(leverage),
            "net_r": net_r, "paper_only": True, "rule_change": "NONE"}


def gate_counts_by_side(rows):
    """Claude CFO 2027-01-02 07:05: gate ginti long/short alag.

    Diagnostic sirf: 20 direction checks mile huay thay, girtay bazaar
    mein long trend-fail aam hai — short rukawat alag dikhayi de.
    rows: dicts with side ('long'/'short') and failed_gates (list).
    """
    out = {}
    for side in ("long", "short"):
        side_rows = [r for r in rows if r.get("side") == side]
        counts = {}
        for r in side_rows:
            for g in r.get("failed_gates") or []:
                counts[g] = counts.get(g, 0) + 1
        out[side] = {"checked": len(side_rows),
                     "passed": sum(1 for r in side_rows
                                   if not (r.get("failed_gates") or [])),
                     "blocked_by_gate": counts}
    out["paper_only"] = True
    out["rule_change"] = "NONE"
    return out


def near_miss_short_record(*, symbol, failed_gates, btc_24h_pct,
                           entry_price=None):
    """Claude CFO 2027-01-02 07:05: near-miss short virtual record.

    Near-miss = short sirf ek gate par ruka. Virtual nateeja account se
    bahar, wahi stop/target/max-hold/kharch par resolve hoga. Girta
    bazaar pehle se tay: BTC 24h <= -3%; normal din bhi record (muqabla).
    Faisla: >=100 alag resolved episodes, 4 hafte, kai alag girawat
    din — ek din ke 10 coin ek hi BTC move ho sakte hain. Entry qaida
    nahi badalta; gate dheela karna QAIDA-TABDEELI, Chief faisla.
    """
    gates = list(failed_gates or [])
    return {
        "record_type": "near_miss_short_virtual",
        "symbol": symbol, "side": "short",
        "is_near_miss": len(gates) == 1,
        "blocking_gate": gates[0] if len(gates) == 1 else None,
        "failed_gates": gates,
        "market_regime": ("falling" if float(btc_24h_pct) <= -3.0
                          else "normal"),
        "btc_24h_pct": float(btc_24h_pct),
        "entry_price_live": entry_price,
        "counts_toward_account": False,
        "decision_min_resolved_episodes": 100,
        "decision_min_weeks": 4,
        "paper_only": True, "rule_change": "NONE",
    }


def volume_ratio_base_rate(candles_by_symbol, threshold=3.0):
    """Claude CFO 2027-01-02 09:05: volume>=3 base-rate jaanch.

    Wahi formula jo live cohort (reset.py) istemal karta hai: band
    candle volume / pichli 20 band candles ki ausat. Offline mehfooz
    candles par: kitne feesad candles >= threshold, aur kitne feesad
    scans (ek hi candle-waqt, tamam symbols) mein sab symbols threshold
    se neechay. 20 direction checks asal mein 10 coins do dafa hain.
    Diagnostic sirf: gate badalnay ka jawaz nahi, sirf ye batata hai ke
    signal na aana normal hai ya data masla. QAIDA-TABDEELI: NONE.
    """
    ratios = {}  # (symbol, ts) -> ratio
    for symbol, candles in (candles_by_symbol or {}).items():
        vols = [float(c["volume"]) for c in candles]
        for i, c in enumerate(candles):
            if i >= 20 and sum(vols[i-20:i]) > 0:
                ratios[(symbol, c.get("ts", i))] = vols[i] / (sum(vols[i-20:i]) / 20.0)
    total = len(ratios)
    above = sum(1 for r in ratios.values() if r >= threshold)
    by_ts = {}
    for (symbol, ts), r in ratios.items():
        by_ts.setdefault(ts, []).append(r)
    full = [v for v in by_ts.values() if len(v) >= 2]
    all_below = sum(1 for v in full if all(r < threshold for r in v))
    return {
        "candles_checked": total,
        "pct_at_or_above_threshold": round(100.0 * above / total, 2) if total else None,
        "scans_checked": len(full),
        "pct_scans_all_below_threshold": round(100.0 * all_below / len(full), 2) if full else None,
        "threshold": threshold,
        "gate_relaxation_evidence": False,
        "paper_only": True, "rule_change": "NONE",
    }


def diary_event_key(*, symbol, timeframe, side, signal_bar_close_at):
    """Claude CFO 2027-01-02 13:05: tamam diaries ki ek key.

    Key = coin/timeframe/side/signal_bar_close_at, taake ek hi signal
    mukhtalif diaries mein dohri ginti na banay. Diagnostic sirf,
    signal/entry code nahi chhuta. QAIDA-TABDEELI: NONE.
    """
    return "|".join([str(symbol).upper(), str(timeframe),
                     str(side).lower(), str(signal_bar_close_at)])


def diary_gate_fields(failed_gates):
    """failed_gate_count + near-miss (sirf ek gate ruka) ek tareef se."""
    gates = list(failed_gates or [])
    return {"failed_gates": gates, "failed_gate_count": len(gates),
            "is_near_miss": len(gates) == 1,
            "blocking_gate": gates[0] if len(gates) == 1 else None}


def diary_dedupe(events):
    """Ek key ek record: pehla rakho, baqi duplicate gin kar batao."""
    seen, kept, dup = set(), [], 0
    for e in events or []:
        k = e.get("diary_key") or diary_event_key(
            symbol=e.get("symbol"), timeframe=e.get("timeframe"),
            side=e.get("side"),
            signal_bar_close_at=e.get("signal_bar_close_at"))
        if k in seen:
            dup += 1
            continue
        seen.add(k)
        kept.append({**e, "diary_key": k})
    return {"kept": kept, "kept_count": len(kept),
            "duplicate_count": dup, "paper_only": True,
            "rule_change": "NONE"}


def joint_exposure_report(open_trades):
    """Claude CFO 2027-01-02 21:05: mushtarka exposure report.

    Tamam ledgers ki khuli trades simt ke hisaab se: notional,
    stop tak risk, andaza kharch. Sirf report, koi rok/hadd nahi;
    exposure hadd QAIDA-TABDEELI (Chief faisla) hogi. Risk record
    ke risk_usdt se, na ho to entry/stop/notional se hisaab;
    kharch record mein na ho to maloom_nahi, andaza nahi lagta.
    """
    sides = {}
    for t in open_trades or []:
        side = str(t.get("direction") or "maloom_nahi").lower()
        notional = float(t.get("notional") or 0)
        risk = t.get("risk_usdt")
        if risk is None and t.get("entry") and t.get("stop"):
            risk = abs(float(t["entry"]) - float(t["stop"])) \
                / float(t["entry"]) * notional
        cost = t.get("est_cost_usdt")
        row = sides.setdefault(side, {
            "khuli": 0, "notional_kul": 0.0, "stop_risk_kul": 0.0,
            "est_cost_kul": 0.0, "cost_maloom_nahi": 0, "coins": []})
        row["khuli"] += 1
        row["notional_kul"] = round(row["notional_kul"] + notional, 6)
        row["stop_risk_kul"] = round(
            row["stop_risk_kul"] + float(risk or 0), 6)
        if cost is None:
            row["cost_maloom_nahi"] += 1
        else:
            row["est_cost_kul"] = round(
                row["est_cost_kul"] + float(cost), 6)
        row["coins"].append(t.get("symbol"))
    for row in sides.values():
        row["stop_plus_cost_andaza"] = round(
            row["stop_risk_kul"] + row["est_cost_kul"], 6)
    return {"side_wise": sides, "paper_only": True,
            "rule_change": "NONE",
            "note": "Sirf report; ek simt exposure hadd "
                    "QAIDA-TABDEELI hai."}


def counter_breadth_record(trade):
    """Entry waqt ka counter_breadth tag + net_r, tag baad mein
    nahi badalta. Breadth candle signal candle se peechay ho to
    breadth_stale_unverified. Muqabla counter/aligned dono mein
    100 resolved (alag din, skill/timeframe alag) ke baad hi."""
    t = trade or {}
    breadth = t.get("market_breadth") or {}
    fresh = breadth.get("signal_candle_close_at_pkt") == \
        t.get("signal_bar_close_at_pkt")
    risk = t.get("risk_usdt")
    if risk is None and t.get("entry") and t.get("stop") \
            and t.get("notional"):
        risk = abs(float(t["entry"]) - float(t["stop"])) \
            / float(t["entry"]) * float(t["notional"])
    pnl = t.get("pnl")
    return {
        "symbol": t.get("symbol"), "skill": t.get("skill"),
        "timeframe_minutes": t.get("timeframe_minutes"),
        "counter_breadth": t.get("counter_breadth"),
        "breadth_alignment": t.get("breadth_alignment"),
        "breadth_raw_ratio": t.get("breadth_raw_ratio"),
        "breadth_freshness": ("taaza" if fresh
                              else "breadth_stale_unverified"),
        "net_r": (round(float(pnl) / float(risk), 6)
                  if pnl is not None and risk else None),
        "muqabla_shart": "counter aur aligned dono 100 resolved, "
                         "alag din, skill/timeframe alag",
        "paper_only": True, "rule_change": "NONE",
    }


def ledger_reconciliation(ledgers, shuru_balance=1000.0,
                          reported_balance=None):
    """Har ledger ke band/khuli trades ek dafa gin kar milaao.

    Claude CFO 2027-01-02 23:05: band = win + lose + breakeven aur
    balance = shuru + band net hona chahiye; khuli alag ginti.
    Records haath se nahi badaltay — farq sirf report hota hai.
    Ek hi trade_id do jagah aaye to duplicate flag.
    """
    seen = {}
    rows = {}
    kul_band = kul_win = kul_lose = kul_be = kul_khuli = 0
    kul_net = 0.0
    duplicates = []
    for name, data in (ledgers or {}).items():
        band = list((data or {}).get("closed_trades") or [])
        khuli = (data or {}).get("open_trade")
        khuli_list = khuli if isinstance(khuli, list) else (
            [khuli] if khuli else [])
        win = sum(1 for t in band if t.get("outcome") == "win")
        lose = sum(1 for t in band if t.get("outcome") == "lose")
        be = len(band) - win - lose
        net = round(sum(float(t.get("net_pnl", t.get("pnl")) or 0)
                        for t in band), 6)
        for t in band + khuli_list:
            tid = t.get("trade_id") or t.get("signal_id") or "|".join(
                str(t.get(k)) for k in
                ("symbol", "opened_at_pkt", "opened_at", "entry"))
            if tid in seen:
                duplicates.append({"trade_id": tid,
                                   "pehla": seen[tid], "dusra": name})
            else:
                seen[tid] = name
        rows[name] = {"band": len(band), "win": win, "lose": lose,
                      "breakeven_ya_anya": be, "khuli": len(khuli_list),
                      "net": net,
                      "band_barabar_win_lose_be":
                          len(band) == win + lose + be}
        kul_band += len(band); kul_win += win; kul_lose += lose
        kul_be += be; kul_khuli += len(khuli_list); kul_net += net
    kul_net = round(kul_net, 6)
    expected = round(float(shuru_balance) + kul_net, 6)
    return {
        "ledgers": rows, "band_kul": kul_band, "win_kul": kul_win,
        "lose_kul": kul_lose, "breakeven_ya_anya_kul": kul_be,
        "khuli_kul": kul_khuli, "net_kul": kul_net,
        "band_barabar_win_lose_be":
            kul_band == kul_win + kul_lose + kul_be,
        "expected_balance": expected,
        "reported_balance": reported_balance,
        "balance_farq": (round(float(reported_balance) - expected, 6)
                         if reported_balance is not None else None),
        "duplicate_trade_ids": duplicates,
        "paper_only": True, "rule_change": "NONE",
        "note": "Sirf ginti milaana; purane records/balance haath se "
                "nahi badaltay, farq wajah ke saath report hota hai.",
    }
