"""Trader library one-by-one strategy test — sirf PUBLIC sabak.

Chief wazahat 2026-12-27 13:24 PKT: sirf public data, private
kabhi nahi. One by one trader: strategy/indicators lao, paper
test karo, phir agla; 50 best traders ke common points se 10
best strategies; improvement exact ginti se dekho.

Tartib aur imandari:
- Pehle library ke 50 traders se common themes ginay jatay hain
  (keyword frequency, har theme ke traders naam ke saath).
- Phir pehle 10 woh traders test hotay hain jin ki PUBLISHED
  strategy candle data par code rule ban sakti hai. Macro /
  catalyst / arbitrage / on-chain wali strategies (Soros,
  Druckenmiller, Simons, Dalio, Tepper, Cohen, Griffin waghera)
  candle rule mein imandari se nahi badalti — woh NOT-TESTABLE
  note hoti hain, jhoota proxy nahi banaya jata.
- Har rule pehle se tay hai (neechay STRATEGIES), parameter
  ghuma kar munafa nahi dhoonda gaya. Jahan trader ka asal
  timeframe din/hafta tha, 15m/1H par ye us ki ADAPTATION hai,
  asal strategy ka dawa nahi — har ek ke saath note hai.
- Backtest: ek saal band candles, 10 coins, entry agli candle
  open, stop pehle agar dono ek candle mein, margin 20,
  leverage 5x, notional 100, fees+slippage+funding wohi jo
  reset cohort mein hai, taake baseline se muqabla saaf ho.
- Walk-forward: pehle 70% in-sample, aakhri 30% out-of-sample.
  Gate wohi: OOS Gross PF>=1.25, Net PF>=1.15, expectancy>0.
  Gate pass na ho to checklist mein koi naya qaida nahi jata.
Sirf paper/shadow farzi paisa, asal order/login kabhi nahi.
"""
from __future__ import annotations

import json
import re
from collections import deque
from datetime import datetime, timezone, timedelta
from pathlib import Path

from .reset import (NOTIONAL, MARGIN, LEVERAGE, _costs, aggregate,
                    backtest_gate, fetch_15m_history,
                    summarize_cohort)
from .trader_library import load_library

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
         "LINKUSDT", "AEROUSDT", "NEARUSDT", "CRVUSDT", "HYPEUSDT"]
BASELINE_15M = {"closed": 597, "win": 225, "lose": 372,
                "gross_pnl": 45.5982, "costs": 85.5314,
                "net_pnl": -39.933, "expectancy": -0.0669}

# ------------------------------------------------------------------
# Common themes: 50 traders mein kya cheez baar baar aati hai
# ------------------------------------------------------------------
THEMES = {
    "trend_following": ["trend", "breakout", "new high", "momentum",
                        "stage-2", "uptrend"],
    "cut_losses_fast": ["cut loss", "cut losses", "cut losers",
                        "exit quickly", "sell failed", "stop"],
    "small_risk_per_trade": ["1%", "0.25", "risk/trade",
                             "risk per", "small", "position limit",
                             "size"],
    "let_winners_run": ["let winners", "pyramid", "add only",
                        "press", "sit tight", "stay with winners",
                        "asymmetric", "asymmetry"],
    "volume_confirmation": ["volume"],
    "moving_average_filter": ["ema", "moving average", "200-day",
                              "10-day", "ma ", "sma"],
    "never_average_down": ["never average", "no averaging",
                           "averaging down"],
    "macro_liquidity": ["macro", "liquidity", "central-bank",
                        "central bank"],
    "concentration_conviction": ["concentrat", "conviction",
                                 "high-conviction"],
    "systematic_mechanical": ["systematic", "mechanical",
                              "automated", "model", "quant"],
    "contrarian_fade_crowd": ["contrarian", "fade", "crowd",
                              "euphoric", "panic"],
    "risk_failure_leverage": ["risk failure", "leverage",
                              "liquidation", "margin"],
}


def common_themes(traders: list[dict]) -> list[dict]:
    """Har theme kitnay traders mein — exact ginti, naam saath."""
    out = []
    for theme, words in THEMES.items():
        names = []
        for t in traders:
            text = " ".join(str(t.get(k, "")) for k in
                            ("strategy", "risk", "entry_rule",
                             "exit_rule")).lower()
            if any(w in text for w in words):
                names.append(t["name"])
        out.append({"theme": theme, "traders_count": len(names),
                    "pct_of_50": round(len(names) / len(traders)
                                       * 100, 1) if traders else 0,
                    "traders": names})
    return sorted(out, key=lambda x: -x["traders_count"])


