"""Ek saal backtest — loss coins par maujooda refined strategy.

Chief hukm 2026-12-26 17:34 PKT: pichle ek saal ka backtest karo
jin coins par bot ne trade li aur loss hua, report do loss kyun.

Tareeqa (saaf label): 5m band candles, signal band candle par,
entry agli candle ke open par (lookahead nahi). Asal scalp 1m/3m/5m
hai; ek saal 1m data bohat bara hai is liye 1m/3m tasdeeq is
backtest mein NAHI hai — ye farq natijay ko asal se naram (zyada
trades) kar sakta hai, report mein likha hai. Baqi qaiday wohi:
5m EMA9/21 simt long/short, VWAP48, momentum >=0.15% aur
anti-chase <=0.85%, volume ratio >=1.5, learning gate (momentum
<0.30 block, volume <2 wallet mein skip), cost cap target >=
5 guna round-trip cost, stop ATR14/max(0.25%), target 1.5R,
max-hold 60 minute sab se pehle unconditional, stop/target sirf
horizon andar, ek candle mein dono hon to stop pehle.
Ticket: wallet wala 20 USDT margin, 50x, notional 1000 USDT.
Costs: taker 0.05%+0.05%, slippage 0.02% dono taraf, funding
0.01%/8h prorated — farzi assumption, asal fee ka dawa nahi.
Liquidation: 50x, maintenance 0.5% assumption, ulta 1.5% move.
Ek waqt mein ek trade per coin (overlap nahi), daily hadd nahi
lagayi — ye bhi farq label hai.
Sirf paper, asal paisa/order/login kabhi nahi.
"""
from __future__ import annotations

from collections import deque

MARGIN = 20.0
LEVERAGE = 50.0
NOTIONAL = MARGIN * LEVERAGE
ROUND_TRIP_COST_PCT = (0.05 + 0.02) * 2  # 0.14%
COST_CAP_MULTIPLE = 5.0
MAX_HOLD_CANDLES = 12  # 60 minute / 5m


def _costs(holding_minutes: float) -> float:
    fees = NOTIONAL * 0.05 / 100.0 * 2
    slippage = NOTIONAL * 0.02 / 100.0 * 2
    funding = NOTIONAL * 0.01 / 100.0 * holding_minutes / 480.0
    return fees + slippage + funding


