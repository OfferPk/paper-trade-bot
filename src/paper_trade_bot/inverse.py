"""Ulta post-mortem — har band long trade ko short kar ke parkho.

Chief hukm 2026-12-26 02:35 PKT: 30 total, 7 win, 23 lose ka
matlab against wala winner hai; strategy refine karo short/long
dono mein, hadaf 23 win 7 lose.

Saaf hadd: sirf paper/shadow hisaab hai, asal paisa/order/login
kabhi nahi. Ulta natija seedha 23/7 nahi hota — fees, funding,
slippage, stop/target asymmetry (target stop se 1.5 guna door)
aur liquidation ulta simt mein bhi lagtay hain. Yeh module asal
band 1m candle data se wohi entry waqt/price par ulta simt
chalata hai; data na milay to trade data_gap ginni jati hai,
andaza kabhi nahi.

Tareeqa (har trade):
- Wohi entry price, stop/target faasla mirror (short stop oopar,
  short target neechay utna hi faasla).
- Entry minute ke baad wali pehli saaf candle se shuru (entry
  minute ki harkat entry se pehle ki hai — lookahead nahi).
- Horizon wohi time-stop: leverage 60 minute, challenge 4 ghantay.
- Ek candle mein stop+target dono hon to mehfooz qaida stop pehle.
- Gap liquidation ke paar khulay to liquidation, poora margin gaya.
- Fees/slippage/funding wohi assumption jo asal trade par lagi.
- Qeemat source: Binance public mirror historical 1m (startTime
  chalta hai), na milay to OKX history-candles, phir MEXC taaza
  500 candles. Entry MEXC ki thi, candle source farq note hota hai.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from .data import Candle
from .leverage import liquidation_price, trade_costs

PKT = timezone(timedelta(hours=5))


def _get_json(url: str, opener=None, timeout: int = 20):
    request = urllib.request.Request(
        url, headers={"User-Agent": "paper-trade-bot (paper only)"})
    with (opener or urllib.request.urlopen)(request, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_historical_1m(symbol: str, start_ms: int, minutes: int,
                        config: dict, opener=None) -> tuple[list, str]:
    """Band 1m candles [start_ms, start_ms+minutes) public data se.

    Wapsi (candles, source). Koi source na de to ([], wajah).
    """
    ex = config.get("exchange", {})
    limit = min(1000, minutes + 5)
    errors = []
    # Binance mirror: startTime chalta hai (2026-12-26 jaancha)
    base = str(ex.get("binance_base_url", "")).rstrip("/")
    if base:
        url = (f"{base}/api/v3/klines?symbol={symbol.upper()}"
               f"&interval=1m&limit={limit}&startTime={start_ms}")
        try:
            rows = _get_json(url, opener)
            candles = [Candle(day="", symbol=symbol.upper(),
                              open=float(r[1]), high=float(r[2]),
                              low=float(r[3]), close=float(r[4]),
                              volume=float(r[5]), source=f"binance:{url}",
                              open_time_ms=int(r[0]),
                              close_time_ms=int(r[6])) for r in rows]
            if candles:
                return candles, "binance"
            errors.append("binance khaali")
        except Exception as exc:  # noqa: BLE001 - wajah log karni hai
            errors.append(f"binance {exc}")
    # OKX history-candles: after = is waqt se pehle ki candles
    base = str(ex.get("okx_base_url", "")).rstrip("/")
    if base:
        inst = symbol.upper()
        if inst.endswith("USDT"):
            inst = inst[:-4] + "-USDT"
        after = start_ms + minutes * 60_000
        url = (f"{base}/api/v5/market/history-candles?instId={inst}"
               f"&bar=1m&limit={min(300, limit)}&after={after}")
        try:
            payload = _get_json(url, opener)
            rows = payload.get("data", []) if isinstance(payload, dict) else []
            candles = [Candle(day="", symbol=symbol.upper(),
                              open=float(r[1]), high=float(r[2]),
                              low=float(r[3]), close=float(r[4]),
                              volume=float(r[5]), source=f"okx:{url}",
                              open_time_ms=int(r[0]),
                              close_time_ms=int(r[0]) + 59_999)
                       for r in rows]
            candles.sort(key=lambda c: c.open_time_ms or 0)
            if candles:
                return candles, "okx"
            errors.append("okx khaali")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"okx {exc}")
    # MEXC: historical startTime nahi chalta, sirf taaza 500
    base = str(ex.get("mexc_base_url", "")).rstrip("/")
    if base:
        url = (f"{base}/api/v3/klines?symbol={symbol.upper()}"
               f"&interval=1m&limit=500")
        try:
            rows = _get_json(url, opener)
            candles = [Candle(day="", symbol=symbol.upper(),
                              open=float(r[1]), high=float(r[2]),
                              low=float(r[3]), close=float(r[4]),
                              volume=float(r[5]), source=f"mexc:{url}",
                              open_time_ms=int(r[0]),
                              close_time_ms=int(r[6])) for r in rows]
            candles = [c for c in candles
                       if (c.open_time_ms or 0) >= start_ms]
            if candles:
                return candles, "mexc"
            errors.append("mexc taaza 500 mein woh waqt nahi")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"mexc {exc}")
    return [], "; ".join(errors)


def inverse_outcome(trade: dict, candles: list, config: dict,
                    kind: str, source: str = "") -> dict:
    """Ek band long trade ka ulta (short) natija asal candles par.

    kind: "leverage" ya "challenge". Data coverage poori na ho
    (pehli saaf candle ghayb, ya horizon se pehle data khatam aur
    exit nahi laga) to outcome data_gap — andaza nahi.
    """
    entry = float(trade["entry"])
    stop_dist = entry - float(trade["stop"])
    target_dist = float(trade["target"]) - entry
    short_stop = entry + stop_dist
    short_target = entry - target_dist
    opened = datetime.fromisoformat(trade["opened_at"])
    first_clean = opened.replace(second=0, microsecond=0) + timedelta(minutes=1)
    first_ms = int(first_clean.timestamp() * 1000)
    if kind == "leverage":
        horizon_min = int(config.get("leverage_experiment", {})
                          .get("time_stop_minutes", 60))
        maintenance = float(config.get("leverage_experiment", {})
                            .get("maintenance_margin_pct", 0.5))
        liq = liquidation_price(entry, float(trade["leverage"]),
                                maintenance, "short")
    else:
        horizon_min = 240
        liq = None
    end_ms = first_ms + horizon_min * 60_000
    window = sorted([c for c in candles
                     if c.open_time_ms is not None
                     and first_ms <= c.open_time_ms < end_ms],
                    key=lambda c: c.open_time_ms)
    base = {
        "symbol": trade["symbol"], "kind": kind,
        "leverage": trade.get("leverage"),
        "opened_at": trade["opened_at"], "entry": entry,
        "original_exit_reason": trade.get("exit_reason"),
        "original_pnl": trade.get("pnl"),
        "inverse_stop": round(short_stop, 8),
        "inverse_target": round(short_target, 8),
        "inverse_liquidation": round(liq, 8) if liq else None,
        "stop_distance_pct": round(stop_dist / entry * 100, 4),
        "target_distance_pct": round(target_dist / entry * 100, 4),
        "candle_source": source, "candles_in_window": len(window),
    }
    if not window or window[0].open_time_ms > first_ms:
        return {**base, "outcome": "data_gap",
                "reason": "pehli saaf candle ka data nahi mila"}
    exit_price = exit_reason = None
    exit_candle = None
    mfe = mae = 0.0  # short ke liye: neechay jana MFE, oopar MAE (R mein)
    for candle in window:
        if stop_dist > 0:
            mfe = max(mfe, (entry - candle.low) / stop_dist)
            mae = max(mae, (candle.high - entry) / stop_dist)
        if liq is not None and candle.open >= liq:
            exit_price, exit_reason = liq, "liquidation"
        elif candle.high >= short_stop:
            exit_price, exit_reason = short_stop, "stop"
        elif candle.low <= short_target:
            exit_price, exit_reason = short_target, "target"
        if exit_reason:
            exit_candle = candle
            break
    if exit_reason is None:
        # Horizon poora cover hua tab hi time-stop ka dawa
        if window[-1].open_time_ms < end_ms - 60_000:
            return {**base, "outcome": "data_gap",
                    "reason": "horizon poora cover nahi, exit bhi nahi laga",
                    "inverse_mfe_r": round(mfe, 4),
                    "inverse_mae_r": round(mae, 4)}
        exit_price, exit_reason = window[-1].close, "time_stop"
        exit_candle = window[-1]
    holding = ((exit_candle.open_time_ms + 60_000) / 1000
               - opened.timestamp()) / 60.0
    if kind == "leverage":
        margin = float(trade["margin"])
        notional = float(trade["notional"])
        costs = trade_costs(notional, margin, config,
                            holding_minutes=max(0.0, holding))
        if exit_reason == "liquidation":
            pnl = -margin
        else:
            gross = notional * (1.0 - exit_price / entry)
            pnl = max(gross - costs["total_cost"], -margin)
        cost_total = costs["total_cost"]
    else:
        qty = float(trade["quantity"])
        slip = float(config["fees"].get("slippage_pct", 0.0)) / 100.0
        entry_fill = entry * (1.0 - slip)      # short entry neechay fill
        exit_fill = exit_price * (1.0 + slip)  # wapas khareed oopar fill
        entry_fee = float(trade.get("entry_fee", 0.0))
        exit_fee = exit_fill * qty * float(config["fees"]["sell_pct"]) / 100.0
        pnl = qty * (entry_fill - exit_fill) - entry_fee - exit_fee
        cost_total = round(entry_fee + exit_fee
                           + qty * entry * slip + qty * exit_price * slip, 6)
    outcome = ("liquidation" if exit_reason == "liquidation"
               else "win" if pnl > 0 else "lose" if pnl < 0 else "breakeven")
    return {**base, "outcome": outcome, "exit_reason": exit_reason,
            "exit_price": round(exit_price, 8),
            "exit_at": datetime.fromtimestamp(
                (exit_candle.open_time_ms + 60_000) / 1000,
                tz=PKT).isoformat(),
            "holding_minutes": round(max(0.0, holding), 2),
            "inverse_pnl": round(pnl, 6), "inverse_costs": round(cost_total, 6),
            "inverse_mfe_r": round(mfe, 4), "inverse_mae_r": round(mae, 4)}


def _stats(rows: list, pnl_key: str) -> dict:
    resolved = [r for r in rows if r["outcome"] != "data_gap"]
    wins = [r for r in resolved if r["outcome"] == "win"]
    losses = [r for r in resolved if r["outcome"] in ("lose", "liquidation")]
    net = round(sum(float(r[pnl_key]) for r in resolved), 6)
    gross_win = sum(float(r[pnl_key]) for r in wins)
    gross_loss = -sum(float(r[pnl_key]) for r in losses)
    return {
        "trades": len(rows), "resolved": len(resolved),
        "data_gap": len(rows) - len(resolved),
        "win": len(wins), "lose": len(losses),
        "liquidation": sum(1 for r in resolved
                           if r["outcome"] == "liquidation"),
        "breakeven": sum(1 for r in resolved
                         if r["outcome"] == "breakeven"),
        "net_pnl": net,
        "expectancy": round(net / len(resolved), 6) if resolved else None,
        "profit_factor": (round(gross_win / gross_loss, 4)
                          if gross_loss > 0 else None),
        "avg_win": round(gross_win / len(wins), 6) if wins else None,
        "avg_loss": round(-gross_loss / len(losses), 6) if losses else None,
    }


def analyze_inverse(challenge: dict, experiment: dict, config: dict,
                    fetcher=None, delay: float = 0.05) -> dict:
    """Tamam band trades ka ulta hisaab + pattern jaanch."""
    jobs = []
    for trade in challenge.get("closed_trades", []):
        jobs.append(("challenge", trade))
    for key in sorted(experiment.get("sleeves", {})):
        for trade in experiment["sleeves"][key].get("closed_trades", []):
            jobs.append(("leverage", trade))
    rows = []
    for kind, trade in jobs:
        opened = datetime.fromisoformat(trade["opened_at"])
        first_clean = (opened.replace(second=0, microsecond=0)
                       + timedelta(minutes=1))
        horizon = 60 if kind == "leverage" else 240
        if fetcher is not None:
            candles, source = fetcher(trade["symbol"],
                                      int(first_clean.timestamp() * 1000),
                                      horizon)
        else:
            candles, source = fetch_historical_1m(
                trade["symbol"], int(first_clean.timestamp() * 1000),
                horizon, config)
            if delay > 0:
                time.sleep(delay)
        row = inverse_outcome(trade, candles, config, kind, source)
        if row["outcome"] == "data_gap" and source and ";" in source:
            row["reason"] = f"{row['reason']} ({source})"
        rows.append(row)
    by_ledger = {}
    for label, subset in (
            ("challenge", [r for r in rows if r["kind"] == "challenge"]),
            ("50x", [r for r in rows if r.get("leverage") == 50]),
            ("100x", [r for r in rows if r.get("leverage") == 100])):
        if subset:
            by_ledger[label] = _stats(subset, "inverse_pnl")
    original_rows = [{**r, "outcome": (
        "win" if float(r["original_pnl"]) > 0 else
        "lose" if float(r["original_pnl"]) < 0 else "breakeven")}
        for r in rows]
    # Pattern: asal haar ki wajahen ginti ke saath
    lev = [t for kind, t in jobs if kind == "leverage"]
    pattern = {
        "original_exit_reasons": {},
        "inverse_exit_reasons": {},
        "avg_stop_distance_pct": None,
        "avg_target_distance_pct": None,
        "trades_where_inverse_wins": sum(
            1 for r in rows if r["outcome"] == "win"),
        "original_losses_inverse_resolved": sum(
            1 for r in rows if float(r["original_pnl"]) < 0
            and r["outcome"] != "data_gap"),
        "original_losses_inverse_win": sum(
            1 for r in rows if float(r["original_pnl"]) < 0
            and r["outcome"] == "win"),
        "original_wins_inverse_lose": sum(
            1 for r in rows if float(r["original_pnl"]) > 0
            and r["outcome"] in ("lose", "liquidation")),
    }
    for r in rows:
        key = str(r["original_exit_reason"])
        pattern["original_exit_reasons"][key] = \
            pattern["original_exit_reasons"].get(key, 0) + 1
        key = str(r.get("exit_reason") or r["outcome"])
        pattern["inverse_exit_reasons"][key] = \
            pattern["inverse_exit_reasons"].get(key, 0) + 1
    if rows:
        pattern["avg_stop_distance_pct"] = round(
            sum(r["stop_distance_pct"] for r in rows) / len(rows), 4)
        pattern["avg_target_distance_pct"] = round(
            sum(r["target_distance_pct"] for r in rows) / len(rows), 4)
    if lev:
        sig = [t.get("signal") or {} for t in lev]
        moms = [s["momentum_5m_pct"] for s in sig
                if s.get("momentum_5m_pct") is not None]
        vols = [s["volume_ratio_5m"] for s in sig
                if s.get("volume_ratio_5m") is not None]
        pattern["leverage_entry_momentum_5m_avg_pct"] = (
            round(sum(moms) / len(moms), 4) if moms else None)
        pattern["leverage_entry_volume_ratio_avg"] = (
            round(sum(vols) / len(vols), 3) if vols else None)
        pattern["leverage_same_symbol_reentries"] = sum(
            1 for t in lev if int(t.get("reentry_no") or 1) > 1)
    return {
        "generated_at": datetime.now(PKT).isoformat(),
        "paper_only": True,
        "method": ("wohi entry, mirror stop/target, wohi time-stop, "
                   "fees/funding/slippage/liquidation samet, asal band "
                   "1m candles; data na milay to data_gap"),
        "original": _stats(original_rows, "original_pnl"),
        "inverse": _stats(rows, "inverse_pnl"),
        "by_ledger_inverse": by_ledger,
        "pattern": pattern,
        "rows": rows,
    }


def render_inverse_report(analysis: dict) -> str:
    o, i, pat = analysis["original"], analysis["inverse"], analysis["pattern"]
    lines = [
        "# Ulta Post-Mortem Report (short/long refine)",
        "",
        f"Waqt: {analysis['generated_at']} | sirf paper/shadow hisaab, "
        "asal paisa kabhi nahi.",
        f"Tareeqa: {analysis['method']}.",
        "",
        "## Asal vs ulta",
        f"- Asal (long): band {o['trades']} win {o['win']} lose {o['lose']} "
        f"net {o['net_pnl']:+.4f} USDT expectancy {o['expectancy']} "
        f"profit factor {o['profit_factor']}",
        f"- Ulta (short): resolved {i['resolved']}/{i['trades']} "
        f"(data_gap {i['data_gap']}) win {i['win']} lose {i['lose']} "
        f"liquidation {i['liquidation']} net {i['net_pnl']:+.4f} USDT "
        f"expectancy {i['expectancy']} profit factor {i['profit_factor']}",
        "",
        "## Ledger ke hisaab se ulta",
    ]
    for label, s in analysis["by_ledger_inverse"].items():
        lines.append(
            f"- {label}: resolved {s['resolved']}/{s['trades']} "
            f"win {s['win']} lose {s['lose']} net {s['net_pnl']:+.4f} "
            f"expectancy {s['expectancy']} PF {s['profit_factor']}")
    lines += [
        "",
        "## Pattern",
        f"- Asal exit wajahen: {pat['original_exit_reasons']}",
        f"- Ulta exit wajahen: {pat['inverse_exit_reasons']}",
        f"- Ausat stop faasla {pat['avg_stop_distance_pct']}% | ausat "
        f"target faasla {pat['avg_target_distance_pct']}% "
        "(target door hai, is liye ulta jeet seedhi 23/7 nahi banti: "
        "ulta stop qareeb hai, pehle lagta hai)",
        f"- Asal haar mein se ulta resolved "
        f"{pat['original_losses_inverse_resolved']}, ulta jeet "
        f"{pat['original_losses_inverse_win']}; asal jeet ulta haar "
        f"{pat['original_wins_inverse_lose']}",
        "",
        "## Har trade",
        "| ledger | coin | entry waqt PKT | asal | ulta | ulta wajah | ulta PnL | source |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in analysis["rows"]:
        ledger = r["kind"] if r["kind"] == "challenge" else f"{r['leverage']}x"
        lines.append(
            f"| {ledger} | {r['symbol']} | {r['opened_at'][:16]} | "
            f"{r['original_pnl']:+.4f} | {r['outcome']} | "
            f"{r.get('exit_reason') or r.get('reason', '')} | "
            f"{r.get('inverse_pnl', 0):+.4f} | {r['candle_source']} |")
    lines += [
        "",
        "Hadaf 23 win 7 lose hai, zamanat nahi. Nayi strategy simt "
        "trend se tay karti hai (short/long dono shadow), gates sakht "
        "barqarar hain; asal saboot aagay ki band shadow trades hain.",
        "",
    ]
    return "\n".join(lines)