# ------------------------------------------------------------------
# 10 codable published strategies (pehle se tay rules)
# ------------------------------------------------------------------
STRATEGIES = [
    {"key": "livermore_pivotal_breakout", "trader": "Jesse Livermore",
     "rule": "close prior-20 high/low paar + EMA50/200 trend agree "
             "+ volume>=1.5; stop 1.5ATR, target 2R, hold 24h",
     "note": "asal pivotal point dinon par tha; 15m/1H adaptation"},
    {"key": "ptj_200ma_probe", "trader": "Paul Tudor Jones",
     "rule": "close EMA200 reclaim/cross sahi simt + volume>=1; "
             "stop 1.5ATR, target 5R (reported 5:1), hold 7d",
     "note": "asal 200-day MA; yahan EMA200 candle par adaptation"},
    {"key": "seykota_ema_cross", "trader": "Ed Seykota",
     "rule": "EMA20 EMA50 cross + qeemat EMA200 sahi taraf; "
             "stop 1.5ATR, target 4R, hold 7d",
     "note": "asal EMA crossover/channel; period public nahi, "
             "20/50 aam adaptation"},
    {"key": "dennis_turtle_20", "trader": "Richard Dennis",
     "rule": "20-candle breakout; stop 2ATR (2N), exit opposite "
             "10-candle channel ya 6R cap, hold 7d",
     "note": "asal 20-day/10-day; candle par wohi ginti"},
    {"key": "schwartz_10ema", "trader": "Marty Schwartz",
     "rule": "EMA50/200 trend mein EMA10 reclaim + volume>=1; "
             "stop 1ATR, target 2R, hold 24h",
     "note": "asal 10-day EMA red/green light adaptation"},
    {"key": "minervini_pivot", "trader": "Mark Minervini",
     "rule": "LONG sirf: EMA50>EMA200, qeemat dono se oopar, "
             "tight contraction (10-candle range<2.5ATR) ke baad "
             "prior-10 high breakout + volume>=2; stop contraction "
             "low ke neechay (cap 2ATR), target 2R, hold 72h",
     "note": "SEPA fundamentals candle mein nahi; sirf technical "
             "hissa, long-only jaisa asal"},
    {"key": "oneil_breakout_volume", "trader": "William O'Neil",
     "rule": "LONG sirf: EMA50>EMA200 uptrend mein prior-20 high "
             "breakout + volume>=2; stop -7.5% (asal 7-8% qaida), "
             "target +22.5% (asal 20-25%), hold 7d",
     "note": "CAN SLIM fundamentals nahi; sirf breakout/volume/"
             "stop/target qaida"},
    {"key": "darvas_box", "trader": "Nicolas Darvas",
     "rule": "LONG sirf: tight box (20-candle range<3ATR) top "
             "breakout + volume>=2; stop prior-10 low neechay "
             "(cap 2.5ATR), target 3R, hold 7d",
     "note": "asal box dinon par; candle adaptation, long-only"},
    {"key": "raschke_holy_grail", "trader": "Linda Raschke",
     "rule": "ADX14>30 + EMA50/200 trend + EMA20 pullback touch "
             "pichli 5 mein + reclaim; stop prior-5 swing, "
             "target 2R, hold 24h",
     "note": "Holy Grail published setup; ADX Wilder hisaab"},
    {"key": "verified16_default", "trader": "16 verified common",
     "rule": "DEFAULT: EMA50/200 trend + EMA20 pullback reclaim + "
             "volume>=1.5 + Williams %R extreme against nahi; "
             "stop 1.5ATR, target 2.5R asymmetry, hold 72h, "
             "risk 1% equity, leverage cap 5x, averaging/leverage-"
             "concentration mana (failure cases anti-rule)",
     "note": "16 verified case walay traders ka mushtarka synthesis; "
             "failure/illegal cases sabak anti-rule hain, copy nahi"},
    {"key": "williams_pct_r", "trader": "Larry Williams",
     "rule": "EMA50/200 trend mein Williams %R(14) -80 oopar cross "
             "long / -20 neechay cross short + volume>=1.5; "
             "stop 1.5ATR, target 2R, hold 24h",
     "note": "COT/seasonality candle data mein nahi; sirf %R + "
             "volatility/volume hissa — adhoori adaptation saaf"},
]

