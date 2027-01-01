"""Liquidity-sweep divergence 60m — an-dekha saal ek-run jaanch.

Claude CFO tay shuda qaida (2027-01-01): preregistration pehle,
random control pehle seen data par, phir sirf OKX public 15m fetch,
sha256 manifest, network band karke ek hi run. PASS bhi sirf
umeedwar hai, entry qaida nahi badalta. Sirf farzi/paper paisa;
asal paisa/account/order/exchange login kabhi nahi.

Random control tareeqa (preregistration mein pehle se tay):
har signal trade ke liye wahi coin, wahi simt, wahi stop faasla
(entry ke hisaab se fraction), wahi target R (2.5), wahi time-stop
(48h), wahi fees/slippage/funding (_costs); sirf entry waqt random
— signal entry ke +-7 din ke andar koi 60m candle open, entry
window ke andar aur poora 48h hold data ke andar lazmi. Exit
engine backtest wala hi: liquidation pehle, phir stop, phir
target, warna time-stop; ek candle mein stop+target hon to stop.

R tareef: risk_money = NOTIONAL * stop_dist / entry;
net R = pnl / risk_money, gross R = gross_pnl / risk_money.
Hafta-bootstrap: signal trades ko entry ke ISO hafte (UTC) par
group karke haftay replacement ke saath resample, ausat ka 2.5th
percentile nichla kinara. Signal-random ke liye har trade ka
paired farq (signal gross R - us trade ke 100 random draws ki
ausat gross R) unhi hafton par bootstrap hota hai.
"""
from __future__ import annotations

import http.client
import json
import random
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from .danger_skills import backtest
from .diagnostics import sweep_unseen_verdict
from .reset import LEVERAGE, MARGIN, NOTIONAL, _costs, aggregate

SKILL = "liquidity_sweep_divergence"
TF_MINUTES = 60
HOLD_HOURS = 48
RR = 2.5
COINS = ["AEROUSDT", "BNBUSDT", "BTCUSDT", "CRVUSDT", "ETHUSDT",
         "HYPEUSDT", "LINKUSDT", "NEARUSDT", "SOLUSDT", "XRPUSDT"]
WINDOW_START_MS = 1733011200000   # 2024-12-01 00:00 UTC
WINDOW_END_MS = 1764547200000     # 2025-12-01 00:00 UTC, exclusive
WARMUP_DAYS = 30                  # sirf indicators ke liye, signal nahi
SEED = 20261230
CONTROL_DRAWS = 100
BOOTSTRAP_B = 10000
OKX_BASE = "https://www.okx.com"


def normalize_candles(rows, symbol):
    """Seen/unseen file rows ko ek format mein: open_time_ms lazmi."""
    out = []
    for r in rows:
        ts = r.get("open_time_ms", r.get("ts"))
        if ts is None:
            raise ValueError(f"{symbol} candle mein ts/open_time_ms nahi: {r}")
        out.append({"symbol": symbol, "open_time_ms": int(ts),
                    "open": float(r["open"]), "high": float(r["high"]),
                    "low": float(r["low"]), "close": float(r["close"]),
                    "volume": float(r["volume"])})
    out.sort(key=lambda c: c["open_time_ms"])
    return out