def backtest_coin(candles: list[dict], config: dict | None = None) -> dict:
    """candles: [{open_time_ms, open, high, low, close, volume}] tartib mein.

    Sirf band candles farz hain (fetch incomplete gira deta hai).
    """
    cfg = config or {}
    min_mom = float(cfg.get("min_momentum_pct", 0.15))
    learn_mom = float(cfg.get("learning_momentum_pct", 0.30))
    max_mom = float(cfg.get("max_momentum_pct", 0.85))
    min_vol = float(cfg.get("min_volume_ratio", 1.5))
    learn_vol = float(cfg.get("learning_volume_ratio", 2.0))
    cost_mult = float(cfg.get("cost_cap_multiple", COST_CAP_MULTIPLE))
    target_rr = float(cfg.get("target_rr", 1.5))
    stop_mult = float(cfg.get("stop_atr_multiplier", 1.0))
    max_hold = int(cfg.get("max_hold_candles", MAX_HOLD_CANDLES))
    trades = []
    signals = 0
    blocked_learning = 0
    blocked_cost_cap = 0
    blocked_liquidation_safety = 0
    ema9 = ema21 = None
    k9, k21 = 2 / 10, 2 / 22
    closes = deque(maxlen=5)
    volumes = deque(maxlen=21)
    vwap_window = deque(maxlen=48)  # (typical*vol, vol)
    vwap_pv = vwap_v = 0.0
    atr = None
    trs = []
    prev_close = None
    i = 0
    n = len(candles)
    while i < n:
        c = candles[i]
        close = float(c["close"])
        ema9 = close if ema9 is None else ema9 + k9 * (close - ema9)
        ema21 = close if ema21 is None else ema21 + k21 * (close - ema21)
        closes.append(close)
        volumes.append(float(c["volume"]))
        typical = (float(c["high"]) + float(c["low"]) + close) / 3.0
        pv = typical * float(c["volume"])
        if len(vwap_window) == 48:
            old_pv, old_v = vwap_window[0]
            vwap_pv -= old_pv
            vwap_v -= old_v
        vwap_window.append((pv, float(c["volume"])))
        vwap_pv += pv
        vwap_v += float(c["volume"])
        if prev_close is not None:
            tr = max(float(c["high"]) - float(c["low"]),
                     abs(float(c["high"]) - prev_close),
                     abs(float(c["low"]) - prev_close))
            if atr is None:
                trs.append(tr)
                if len(trs) == 14:
                    atr = sum(trs) / 14
            else:
                atr = (atr * 13 + tr) / 14
        prev_close = close

        # Signal sirf tab jab indicators tayyar hon aur agli candle ho
        if i < 60 or atr is None or i + 1 >= n or len(closes) < 5:
            i += 1
            continue
        direction = "short" if ema9 < ema21 else "long"
        sign = 1.0 if direction == "long" else -1.0
        vwap = vwap_pv / vwap_v if vwap_v > 0 else None
        momentum = (close / list(closes)[-4] - 1.0) * 100.0
        vol_list = list(volumes)
        avg_vol = sum(vol_list[-21:-1]) / 20 if len(vol_list) >= 21 else None
        vol_ratio = (float(c["volume"]) / avg_vol
                     if avg_vol and avg_vol > 0 else None)
        checks = [
            sign * (ema9 - ema21) > 0,
            vwap is not None and sign * (close - vwap) > 0,
            sign * momentum >= min_mom,
            abs(momentum) <= max_mom,  # anti-chase
            vol_ratio is not None and vol_ratio >= min_vol,
        ]
        if not all(checks):
            i += 1
            continue
        signals += 1
        # Learning gate: kamzor momentum block, volume <2 wallet skip
        if abs(momentum) < learn_mom or (vol_ratio is not None and vol_ratio < learn_vol):
            blocked_learning += 1
            i += 1
            continue
        entry = float(candles[i + 1]["open"])  # agli candle open, lookahead nahi
        stop_dist = max(atr * stop_mult, entry * 0.25 / 100.0)
        stop = entry - sign * stop_dist
        target = entry + sign * stop_dist * target_rr
        stop_pct = stop_dist / entry * 100.0
        target_pct = stop_pct * target_rr
        if target_pct < ROUND_TRIP_COST_PCT * cost_mult:
            blocked_cost_cap += 1
            i += 1
            continue
        liq_dist_pct = 100.0 / LEVERAGE - 0.5  # 1.5%
        if stop_pct > liq_dist_pct * 0.7:
            blocked_liquidation_safety += 1
            i += 1
            continue
        liq_price = entry * (1.0 - sign * liq_dist_pct / 100.0)
        # Exit: max-hold pehle — sirf horizon (12 candle) andar dekho
        exit_price = exit_reason = None
        exit_idx = min(i + 1 + max_hold - 1, n - 1)
        holding = 60.0
        for j in range(i + 1, min(i + 1 + max_hold, n)):
            cj = candles[j]
            o, h, l = float(cj["open"]), float(cj["high"]), float(cj["low"])
            if sign * (o - liq_price) <= 0:
                exit_price, exit_reason = liq_price, "liquidation"
            elif (l <= stop if sign > 0 else h >= stop):
                exit_price, exit_reason = stop, "stop"
            elif (h >= target if sign > 0 else l <= target):
                exit_price, exit_reason = target, "target"
            if exit_reason:
                exit_idx = j
                holding = (j - i) * 5.0
                break
        if exit_reason is None:
            exit_price = float(candles[exit_idx]["close"])
            exit_reason = "time_stop"
            holding = (exit_idx - i) * 5.0
        costs = _costs(holding)
        if exit_reason == "liquidation":
            pnl = -MARGIN
            gross = pnl + costs
        else:
            gross = sign * NOTIONAL * (exit_price / entry - 1.0)
            pnl = max(gross - costs, -MARGIN)
        trades.append({
            "direction": direction, "entry": entry, "exit": exit_price,
            "exit_reason": exit_reason, "pnl": round(pnl, 6),
            "gross_pnl": round(gross, 6), "costs": round(costs, 6),
            "momentum_5m_pct": round(momentum, 4),
            "volume_ratio_5m": round(vol_ratio, 3) if vol_ratio else None,
            "stop_distance_pct": round(stop_pct, 4),
            "opened_at_ms": candles[i + 1].get("open_time_ms"),
            "holding_minutes": holding,
            "outcome": "win" if pnl > 0 else "lose" if pnl < 0 else "breakeven",
        })
        # Overlap nahi: exit candle ke baad se indicators dobara bharo
        # (indicators ko exit tak aagay barhana lazmi hai warna purani
        # qeematain signal mein aayengi — is liye i exit par le jao aur
        # darmiyan candles indicator loop se guzaro bina signal ke)
        for j in range(i + 1, exit_idx + 1):
            cj = candles[j]
            cl = float(cj["close"])
            ema9 = ema9 + k9 * (cl - ema9)
            ema21 = ema21 + k21 * (cl - ema21)
            closes.append(cl)
            volumes.append(float(cj["volume"]))
            typ = (float(cj["high"]) + float(cj["low"]) + cl) / 3.0
            pvj = typ * float(cj["volume"])
            if len(vwap_window) == 48:
                old_pv, old_v = vwap_window[0]
                vwap_pv -= old_pv
                vwap_v -= old_v
            vwap_window.append((pvj, float(cj["volume"])))
            vwap_pv += pvj
            vwap_v += float(cj["volume"])
            tr = max(float(cj["high"]) - float(cj["low"]),
                     abs(float(cj["high"]) - prev_close),
                     abs(float(cj["low"]) - prev_close))
            atr = (atr * 13 + tr) / 14
            prev_close = cl
        i = exit_idx + 1
    return {"trades": trades, "signals": signals,
            "blocked_learning": blocked_learning,
            "blocked_cost_cap": blocked_cost_cap,
            "blocked_liquidation_safety": blocked_liquidation_safety,
            "candles": n}