NOT_TESTABLE = [
    ("George Soros", "reflexivity/macro peg — fundamental catalyst, "
     "candle rule nahi"),
    ("Stanley Druckenmiller", "liquidity/central-bank regime — "
     "macro data chahiye"),
    ("Jim Simons", "statistical models band; public rule nahi"),
    ("Ray Dalio", "debt-cycle macro model / risk parity portfolio"),
    ("David Tepper", "distressed claims + policy backstop"),
    ("Steve Cohen", "catalyst/information edge"),
    ("Ken Griffin", "convertible arbitrage / pod risk book"),
    ("Arthur Hayes / Raoul Pal / Willy Woo / Cobie / Kang / "
     "Novogratz / Morehead / Samani / Ari Paul / GCR / Hsaka",
     "macro/on-chain/valuation thesis — candle rule imandari se "
     "nahi banta"),
    ("Tom Sosnoff / Cordier / Bruton / Niederhoffer",
     "options premium selling — options data chahiye"),
    ("Su Zhu / Hwang / Leeson / Sarao", "risk/legal failure cases "
     "— warning, strategy nahi"),
    ("Paul Rotter / Tom Baldwin", "order-book/pit scalping — "
     "tick data chahiye, candle nahi"),
]


def _indicators(candles: list[dict]) -> list[dict]:
    """EMA10/20/50/200, ATR14, RSI14, ADX14, %R14, volume ratio,
    prior highs/lows — sirf us candle tak ka data, lookahead nahi.
    Prior channel current candle ko shamil nahi karta."""
    out = []
    ema = {p: None for p in (10, 20, 50, 200)}
    k = {p: 2.0 / (p + 1) for p in ema}
    atr = None
    trs, gains, losses = [], [], []
    avg_gain = avg_loss = None
    # Wilder ADX
    adx = dx_smooth = tr_smooth = plus_smooth = minus_smooth = None
    dxs = []
    prev = None
    volumes = deque(maxlen=20)
    highs, lows = deque(maxlen=20), deque(maxlen=20)
    for c in candles:
        close, high, low = (float(c["close"]), float(c["high"]),
                            float(c["low"]))
        prior = {n: (max(list(highs)[-n:]) if len(highs) >= n
                     else None) for n in (10, 20)}
        prior_low = {n: (min(list(lows)[-n:]) if len(lows) >= n
                         else None) for n in (10, 20)}
        range10 = (prior[10] - prior_low[10]
                   if prior[10] is not None else None)
        range20 = (prior[20] - prior_low[20]
                   if prior[20] is not None else None)
        swing5_high = max(list(highs)[-5:]) if len(highs) >= 5 else None
        swing5_low = min(list(lows)[-5:]) if len(lows) >= 5 else None
        for p in ema:
            ema[p] = close if ema[p] is None else \
                ema[p] + k[p] * (close - ema[p])
        if prev is not None:
            pc, ph, pl = prev
            tr = max(high - low, abs(high - pc), abs(low - pc))
            if atr is None:
                trs.append(tr)
                if len(trs) == 14:
                    atr = sum(trs) / 14
            else:
                atr = (atr * 13 + tr) / 14
            change = close - pc
            gain, loss = max(change, 0.0), max(-change, 0.0)
            if avg_gain is None:
                gains.append(gain); losses.append(loss)
                if len(gains) == 14:
                    avg_gain = sum(gains) / 14
                    avg_loss = sum(losses) / 14
            else:
                avg_gain = (avg_gain * 13 + gain) / 14
                avg_loss = (avg_loss * 13 + loss) / 14
            up, down = high - ph, pl - low
            plus_dm = up if up > down and up > 0 else 0.0
            minus_dm = down if down > up and down > 0 else 0.0
            if tr_smooth is None:
                tr_smooth, plus_smooth, minus_smooth = tr, plus_dm, minus_dm
            else:
                tr_smooth = tr_smooth - tr_smooth / 14 + tr
                plus_smooth = plus_smooth - plus_smooth / 14 + plus_dm
                minus_smooth = minus_smooth - minus_smooth / 14 + minus_dm
            if tr_smooth > 0:
                plus_di = 100 * plus_smooth / tr_smooth
                minus_di = 100 * minus_smooth / tr_smooth
                denom = plus_di + minus_di
                dx = 100 * abs(plus_di - minus_di) / denom if denom else 0.0
                if adx is None:
                    dxs.append(dx)
                    if len(dxs) == 14:
                        adx = sum(dxs) / 14
                else:
                    adx = (adx * 13 + dx) / 14
        rsi = None
        if avg_gain is not None:
            rsi = 100.0 if avg_loss == 0 else \
                100.0 - 100.0 / (1.0 + avg_gain / avg_loss)
        pct_r = None
        hh = max(list(highs)[-13:] + [high]) if len(highs) >= 13 else None
        ll = min(list(lows)[-13:] + [low]) if len(lows) >= 13 else None
        if hh is not None and hh > ll:
            pct_r = -100.0 * (hh - close) / (hh - ll)
        vol_ratio = None
        if len(volumes) == 20 and sum(volumes) > 0:
            vol_ratio = float(c["volume"]) / (sum(volumes) / 20.0)
        out.append({"ema10": ema[10], "ema20": ema[20],
                    "ema50": ema[50], "ema200": ema[200],
                    "atr": atr, "rsi": rsi, "adx": adx,
                    "pct_r": pct_r, "volume_ratio": vol_ratio,
                    "prior_high10": prior[10],
                    "prior_high20": prior[20],
                    "prior_low10": prior_low[10],
                    "prior_low20": prior_low[20],
                    "range10": range10, "range20": range20,
                    "swing5_high": swing5_high,
                    "swing5_low": swing5_low})
        volumes.append(float(c["volume"]))
        highs.append(high); lows.append(low)
        prev = (close, high, low)
    return out