def simulate(candles60, entry_idx, direction, stop_pct, rr=RR,
             hold_hours=HOLD_HOURS):
    """Backtest wala exit engine, entry candle index se.

    danger_skills.backtest mein signal i, entry i+1, scan
    i+1..i+max_hold (max_hold candles), time-stop close
    candles[i+max_hold], holding=(exit_idx-i)*tf. Yahan
    entry_idx=i+1 rakh kar bilkul wahi hisaab hai.
    """
    sign = 1.0 if direction == "long" else -1.0
    entry = float(candles60[entry_idx]["open"])
    stop_dist = entry * stop_pct
    stop = entry - sign * stop_dist
    target = entry + sign * stop_dist * rr
    max_hold = int(hold_hours * 60 / TF_MINUTES)
    liq = entry * (1 - sign * (100 / LEVERAGE - 0.5) / 100)
    exit_price = exit_reason = None
    exit_idx = min(entry_idx - 1 + max_hold, len(candles60) - 1)
    for j in range(entry_idx, min(entry_idx + max_hold, len(candles60))):
        cj = candles60[j]
        o, h, l = float(cj["open"]), float(cj["high"]), float(cj["low"])
        if sign * (o - liq) <= 0:
            exit_price, exit_reason = liq, "liquidation"
        elif (l <= stop if sign > 0 else h >= stop):
            exit_price, exit_reason = stop, "stop"
        elif (h >= target if sign > 0 else l <= target):
            exit_price, exit_reason = target, "target"
        if exit_reason:
            exit_idx = j
            break
    full_hold_available = entry_idx + max_hold <= len(candles60)
    if exit_reason is None:
        exit_price = float(candles60[exit_idx]["close"])
        exit_reason = "time_stop" if full_hold_available else "data_end"
    holding = (exit_idx - (entry_idx - 1)) * TF_MINUTES
    costs = _costs(holding)
    if exit_reason == "liquidation":
        pnl = -MARGIN
        gross = pnl + costs
    else:
        gross = sign * NOTIONAL * (exit_price / entry - 1)
        pnl = max(gross - costs, -MARGIN)
    risk_money = NOTIONAL * stop_pct
    return {"entry": entry, "stop": stop, "target": target,
            "exit": exit_price, "exit_reason": exit_reason,
            "exit_idx": exit_idx, "holding_minutes": holding,
            "pnl": pnl, "gross_pnl": gross, "costs": costs,
            "risk_money": risk_money,
            "net_r": pnl / risk_money, "gross_r": gross / risk_money,
            "full_hold_available": full_hold_available}


def signal_trades(candles15_by_coin, start_ms, end_ms):
    """Sweep backtest; signal window ke andar, data_end alag.

    Warm-up candles start se pehle sirf indicators ke liye hain:
    backtest poori series par chalta hai, phir sirf woh trades
    rehti hain jin ki entry candle open_time [start_ms, end_ms)
    mein hai (entry signal ke baad wali candle hai, is liye signal
    bhi window ke andar ya entry se ek ghanta pehle tak ho sakta
    hai — preregistration mein yehi tareef tay hai).
    """
    closed, data_end, per_coin = [], [], {}
    for coin in COINS:
        rows = candles15_by_coin.get(coin) or []
        if not rows:
            per_coin[coin] = {"candles15": 0, "candles60": 0,
                              "closed": 0, "data_end": 0,
                              "missing": True}
            continue
        c60 = aggregate(normalize_candles(rows, coin), 4)
        r = backtest(SKILL, c60, TF_MINUTES)
        idx_by_ms = {c["open_time_ms"]: k for k, c in enumerate(c60)}
        n_closed = n_end = 0
        for t in r["trades"]:
            entry_ms = t.get("opened_at_ms")
            if entry_ms is None or not (start_ms <= entry_ms < end_ms):
                continue
            entry_idx = idx_by_ms[entry_ms]
            stop_pct = abs(t["entry"] - t["stop"]) / t["entry"]
            sim = simulate(c60, entry_idx, t["direction"], stop_pct)
            row = {**t, "entry_idx": entry_idx, "stop_pct": stop_pct,
                   "net_r": sim["net_r"], "gross_r": sim["gross_r"],
                   "risk_money": sim["risk_money"],
                   "sim_pnl": sim["pnl"], "sim_gross_pnl": sim["gross_pnl"],
                   "sim_exit_reason": sim["exit_reason"]}
            if sim["exit_reason"] == "data_end":
                data_end.append(row)
                n_end += 1
            else:
                closed.append(row)
                n_closed += 1
        per_coin[coin] = {"candles15": len(rows), "candles60": len(c60),
                          "closed": n_closed, "data_end": n_end,
                          "missing": False}
    closed.sort(key=lambda t: (t["opened_at_ms"], t["symbol"]))
    return closed, data_end, per_coin


