"""Diagnostics — Gemini suggestions 2026-12-24 (sirf logging, qaida nahi).

BTC regime aur correlation sirf record hotay hain taake 30 band
trades ke baad review mein pata chalay ke positions ek hi market
move par kitna correlated risk rakhti theen. Yeh kisi trade ko
block nahi karta — live qawaid pehli 30 band trades tak band hain.
"""
from __future__ import annotations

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
    return {
        "symbol": symbol,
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