def _sig(direction, stop_dist, rr, hold_hours, channel_exit=None):
    return {"direction": direction, "stop_dist": stop_dist,
            "rr": rr, "hold_hours": hold_hours,
            "channel_exit": channel_exit}


def signal_for(key: str, candles, ind, i: int):
    """Band candle i par strategy signal ya None. Entry agli open."""
    if i < 210 or i + 1 >= len(candles):
        return None
    x, p = ind[i], ind[i - 1]
    if x["atr"] is None or x["volume_ratio"] is None:
        return None
    close = float(candles[i]["close"])
    prev_close = float(candles[i - 1]["close"])
    atr, vol = x["atr"], x["volume_ratio"]
    trend_up = x["ema50"] > x["ema200"] and close > x["ema200"]
    trend_dn = x["ema50"] < x["ema200"] and close < x["ema200"]

    if key == "livermore_pivotal_breakout":
        if vol < 1.5:
            return None
        if trend_up and close > x["prior_high20"]:
            return _sig("long", 1.5 * atr, 2.0, 24)
        if trend_dn and close < x["prior_low20"]:
            return _sig("short", 1.5 * atr, 2.0, 24)
    elif key == "ptj_200ma_probe":
        if vol < 1.0:
            return None
        if prev_close <= p["ema200"] and close > x["ema200"]:
            return _sig("long", 1.5 * atr, 5.0, 168)
        if prev_close >= p["ema200"] and close < x["ema200"]:
            return _sig("short", 1.5 * atr, 5.0, 168)
    elif key == "seykota_ema_cross":
        if p["ema20"] <= p["ema50"] and x["ema20"] > x["ema50"] \
                and close > x["ema200"]:
            return _sig("long", 1.5 * atr, 4.0, 168)
        if p["ema20"] >= p["ema50"] and x["ema20"] < x["ema50"] \
                and close < x["ema200"]:
            return _sig("short", 1.5 * atr, 4.0, 168)
    elif key == "dennis_turtle_20":
        if close > x["prior_high20"]:
            return _sig("long", 2.0 * atr, 6.0, 168, "low10")
        if close < x["prior_low20"]:
            return _sig("short", 2.0 * atr, 6.0, 168, "high10")
    elif key == "schwartz_10ema":
        if vol < 1.0:
            return None
        if trend_up and prev_close <= p["ema10"] and close > x["ema10"]:
            return _sig("long", 1.0 * atr, 2.0, 24)
        if trend_dn and prev_close >= p["ema10"] and close < x["ema10"]:
            return _sig("short", 1.0 * atr, 2.0, 24)
    elif key == "minervini_pivot":
        if trend_up and close > x["ema50"] and vol >= 2.0 \
                and x["range10"] is not None \
                and x["range10"] < 2.5 * atr \
                and close > x["prior_high10"]:
            dist = min(max(close - x["prior_low10"], 0.5 * atr),
                       2.0 * atr)
            return _sig("long", dist, 2.0, 72)
    elif key == "oneil_breakout_volume":
        if trend_up and vol >= 2.0 and close > x["prior_high20"]:
            return _sig("long", 0.075 * close, 3.0, 168)
    elif key == "darvas_box":
        if close > x["ema200"] and vol >= 2.0 \
                and x["range20"] is not None \
                and x["range20"] < 3.0 * atr \
                and close > x["prior_high20"]:
            dist = min(max(close - x["prior_low10"], 0.5 * atr),
                       2.5 * atr)
            return _sig("long", dist, 3.0, 168)
    elif key == "raschke_holy_grail":
        if x["adx"] is None or x["adx"] <= 30:
            return None
        touched_long = any(
            float(candles[j]["low"]) <= ind[j]["ema20"] * 1.001
            for j in range(i - 5, i))
        touched_short = any(
            float(candles[j]["high"]) >= ind[j]["ema20"] * 0.999
            for j in range(i - 5, i))
        if trend_up and touched_long \
                and prev_close <= p["ema20"] and close > x["ema20"]:
            dist = min(max(close - x["swing5_low"], 0.5 * atr),
                       2.0 * atr)
            return _sig("long", dist, 2.0, 24)
        if trend_dn and touched_short \
                and prev_close >= p["ema20"] and close < x["ema20"]:
            dist = min(max(x["swing5_high"] - close, 0.5 * atr),
                       2.0 * atr)
            return _sig("short", dist, 2.0, 24)
    elif key == "verified16_default":
        if vol < 1.5 or x["pct_r"] is None:
            return None
        touched_long = any(
            float(candles[j]["low"]) <= ind[j]["ema20"] * 1.001
            for j in range(i - 8, i))
        touched_short = any(
            float(candles[j]["high"]) >= ind[j]["ema20"] * 0.999
            for j in range(i - 8, i))
        if trend_up and touched_long and prev_close <= p["ema20"] \
                and close > x["ema20"] and x["pct_r"] > -80 \
                and abs(close - x["ema20"]) <= atr:
            return _sig("long", 1.5 * atr, 2.5, 72)
        if trend_dn and touched_short and prev_close >= p["ema20"] \
                and close < x["ema20"] and x["pct_r"] < -20 \
                and abs(close - x["ema20"]) <= atr:
            return _sig("short", 1.5 * atr, 2.5, 72)
    elif key == "williams_pct_r":
        if vol < 1.5 or x["pct_r"] is None or p["pct_r"] is None:
            return None
        if trend_up and p["pct_r"] <= -80 and x["pct_r"] > -80:
            return _sig("long", 1.5 * atr, 2.0, 24)
        if trend_dn and p["pct_r"] >= -20 and x["pct_r"] < -20:
            return _sig("short", 1.5 * atr, 2.0, 24)
    return None