def random_control(candles15_by_coin, trades, start_ms, end_ms,
                   draws=CONTROL_DRAWS, seed=SEED):
    """Har signal trade ke `draws` random-entry control trades.

    Entry index: wahi coin ki 60m candles mein signal entry ke
    +-7 din (168 ghantay) ke andar, entry open_time window ke
    andar, poora 48h hold maujood, aur signal entry index khud
    nahi. Eligible index na ho to woh trade control se bahar
    darj hoti hai (andaza nahi).
    """
    rng = random.Random(seed)
    c60_by_coin = {}
    for coin in COINS:
        rows = candles15_by_coin.get(coin) or []
        c60_by_coin[coin] = (aggregate(normalize_candles(rows, coin), 4)
                             if rows else [])
    per_trade, draw_means = [], [[] for _ in range(draws)]
    skipped = 0
    for t in trades:
        c60 = c60_by_coin[t["symbol"]]
        entry_idx = t["entry_idx"]
        max_hold = int(HOLD_HOURS * 60 / TF_MINUTES)
        eligible = [k for k in range(max(0, entry_idx - 168),
                                     min(len(c60), entry_idx + 169))
                    if k != entry_idx
                    and start_ms <= c60[k]["open_time_ms"] < end_ms
                    and k + max_hold <= len(c60)]
        if not eligible:
            skipped += 1
            per_trade.append({"symbol": t["symbol"],
                              "opened_at_ms": t["opened_at_ms"],
                              "random_gross_r_mean": None,
                              "random_net_r_mean": None,
                              "eligible": 0})
            continue
        gross_rs, net_rs = [], []
        for d in range(draws):
            k = eligible[rng.randrange(len(eligible))]
            sim = simulate(c60, k, t["direction"], t["stop_pct"])
            gross_rs.append(sim["gross_r"])
            net_rs.append(sim["net_r"])
            draw_means[d].append(sim["gross_r"])
        per_trade.append({
            "symbol": t["symbol"], "opened_at_ms": t["opened_at_ms"],
            "signal_gross_r": t["gross_r"], "signal_net_r": t["net_r"],
            "random_gross_r_mean": sum(gross_rs) / len(gross_rs),
            "random_net_r_mean": sum(net_rs) / len(net_rs),
            "eligible": len(eligible)})
    draw_mean_gross_r = [sum(v) / len(v) if v else None
                         for v in draw_means]
    return {"per_trade": per_trade, "skipped_trades": skipped,
            "draw_mean_gross_r": draw_mean_gross_r, "draws": draws,
            "seed": seed}


def _percentile(sorted_vals, p):
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = p * (len(sorted_vals) - 1)
    lo = int(rank)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = rank - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def week_bootstrap_lower(values_by_week, b=BOOTSTRAP_B, seed=SEED,
                         p=0.025):
    """Hafta-cluster bootstrap ausat ka nichla kinara (2.5th pct)."""
    weeks = [v for v in values_by_week.values() if v]
    if not weeks:
        return None
    rng = random.Random(seed)
    means = []
    for _ in range(b):
        total, count = 0.0, 0
        for _ in range(len(weeks)):
            wk = weeks[rng.randrange(len(weeks))]
            total += sum(wk)
            count += len(wk)
        means.append(total / count)
    means.sort()
    return _percentile(means, p)


def _by_week(trades, value_fn):
    out = {}
    for t in trades:
        dt = datetime.fromtimestamp(t["opened_at_ms"] / 1000,
                                    tz=timezone.utc)
        iso = dt.isocalendar()
        key = f"{iso[0]}-W{iso[1]:02d}"
        out.setdefault(key, []).append(value_fn(t))
    return out