def summarize(trades: list[dict]) -> dict:
    closed = len(trades)
    win = sum(t["outcome"] == "win" for t in trades)
    lose = sum(t["outcome"] == "lose" for t in trades)
    net = round(sum(t["pnl"] for t in trades), 4)
    gross_win = sum(t["pnl"] for t in trades if t["pnl"] > 0)
    gross_loss = -sum(t["pnl"] for t in trades if t["pnl"] < 0)
    equity = peak = dd = 0.0
    for t in trades:
        equity += t["pnl"]
        peak = max(peak, equity)
        dd = max(dd, peak - equity)
    return {
        "closed": closed, "win": win, "lose": lose,
        "breakeven": closed - win - lose,
        "liquidation": sum(t["exit_reason"] == "liquidation" for t in trades),
        "net_pnl": net,
        "gross_pnl": round(sum(t["gross_pnl"] for t in trades), 4),
        "costs": round(sum(t["costs"] for t in trades), 4),
        "win_rate_pct": round(win / closed * 100, 1) if closed else 0.0,
        "expectancy": round(net / closed, 4) if closed else 0.0,
        "profit_factor": (round(gross_win / gross_loss, 3)
                          if gross_loss > 0 else None),
        "max_drawdown_usdt": round(dd, 4),
        "long_closed": sum(t["direction"] == "long" for t in trades),
        "short_closed": sum(t["direction"] == "short" for t in trades),
    }