def backtest_strategy(key: str, candles, timeframe_minutes: int):
    """Ek coin ek strategy. Overlap nahi, haar cooldown wohi jo
    baseline mein hai (flip 240m, revenge 120m)."""
    ind = _indicators(candles)
    trades, signals = [], 0
    last_loss = None
    flip = max(1, int(240 / timeframe_minutes))
    revenge = max(1, int(120 / timeframe_minutes))
    i, n = 210, len(candles)
    while i < n - 1:
        sig = signal_for(key, candles, ind, i)
        if sig is None:
            i += 1
            continue
        signals += 1
        if last_loss is not None:
            age = i - last_loss[0]
            if (sig["direction"] != last_loss[1] and age < flip) \
                    or age < revenge:
                i += 1
                continue
        sign = 1.0 if sig["direction"] == "long" else -1.0
        entry = float(candles[i + 1]["open"])
        stop = entry - sign * sig["stop_dist"]
        target = entry + sign * sig["stop_dist"] * sig["rr"]
        max_hold = max(1, int(sig["hold_hours"] * 60
                              / timeframe_minutes))
        liq_price = entry * (1.0 - sign * (100.0 / LEVERAGE - 0.5)
                             / 100.0)
        exit_price = exit_reason = None
        exit_idx = min(i + max_hold, n - 1)
        for j in range(i + 1, min(i + 1 + max_hold, n)):
            cj = candles[j]
            o, h, l = (float(cj["open"]), float(cj["high"]),
                       float(cj["low"]))
            if sign * (o - liq_price) <= 0:
                exit_price, exit_reason = liq_price, "liquidation"
            elif (l <= stop if sign > 0 else h >= stop):
                exit_price, exit_reason = stop, "stop"
            elif (h >= target if sign > 0 else l <= target):
                exit_price, exit_reason = target, "target"
            elif sig["channel_exit"] and j > i + 1:
                # Turtle opposite channel: band close channel paar
                if sig["channel_exit"] == "low10" and \
                        ind[j]["prior_low10"] is not None and \
                        float(cj["close"]) < ind[j]["prior_low10"]:
                    exit_price = float(cj["close"])
                    exit_reason = "channel_exit"
                elif sig["channel_exit"] == "high10" and \
                        ind[j]["prior_high10"] is not None and \
                        float(cj["close"]) > ind[j]["prior_high10"]:
                    exit_price = float(cj["close"])
                    exit_reason = "channel_exit"
            if exit_reason:
                exit_idx = j
                break
        if exit_reason is None:
            exit_price = float(candles[exit_idx]["close"])
            exit_reason = "time_stop"
        holding = (exit_idx - i) * timeframe_minutes
        costs = _costs(holding)
        if exit_reason == "liquidation":
            pnl = -MARGIN
            gross = pnl + costs
        else:
            gross = sign * NOTIONAL * (exit_price / entry - 1.0)
            pnl = max(gross - costs, -MARGIN)
        trades.append({
            "symbol": candles[i].get("symbol"),
            "strategy": key, "timeframe_minutes": timeframe_minutes,
            "direction": sig["direction"], "entry": entry, "stop": stop, "target": target,
            "exit": exit_price, "exit_reason": exit_reason,
            "pnl": round(pnl, 6), "gross_pnl": round(gross, 6),
            "costs": round(costs, 6),
            "opened_at_ms": candles[i + 1].get("open_time_ms"),
            "exit_at_ms": candles[exit_idx].get("open_time_ms"),
            "holding_minutes": holding,
            "outcome": "win" if pnl > 0 else
                       "lose" if pnl < 0 else "breakeven"})
        if pnl < 0:
            last_loss = (exit_idx, sig["direction"])
        i = exit_idx + 1
    return {"trades": trades, "signals": signals, "candles": n}