def evaluate(candles15_by_coin, start_ms=WINDOW_START_MS,
             end_ms=WINDOW_END_MS, draws=CONTROL_DRAWS, seed=SEED,
             bootstrap_b=BOOTSTRAP_B):
    """Ek run: signal backtest + random control + bootstrap + verdict."""
    trades, data_end, per_coin = signal_trades(
        candles15_by_coin, start_ms, end_ms)
    control = random_control(candles15_by_coin, trades, start_ms,
                             end_ms, draws=draws, seed=seed)
    paired = []
    for t, c in zip(trades, control["per_trade"]):
        if c["random_gross_r_mean"] is not None:
            paired.append({**t, "paired_diff_gross_r":
                           t["gross_r"] - c["random_gross_r_mean"]})
    net_rs = [t["net_r"] for t in trades]
    gross_rs = [t["gross_r"] for t in trades]
    diffs = [t["paired_diff_gross_r"] for t in paired]
    net_lower = week_bootstrap_lower(
        _by_week(trades, lambda t: t["net_r"]), b=bootstrap_b, seed=seed)
    diff_lower = week_bootstrap_lower(
        _by_week(paired, lambda t: t["paired_diff_gross_r"]),
        b=bootstrap_b, seed=seed)
    verdict = sweep_unseen_verdict(
        closed=len(trades), net_r_lower_975=net_lower,
        signal_minus_random_gross_r_lower=diff_lower)
    win = sum(1 for t in trades if t["pnl"] > 0)
    lose = sum(1 for t in trades if t["pnl"] < 0)
    return {
        "paper_only": True, "skill": SKILL, "timeframe_minutes": 60,
        "window_start_ms": start_ms, "window_end_ms_exclusive": end_ms,
        "seed": seed, "control_draws": draws, "bootstrap_b": bootstrap_b,
        "trades": len(trades), "win": win, "lose": lose,
        "breakeven": len(trades) - win - lose,
        "data_end_trades": len(data_end),
        "net": round(sum(t["pnl"] for t in trades), 6),
        "gross": round(sum(t["gross_pnl"] for t in trades), 6),
        "costs": round(sum(t["costs"] for t in trades), 6),
        "net_r_mean": (sum(net_rs) / len(net_rs)) if net_rs else None,
        "net_r_sum": sum(net_rs) if net_rs else None,
        "gross_r_mean": (sum(gross_rs) / len(gross_rs)) if gross_rs else None,
        "net_r_lower_975_week_bootstrap": net_lower,
        "signal_minus_random_gross_r_mean":
            (sum(diffs) / len(diffs)) if diffs else None,
        "signal_minus_random_gross_r_lower_975_week_bootstrap": diff_lower,
        "paired_trades": len(paired),
        "control_skipped_trades": control["skipped_trades"],
        "random_gross_r_mean_overall": (
            sum(c["random_gross_r_mean"] for c in control["per_trade"]
                if c["random_gross_r_mean"] is not None) / len(paired)
            if paired else None),
        "verdict": verdict, "per_coin": per_coin,
        "missing_coins": [c for c in COINS if per_coin[c]["missing"]],
        "entry_rule_changed": False,
        "_trades": trades, "_data_end": data_end, "_control": control,
    }


def fetch_okx_15m(symbol, start_ms, end_ms, opener=None,
                  sleep_s=0.11, max_retries=5):
    """Sirf OKX public history-candles 15m, [start_ms, end_ms).

    Bina key/login. Instrument na mile to khaali list + error
    darj; substitute kabhi nahi. 429/5xx par wahi request
    exponential backoff se dobara (nateeja dekh kar nahi).
    """
    inst = symbol[:-4] + "-USDT" if symbol.endswith("USDT") else symbol
    rows_by_ts, after, requests = {}, end_ms, 0
    while True:
        url = (f"{OKX_BASE}/api/v5/market/history-candles"
               f"?instId={inst}&bar=15m&after={after}&limit=100")
        payload, last_err = None, None
        for attempt in range(max_retries + 1):
            requests += 1
            req = urllib.request.Request(
                url, headers={"User-Agent": "paper-trade-bot (paper only)"})
            try:
                with (opener or urllib.request.urlopen)(req, timeout=30) as r:
                    payload = json.loads(r.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                last_err = f"HTTP {exc.code}"
                if exc.code not in (429, 500, 502, 503, 504) \
                        or attempt == max_retries:
                    return [], {"symbol": symbol, "error": last_err,
                                "url": url, "requests": requests}
            except (urllib.error.URLError, TimeoutError, OSError,
                    http.client.HTTPException, json.JSONDecodeError,
                    UnicodeDecodeError) as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                if attempt == max_retries:
                    return [], {"symbol": symbol, "error": last_err,
                                "url": url, "requests": requests}
            time.sleep(min(8.0, 0.5 * (2 ** attempt)))
        if not isinstance(payload, dict) or str(payload.get("code")) != "0":
            return [], {"symbol": symbol,
                        "error": f"okx code={payload.get('code') if isinstance(payload, dict) else '?'} msg={payload.get('msg') if isinstance(payload, dict) else payload}",
                        "url": url, "requests": requests}
        data = payload.get("data") or []
        if not data:
            break
        oldest = None
        for row in data:
            ts = int(row[0])
            oldest = ts if oldest is None else min(oldest, ts)
            if start_ms <= ts < end_ms and (len(row) < 9 or row[8] == "1"):
                rows_by_ts[ts] = {"ts": ts, "symbol": symbol,
                                  "open": float(row[1]),
                                  "high": float(row[2]),
                                  "low": float(row[3]),
                                  "close": float(row[4]),
                                  "volume": float(row[5]),
                                  "source": "okx"}
        if oldest is None or oldest <= start_ms:
            break
        after = oldest
        if sleep_s:
            time.sleep(sleep_s)
    rows = [rows_by_ts[ts] for ts in sorted(rows_by_ts)]
    return rows, {"symbol": symbol, "error": None, "requests": requests,
                  "rows": len(rows)}