def _split(trades):
    if not trades:
        return [], []
    times = sorted(t["opened_at_ms"] or 0 for t in trades)
    cut = times[int(len(times) * 0.7)] if len(times) > 1 else times[0]
    return ([t for t in trades if (t["opened_at_ms"] or 0) < cut],
            [t for t in trades if (t["opened_at_ms"] or 0) >= cut])


def run_all(candles_by_coin: dict, sources: dict) -> dict:
    results = {}
    for strat in STRATEGIES:
        per_tf = {}
        for tf, factor in ((15, 1), (60, 4)):
            all_trades, signals, per_coin = [], 0, {}
            for coin, candles15 in candles_by_coin.items():
                candles = aggregate(candles15, factor)
                r = backtest_strategy(strat["key"], candles, tf)
                all_trades += r["trades"]
                signals += r["signals"]
                per_coin[coin] = {"candles": r["candles"],
                                  **summarize_cohort(r["trades"])}
            ins, oos = _split(all_trades)
            full = summarize_cohort(all_trades)
            oos_s = summarize_cohort(oos)
            per_tf[f"{tf}m"] = {
                "signals": signals, "full": full,
                "in_sample": summarize_cohort(ins),
                "out_of_sample": oos_s,
                "gate": backtest_gate(oos_s, full),
                "per_coin": per_coin, "_trades": all_trades}
        results[strat["key"]] = {**strat, "per_timeframe": per_tf}
    ranked = sorted(
        results.values(),
        key=lambda r: r["per_timeframe"]["15m"]["full"]["expectancy"],
        reverse=True)
    return {"generated_at_pkt": datetime.now(PKT).isoformat(),
            "paper_only": True,
            "method": "ek saal band candles 10 coins, entry agli "
                      "open, stop pehle, margin20 lev5 notional100, "
                      "fees+slippage+funding baseline jaisay, "
                      "walk-forward 70/30, parameter ghumaya nahi",
            "sources": sources, "coins": list(candles_by_coin),
            "baseline_15m": BASELINE_15M,
            "strategies": results,
            "ranking_15m_expectancy": [r["key"] for r in ranked],
            "not_testable": [{"who": w, "why": y}
                             for w, y in NOT_TESTABLE]}


def fetch_all(days: int = 365):
    """Parallel fetch + /tmp cache (dobara run par wohi data)."""
    from concurrent.futures import ThreadPoolExecutor
    cache = Path("/tmp/paper-trade-candles-15m")
    cache.mkdir(exist_ok=True)

    def one(coin):
        f = cache / f"{coin}.json"
        if f.exists():
            d = json.loads(f.read_text())
            if len(d["candles"]) > 30000:
                return coin, d["candles"], d["source"] + " (cache)"
        c, src = fetch_15m_history(coin, days)
        f.write_text(json.dumps({"candles": c, "source": src}))
        return coin, c, src

    candles, sources = {}, {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        for coin, c, src in ex.map(one, COINS):
            candles[coin], sources[coin] = c, src
            print(coin, src, len(c), flush=True)
    return candles, sources


def main():
    library = load_library()
    themes = common_themes(library["traders"])
    candles, sources = fetch_all()
    report = run_all(candles, sources)
    report["common_themes"] = themes
    verified = verified_traders(library["traders"])
    report["verified16"] = {
        "count": len(verified),
        "names": [t["name"] for t in verified],
        "common_themes": common_themes(verified),
        "default_strategy": "verified16_default",
        "anti_rules": "leverage concentration, averaging down, "
                      "loss chhupana, spoofing — failure cases se, "
                      "hamesha mana"}
    account = ensure_paper_account()
    sims = {}
    for tf in ("15m", "60m"):
        trades = report["strategies"]["verified16_default"][
            "per_timeframe"][tf].pop("_trades")
        sims[tf] = simulate_paper_account(trades)
    for s in report["strategies"].values():
        for tf in s["per_timeframe"].values():
            tf.pop("_trades", None)
    report["paper_1000_to_10000"] = {
        "ledger_file": "data/paper_1000_to_10000.json",
        "start": PAPER_START, "target": PAPER_TARGET,
        "live_balance_now": account["balance"],
        "live_closed_now": len(account["closed_trades"]),
        "old_balances_snapshot": old_balances_snapshot(),
        "backtest_simulation": sims,
        "backtest_simulation_note": "simulation alag hai, live "
                                    "ledger balance nahi badalta"}
    out = REPO_ROOT / "data" / "trader_strategy_backtest.json"
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False),
                   encoding="utf-8")
    # Library json mein test natija jodo (asal fields barqarar)
    by_trader = {s["trader"]: s for s in STRATEGIES}
    for t in library["traders"]:
        s = by_trader.get(t["name"])
        if s:
            r = report["strategies"][s["key"]]
            t["paper_test"] = {
                "strategy_key": s["key"], "rule": s["rule"],
                "note": s["note"],
                "15m": r["per_timeframe"]["15m"]["full"],
                "60m": r["per_timeframe"]["60m"]["full"],
                "15m_gate": r["per_timeframe"]["15m"]["gate"],
                "60m_gate": r["per_timeframe"]["60m"]["gate"]}
    library["common_themes"] = themes
    library["strategy_test"] = {
        "generated_at_pkt": report["generated_at_pkt"],
        "ranking_15m_expectancy": report["ranking_15m_expectancy"],
        "baseline_15m": BASELINE_15M,
        "file": "data/trader_strategy_backtest.json"}
    (REPO_ROOT / "data" / "trader_library.json").write_text(
        json.dumps(library, indent=1, ensure_ascii=False),
        encoding="utf-8")
    for key in report["ranking_15m_expectancy"]:
        r = report["strategies"][key]
        f15 = r["per_timeframe"]["15m"]["full"]
        f60 = r["per_timeframe"]["60m"]["full"]
        print(key, "15m", f15["closed"], f15["win"], f15["lose"],
              f15["gross_pnl"], f15["costs"], f15["net_pnl"],
              f15["expectancy"], "| 60m", f60["closed"],
              f60["win"], f60["lose"], f60["net_pnl"],
              f60["expectancy"],
              "| gate15", r["per_timeframe"]["15m"]["gate"]["passed"],
              "gate60", r["per_timeframe"]["60m"]["gate"]["passed"])
    print("themes", [(t["theme"], t["traders_count"])
                     for t in themes])
    return report




# ------------------------------------------------------------------
# Naya paper hisaab 1000 -> 10000 (Chief 2026-12-27 13:31 PKT)
# Purani ginti alag mehfooz: ye ledger puranay wallet/cohort/daily
# ko haath nahi lagata, un ka snapshot sirf parh kar likha jata hai.
# ------------------------------------------------------------------
PAPER_START = 1000.0
PAPER_TARGET = 10000.0
PAPER_FILE = REPO_ROOT / "data" / "paper_1000_to_10000.json"


def verified_traders(traders):
    return [t for t in traders
            if not str(t["case"]).lower().startswith("not-public")]


def old_balances_snapshot():
    """Purana hisaab sirf parho — badlo kabhi nahi."""
    def load(name):
        try:
            return json.loads((REPO_ROOT / "data" / name)
                              .read_text(encoding="utf-8"))
        except Exception:
            return {}
    wallet = load("wallet_20.json")
    ledger = load("ledger.json")
    cohorts = load("cohorts.json").get("cohorts", {})
    lev = load("leverage_experiment.json")
    sleeves = lev.get("sleeves", {}) if isinstance(lev, dict) else {}
    return {
        "live_spot_1000": {
            "balance": ledger.get("account", {}).get("cash"),
            "closed": len(ledger.get("closed_trades", []))},
        "wallet_20": {"balance": wallet.get("balance"),
                      "closed": len(wallet.get("closed_trades", [])),
                      "win": sum(1 for t in wallet.get(
                          "closed_trades", []) if t.get("pnl", 0) > 0),
                      "lose": sum(1 for t in wallet.get(
                          "closed_trades", []) if t.get("pnl", 0) < 0)},
        "cohorts": {k: {"closed": len(v.get("closed_trades", []))}
                    for k, v in cohorts.items()},
        "leverage_sleeves": {
            k: {"balance": v.get("balance"),
                "closed": len(v.get("closed_trades", []))}
            for k, v in sleeves.items() if isinstance(v, dict)},
        "daily_10_to_100": "alag cohort, data/daily_target.json",
        "note": "purani ginti alag mehfooz, naya hisaab in mein "
                "shamil nahi hota"}


def ensure_paper_account(path=None):
    """Naya 1000->10000 ledger banao; maujood ho to waisa hi rakho."""
    p = Path(path) if path else PAPER_FILE
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    data = {"paper_only": True, "shadow_only": True,
            "warning": "Sirf farzi paisa, asal order/login kabhi nahi. "
                       "1000 se 10000 hadaf hai, zamanat nahi.",
            "created_pkt": datetime.now(PKT).isoformat(),
            "currency": "USDT farzi",
            "start_balance": PAPER_START, "target_balance": PAPER_TARGET,
            "balance": PAPER_START, "open_trade": None,
            "closed_trades": [],
            "default_strategy": "verified16_default",
            "old_balances_snapshot": old_balances_snapshot()}
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False),
                 encoding="utf-8")
    return data


def simulate_paper_account(trades, start=PAPER_START,
                           target=PAPER_TARGET, risk_pct=1.0):
    """Backtest trades ko 1000 walay hisaab par tartib se chalao.

    Ek waqt ek position, risk 1% equity, notional cap 5x equity,
    costs notional ke hisaab se. Trade ka gross% asal candle
    natijay se (gross/notional100). Target miltay hi ruk jao.
    """
    equity, peak, max_dd = start, start, 0.0
    closed = win = lose = 0
    gross_total = costs_total = 0.0
    busy_until = -1
    target_hit_at = None
    for t in sorted(trades, key=lambda x: x["opened_at_ms"] or 0):
        if (t["opened_at_ms"] or 0) <= busy_until:
            continue
        stop_pct = abs(t["entry"] - t.get("stop", t["entry"])) \
            / t["entry"] if t.get("stop") else 0.01
        risk_amount = equity * risk_pct / 100.0
        notional = min(risk_amount / max(stop_pct, 0.001),
                       equity * LEVERAGE)
        gross = t["gross_pnl"] / NOTIONAL * notional
        costs = t["costs"] / NOTIONAL * notional
        pnl = gross - costs
        equity += pnl
        gross_total += gross; costs_total += costs
        closed += 1
        win += pnl > 0; lose += pnl < 0
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
        busy_until = t["exit_at_ms"] or 0
        if equity >= target:
            target_hit_at = t["exit_at_ms"]
            break
        if equity <= 0:
            break
    return {"start": start, "target": target,
            "final_balance": round(equity, 4),
            "profit_loss": round(equity - start, 4),
            "closed": closed, "win": win, "lose": lose,
            "gross": round(gross_total, 4),
            "costs": round(costs_total, 4),
            "max_drawdown": round(max_dd, 4),
            "target_hit": target_hit_at is not None,
            "risk_pct_per_trade": risk_pct,
            "note": "ek waqt ek position, compounding, costs shamil"}


if __name__ == "__main__":
    main()
