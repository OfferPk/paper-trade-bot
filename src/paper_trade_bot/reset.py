"""Best-of-best reset — 5m scalp band, 15m/30m/1H cohort rotation.

Chief hukm 2026-12-27 12:08-12:09 PKT: seekhna asal mein badlo,
insaan ko haraana hai to wohi ghalti dobara nahi. Tartib: agla
ghanta 15 minute, us se agla 30 minute, us se agla 1 hour — teeno
cohort alag exact ginti, costs/gross/net alag, entry report mein
timeframe lazmi. Rotation anchor 2026-12-27 13:00 PKT.

Saboot jis par reset hai: ek saal 5m backtest band 3932, win rate
38.4%, expectancy -1.6301, costs nuqsan ka 86%, gross manfi, koi
variant munafa nahi. Gemini gate: nayi strategy pehle backtest
Gross PF>=1.25, Net PF>=1.15. Chief ne 15m try ki manzoori di hai
is liye cohort paper trial sakht gates ke saath chal sakta hai,
lekin gate natija saaf likha jayega — pass ka jhoota dawa nahi.

Nayi strategy (pehle se tay, parameter ghumana band):
- Timeframe candle (15m/30m/1H) band ho, entry agli candle open.
- Trend: EMA50/EMA200 simt, qeemat EMA200 ki sahi taraf.
- Pullback: pichli 8 candles mein EMA20 chhua, ab close EMA20
  wapas paar (reclaim), EMA20 se faasla 1 ATR se zyada nahi
  (anti-chase), RSI long 40-70 / short 30-60.
- Volume ratio >=3 (pichli 20 candles ausat ke muqablay).
- Stop 1.5 ATR, target 2R, max-hold 24 ghantay sab se pehle
  unconditional, stop/target sirf horizon andar, dono ek candle
  mein hon to stop pehle.
- Ticket margin 20, leverage 5x, notional 100 — costs margin ka
  takreeban 0.7% (50x par 7% tha, yehi asal farq hai).
- Cost cap: target round-trip cost ka kam az kam 3 guna
  (7 guna 15m par target 0.98% maangta tha, ATR stop se kabhi
  poora nahi hota — 0 trade saboot; 3 guna par costs target ka
  teesra hissa rehtay hain, hisaab se tay, munafay ke liye nahi ghumaya).
- Haar ke baad usi coin flip re-entry 240 minute band, revenge
  (usi coin koi bhi simt) 120 minute band, ek coin par 7 din mein
  3 haar hon to 24 ghantay band.
Sirf paper/shadow farzi paisa, asal order/login kabhi nahi.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
ROTATION = (15, 30, 60)
ROTATION_ANCHOR = datetime(2026, 12, 27, 13, 0, tzinfo=PKT)
MARGIN = 20.0  # purana backtest baseline, tareekhi muqabla mehfooz
LEVERAGE = 5.0
NOTIONAL = MARGIN * LEVERAGE
# Chief hukm 2027-01-01 21:44 PKT: "trade size barha do 50$ 100$ sy
# trade lo taa k profit lose clearly pata chally". Agli live paper
# entry margin 100 (50-100 range ka oopar wala sira), leverage 5x
# wohi, notional 500. Gates/stop/target nahi badlay. Khuli trade
# ka margin peeche se nahi badalta — exit trade ke apne margin/
# notional par hota hai. Daily 10->100 sleeve apni had mein.
LIVE_MARGIN = 100.0
LIVE_NOTIONAL = LIVE_MARGIN * LEVERAGE


def live_margin(config: dict | None = None) -> float:
    """Nayi live entry margin, Chief range 50-100 ke andar lazmi."""
    cfg = rcfg(config or {})
    margin = float(cfg.get("margin", LIVE_MARGIN))
    if not 50.0 <= margin <= 100.0:
        raise ValueError(
            f"live margin {margin} Chief range 50-100 se bahar hai")
    return margin
ROUND_TRIP_COST_PCT = (0.05 + 0.02) * 2  # taker+slippage dono taraf


def rcfg(config: dict) -> dict:
    cfg = config.get("reset", {})
    if cfg.get("real_orders"):
        raise ValueError("reset mein real_orders on hai — bot ruk gaya")
    return cfg


def timeframe_for_time(now: datetime, config: dict | None = None):
    """Rotation state: 13:00 PKT 15m, 14:00 30m, 15:00 1H, phir dohrao.

    Anchor se pehle None (cohort trial shuru nahi hua). Ghanta
    PKT par tay hota hai, minute jo bhi ho usi ghantay ka cohort.
    """
    cfg = rcfg(config or {})
    anchor_text = cfg.get("rotation_anchor_pkt")
    anchor = (datetime.fromisoformat(anchor_text)
              if anchor_text else ROTATION_ANCHOR)
    if now.tzinfo is None:
        now = now.replace(tzinfo=PKT)
    now = now.astimezone(PKT)
    if now < anchor:
        return None
    hours = int((now - anchor).total_seconds() // 3600)
    return ROTATION[hours % len(ROTATION)]


def rotation_schedule(start: datetime, hours: int = 6,
                      config: dict | None = None) -> list[dict]:
    """Aglay ghanton ki tartib PKT waqt ke saath, report ke liye."""
    out = []
    base = start.astimezone(PKT).replace(minute=0, second=0,
                                          microsecond=0)
    for h in range(hours):
        at = base + timedelta(hours=h)
        tf = timeframe_for_time(at, config)
        out.append({"at_pkt": at.strftime("%Y-%m-%d %H:%M PKT"),
                    "timeframe_minutes": tf,
                    "label": f"{tf}m" if tf else "trial shuru nahi"})
    return out


def scalp_entries_enabled(config: dict) -> bool:
    """5m scalp entry band hai jab tak reset config ijazat na de."""
    return bool(rcfg(config).get("scalp_entries_enabled", False))


# ------------------------------------------------------------------
# Post-mortem checklist: har haar ka sabak qaida banta hai
# ------------------------------------------------------------------

def _parse_time(text):
    try:
        dt = datetime.fromisoformat(str(text))
    except (TypeError, ValueError):
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=PKT)


def postmortem_rules(closed_trades: list[dict],
                     config: dict | None = None) -> list[dict]:
    """Band trades se checklist qaiday: wajah, ginti, net asar, amal."""
    from .learning import LESSON_LABELS, primary_lesson
    buckets: dict[str, dict] = {}
    for t in closed_trades:
        if float(t.get("pnl", 0)) >= 0:
            continue
        key = primary_lesson(t, config or {})
        b = buckets.setdefault(key, {"lesson": key,
                                     "label": LESSON_LABELS.get(key, key),
                                     "closed": 0, "net_pnl": 0.0})
        b["closed"] += 1
        b["net_pnl"] = round(b["net_pnl"] + float(t["pnl"]), 6)
    amal = {
        "kamzor_momentum": "momentum <0.30 entry block",
        "late_entry": "anti-chase: EMA20 se 1 ATR se door entry block",
        "stop_qareeb": "stop 1.5 ATR, qareeb stop block",
        "fees": "cost cap target >=3 guna round-trip cost, leverage 5x",
        "trend_against": "EMA50/200 trend ke against entry block",
        "target_door": "target 2R, max-hold 24 ghantay pehle",
        "coin_quality": "volume >=3 tasdeeq lazmi",
        "liquidation": "leverage 5x, liquidation door",
    }
    rules = []
    for b in sorted(buckets.values(), key=lambda x: x["net_pnl"]):
        rules.append({**b, "amal": amal.get(
            b["lesson"], "usi coin cooldown + checklist jaanch")})
    rules.append({"lesson": "flip_reentry", "closed": 0, "net_pnl": 0.0,
                  "label": "haar ke foran baad simt ulta re-entry",
                  "amal": "usi coin flip 240 minute band, revenge "
                          "120 minute band"})
    return rules


def entry_checklist(signal: dict, closed_trades: list[dict],
                    config: dict, now: datetime | None = None) -> dict:
    """Entry se pehle lazmi checklist. Block wajah saaf, andaza nahi.

    closed_trades normalized shakal mein (learning.normalize_trades)
    ya raw ledger trades — symbol/direction/pnl/exit_at chahiye.
    """
    cfg = rcfg(config)
    now = now or datetime.now(PKT)
    if now.tzinfo is None:
        now = now.replace(tzinfo=PKT)
    blocks = []
    strategy = str(signal.get("strategy", "scalp_5m"))
    if strategy in ("scalp_5m", "scalp") and not scalp_entries_enabled(config):
        blocks.append("5m scalp entry band hai (reset) — sirf "
                      "observation/log, nayi trade nahi")
    vol = signal.get("volume_ratio_5m", signal.get("volume_ratio"))
    if vol is not None and float(vol) < float(
            cfg.get("min_volume_ratio", 3.0)):
        blocks.append(f"volume ratio {float(vol):.2f} < 3 — "
                      "tasdeeq kamzor, entry block")
    mom = signal.get("momentum_5m_pct", signal.get("momentum_pct"))
    if mom is not None and abs(float(mom)) < float(
            cfg.get("weak_momentum_pct", 0.30)):
        blocks.append(f"kamzor momentum {float(mom):+.2f}% — "
                      "seekha sabak, entry block")
    target_pct = signal.get("target_distance_pct")
    if target_pct is None and signal.get("price") and signal.get("target"):
        sign = 1.0 if signal.get("direction", "long") == "long" else -1.0
        target_pct = sign * (float(signal["target"])
                             - float(signal["price"])) \
            / float(signal["price"]) * 100.0
    cost_mult = float(cfg.get("cost_cap_multiple", 3.0))
    if target_pct is not None and float(target_pct) < \
            ROUND_TRIP_COST_PCT * cost_mult:
        blocks.append(f"cost cap: target {float(target_pct):.3f}% < "
                      f"{cost_mult:g} guna round-trip cost "
                      f"{ROUND_TRIP_COST_PCT * cost_mult:.3f}% — block")
    symbol = signal.get("symbol")
    direction = str(signal.get("direction", "long")).lower()
    flip_minutes = float(cfg.get("flip_cooldown_minutes", 240))
    revenge_minutes = float(cfg.get("revenge_cooldown_minutes", 120))
    recent_losses = []
    for t in closed_trades:
        if t.get("symbol") != symbol or float(t.get("pnl", 0)) >= 0:
            continue
        exit_at = _parse_time(t.get("exit_at") or t.get("opened_at"))
        if exit_at is None:
            continue
        age_min = (now - exit_at).total_seconds() / 60.0
        if age_min < 0:
            continue
        recent_losses.append((age_min, t))
        t_dir = str(t.get("direction", "long")).lower()
        if t_dir != direction and age_min < flip_minutes:
            blocks.append(
                f"flip re-entry block: {symbol} {t_dir} haar ke "
                f"{age_min:.0f} minute baad {direction} entry mana "
                f"({flip_minutes:.0f} minute cooldown)")
        elif age_min < revenge_minutes:
            blocks.append(
                f"revenge block: {symbol} haar ke {age_min:.0f} "
                f"minute baad entry mana "
                f"({revenge_minutes:.0f} minute cooldown)")
    week_losses = [1 for age, _ in recent_losses if age <= 7 * 24 * 60]
    if len(week_losses) >= int(cfg.get("coin_loss_block_count", 3)):
        latest_age = min(age for age, _ in recent_losses)
        if latest_age < float(cfg.get("coin_loss_block_hours", 24)) * 60:
            blocks.append(
                f"{symbol} par 7 din mein {len(week_losses)} haar — "
                "coin 24 ghantay band")
    # Trader library sabak checklist (Chief hukm 2026-12-27 13:21
    # PKT): har entry par kaun se trader qaiday pass/fail log hon,
    # hard fail entry block kare.
    from .trader_library import evaluate_trader_checklist
    library = evaluate_trader_checklist(signal, closed_trades,
                                        config, now=now)
    for fail in library["hard_fails"]:
        blocks.append(f"trader-library: {fail}")
    return {"allowed": not blocks, "blocks": blocks,
            "strategy": strategy,
            "trader_library": library,
            "timeframe_minutes": signal.get("timeframe_minutes")}


# ------------------------------------------------------------------
# Nayi strategy backtest (15m/30m/1H, ek saal, walk-forward)
# ------------------------------------------------------------------

def _costs(holding_minutes: float, notional: float = NOTIONAL) -> float:
    fees = notional * 0.05 / 100.0 * 2
    slippage = notional * 0.02 / 100.0 * 2
    funding = notional * 0.01 / 100.0 * holding_minutes / 480.0
    return fees + slippage + funding


def _indicators(candles: list[dict]):
    """Har candle par EMA20/50/200, RSI14, ATR14, volume ratio.

    Sirf us candle tak ka data — lookahead nahi. Wapsi list of dict
    ya None jahan indicator tayyar nahi.
    """
    out = []
    ema = {20: None, 50: None, 200: None}
    k = {p: 2.0 / (p + 1) for p in ema}
    atr = None
    trs = []
    avg_gain = avg_loss = None
    gains, losses = [], []
    prev_close = None
    volumes = deque(maxlen=20)
    for c in candles:
        close = float(c["close"])
        for p in ema:
            ema[p] = close if ema[p] is None else \
                ema[p] + k[p] * (close - ema[p])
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
            change = close - prev_close
            gain, loss = max(change, 0.0), max(-change, 0.0)
            if avg_gain is None:
                gains.append(gain)
                losses.append(loss)
                if len(gains) == 14:
                    avg_gain = sum(gains) / 14
                    avg_loss = sum(losses) / 14
            else:
                avg_gain = (avg_gain * 13 + gain) / 14
                avg_loss = (avg_loss * 13 + loss) / 14
        rsi = None
        if avg_gain is not None:
            rsi = 100.0 if avg_loss == 0 else \
                100.0 - 100.0 / (1.0 + avg_gain / avg_loss)
        vol_ratio = None
        baseline = list(volumes)
        baseline_mean = (sum(baseline) / len(baseline)
                         if baseline else None)
        if len(volumes) == 20 and sum(volumes) > 0:
            vol_ratio = float(c["volume"]) / (sum(volumes) / 20.0)
        volumes.append(float(c["volume"]))
        _sorted = sorted(baseline)
        _median = ((_sorted[9] + _sorted[10]) / 2.0
                   if len(_sorted) == 20 else None)
        out.append({"ema20": ema[20], "ema50": ema[50],
                    "ema200": ema[200], "atr": atr, "rsi": rsi,
                    "volume_ratio": vol_ratio,
                    # Rvol denominator audit (2027-01-02): sirf
                    # record, gate hisaab bilkul wohi purana.
                    "volume_current": float(c["volume"]),
                    "volume_baseline": baseline_mean,
                    "volume_baseline_window": len(baseline),
                    "volume_baseline_median": _median,
                    "volume_baseline_max": (max(baseline)
                                            if baseline else None),
                    "volume_baseline_zero": sum(
                        1 for v in baseline if v <= 0)})
        prev_close = close
    return out


# Per-gate rejection counter (Chief haan 2026-12-27): sirf
# read-only tashkhees. Har direction-check pehle fail honay walay
# gate par gina jata hai taake kul jod direction-checks ke barabar
# rahe. Entry/exit/sizing/gate hadd bilkul nahi badalti — signal
# wohi hai jo pehle tha, sirf rukawat ki ginti saath milti hai.
GATE_NAMES = ("data_not_ready", "volume", "trend", "price_vs_ema200",
              "pullback_touch", "reclaim", "anti_chase", "rsi",
              "cost_cap", "signal")
GATE_LABELS = {
    "data_not_ready": "data_tayyar_nahi",
    "volume": "volume>=3",
    "trend": "trend_ema50_200",
    "price_vs_ema200": "qeemat_ema200_taraf",
    "pullback_touch": "pullback_ema20_chhua",
    "reclaim": "ema20_reclaim",
    "anti_chase": "anti_chase_1atr",
    "rsi": "rsi_hadd",
    "cost_cap": "cost_cap",
    "signal": "signal",
}


def _signal_and_gate_counts(candles, indicators, i,
                            timeframe_minutes, config=None,
                            entry_override=None):
    """Signal + per-gate ginti, ek hi jaanch, do natijay.

    Dono simtain (long/short) parkhi jati hain taake ginti mukammal
    ho; signal pehli kamyab simt ka hi banta hai (long pehle),
    bilkul pehle jaisa.
    """
    counts = {name: 0 for name in GATE_NAMES}
    cfg = rcfg(config or {})
    if i < 210 or (entry_override is None and i + 1 >= len(candles)):
        counts["data_not_ready"] = 2
        return None, counts
    ind, prev = indicators[i], indicators[i - 1]
    if ind["atr"] is None or ind["rsi"] is None \
            or ind["volume_ratio"] is None:
        counts["data_not_ready"] = 2
        return None, counts
    if ind["volume_ratio"] < float(cfg.get("min_volume_ratio", 3.0)):
        counts["volume"] = 2
        return None, counts
    close = float(candles[i]["close"])
    prev_close = float(candles[i - 1]["close"])
    first_signal = None
    for direction, sign in (("long", 1.0), ("short", -1.0)):
        if sign * (ind["ema50"] - ind["ema200"]) <= 0:
            counts["trend"] += 1
            continue
        if sign * (close - ind["ema200"]) <= 0:
            counts["price_vs_ema200"] += 1
            continue
        # Pullback: pichli 8 candles mein EMA20 chhua
        touched = False
        for j in range(max(0, i - 8), i):
            e20 = indicators[j]["ema20"]
            if sign > 0 and float(candles[j]["low"]) <= e20 * 1.001:
                touched = True
            if sign < 0 and float(candles[j]["high"]) >= e20 * 0.999:
                touched = True
        if not touched:
            counts["pullback_touch"] += 1
            continue
        # Reclaim: pichli close EMA20 ke galat taraf, ab sahi taraf
        if sign * (prev_close - prev["ema20"]) > 0:
            counts["reclaim"] += 1
            continue
        if sign * (close - ind["ema20"]) <= 0:
            counts["reclaim"] += 1
            continue
        # Anti-chase: EMA20 se 1 ATR se zyada door nahi
        if abs(close - ind["ema20"]) > ind["atr"]:
            counts["anti_chase"] += 1
            continue
        rsi = ind["rsi"]
        if direction == "long" and not (40.0 <= rsi <= 70.0):
            counts["rsi"] += 1
            continue
        if direction == "short" and not (30.0 <= rsi <= 60.0):
            counts["rsi"] += 1
            continue
        entry = float(entry_override if entry_override is not None
                      else candles[i + 1]["open"])
        stop_dist = float(cfg.get("stop_atr_multiplier", 1.5)) * ind["atr"]
        stop = entry - sign * stop_dist
        target = entry + sign * stop_dist * float(
            cfg.get("target_rr", 2.0))
        stop_pct = stop_dist / entry * 100.0
        target_pct = stop_pct * float(cfg.get("target_rr", 2.0))
        if target_pct < ROUND_TRIP_COST_PCT * float(
                cfg.get("cost_cap_multiple", 3.0)):
            counts["cost_cap"] += 1
            continue
        counts["signal"] += 1
        if first_signal is None:
            first_signal = {
                "symbol": candles[i].get("symbol"),
                "strategy": f"cohort_{timeframe_minutes}m",
                "timeframe_minutes": timeframe_minutes,
                "direction": direction, "price": entry,
                "entry": entry, "stop": stop, "target": target,
                "stop_distance_pct": round(stop_pct, 4),
                "target_distance_pct": round(target_pct, 4),
                "volume_ratio": round(ind["volume_ratio"], 3),
                "ema20": round(ind["ema20"], 8),
                "ema50": round(ind["ema50"], 8),
                "ema200": round(ind["ema200"], 8),
                "atr": round(ind["atr"], 8),
                "rsi": round(rsi, 2),
                "signal_index": i,
                "candle_open_time_ms": candles[i].get("open_time_ms")}
    return first_signal, counts


def signal_at(candles: list[dict], indicators: list[dict], i: int,
              timeframe_minutes: int,
              config: dict | None = None,
              entry_override: float | None = None) -> dict | None:
    """Band candle i par signal hai ya nahi — pehle se tay qaiday."""
    signal, _counts = _signal_and_gate_counts(
        candles, indicators, i, timeframe_minutes, config,
        entry_override)
    return signal


def gate_rejection_counts(candles: list[dict],
                          indicators: list[dict], i: int,
                          timeframe_minutes: int,
                          config: dict | None = None,
                          entry_override: float | None = None) -> dict:
    """Sirf tashkhees: har simt kis gate par ruki, exact ginti.

    Kul jod hamesha 2 (long+short direction-check) hota hai.
    Koi qaida, hadd ya signal nahi badalta.
    """
    _signal, counts = _signal_and_gate_counts(
        candles, indicators, i, timeframe_minutes, config,
        entry_override)
    return counts


def candidate_diagnostics(candles, indicators, i,
                          timeframe_minutes, config=None,
                          entry_override=None) -> list[dict]:
    """Sirf tashkhees: har simt ke TAMAM fail gate alag alag.

    Near-miss / nearest-candidate diary ke liye hai (Chief
    2027-01-02). Signal wala asal raasta (_signal_and_gate_counts)
    bilkul nahi badalta; ye wohi shartein dohra kar sirf ye batata
    hai ke candidate kin kin gate se ruka aur kitna door tha.
    Volume gate simt se pehle lagta hai, is liye volume fail ho to
    baqi gate bhi parkhay jatay hain taake "sirf ek gate se ruka"
    sach mein ek hi ho.
    """
    cfg = rcfg(config or {})
    out = []
    if i < 210 or (entry_override is None and i + 1 >= len(candles)):
        return [{"direction": d, "failed_gates": ["data_not_ready"],
                 "volume_ratio": None, "rsi": None}
                for d in ("long", "short")]
    ind, prev = indicators[i], indicators[i - 1]
    if ind["atr"] is None or ind["rsi"] is None \
            or ind["volume_ratio"] is None:
        return [{"direction": d, "failed_gates": ["data_not_ready"],
                 "volume_ratio": ind.get("volume_ratio"),
                 "rsi": ind.get("rsi")} for d in ("long", "short")]
    close = float(candles[i]["close"])
    prev_close = float(candles[i - 1]["close"])
    entry = float(entry_override if entry_override is not None
                  else candles[i + 1]["open"])
    vol_min = float(cfg.get("min_volume_ratio", 3.0))
    stop_dist = float(cfg.get("stop_atr_multiplier", 1.5)) * ind["atr"]
    target_pct = stop_dist / entry * 100.0 * float(
        cfg.get("target_rr", 2.0))
    cost_need = ROUND_TRIP_COST_PCT * float(
        cfg.get("cost_cap_multiple", 3.0))
    for direction, sign in (("long", 1.0), ("short", -1.0)):
        failed = []
        if ind["volume_ratio"] < vol_min:
            failed.append("volume")
        if sign * (ind["ema50"] - ind["ema200"]) <= 0:
            failed.append("trend")
        if sign * (close - ind["ema200"]) <= 0:
            failed.append("price_vs_ema200")
        touched = False
        for j in range(max(0, i - 8), i):
            e20 = indicators[j]["ema20"]
            if sign > 0 and float(candles[j]["low"]) <= e20 * 1.001:
                touched = True
            if sign < 0 and float(candles[j]["high"]) >= e20 * 0.999:
                touched = True
        if not touched:
            failed.append("pullback_touch")
        if sign * (prev_close - prev["ema20"]) > 0 or \
                sign * (close - ind["ema20"]) <= 0:
            failed.append("reclaim")
        if abs(close - ind["ema20"]) > ind["atr"]:
            failed.append("anti_chase")
        rsi = ind["rsi"]
        if direction == "long" and not (40.0 <= rsi <= 70.0):
            failed.append("rsi")
        if direction == "short" and not (30.0 <= rsi <= 60.0):
            failed.append("rsi")
        if target_pct < cost_need:
            failed.append("cost_cap")
        out.append({
            "direction": direction,
            "failed_gates": failed,
            "failed_labels": [GATE_LABELS[g] for g in failed],
            "volume_ratio": round(ind["volume_ratio"], 3),
            "volume_current": ind.get("volume_current"),
            "volume_baseline": ind.get("volume_baseline"),
            "volume_baseline_window": ind.get(
                "volume_baseline_window"),
            "volume_baseline_median": ind.get(
                "volume_baseline_median"),
            "volume_hadd": vol_min,
            "volume_faasa": round(vol_min - ind["volume_ratio"], 3),
            "rsi": round(rsi, 2),
            "entry": entry,
            "stop": entry - sign * stop_dist,
            "target": entry + sign * stop_dist * float(
                cfg.get("target_rr", 2.0)),
            "stop_distance_pct": round(stop_dist / entry * 100.0, 4),
            "timeframe_minutes": timeframe_minutes,
        })
    return out


def merge_gate_counts(total: dict, counts: dict) -> dict:
    for name in GATE_NAMES:
        total[name] = total.get(name, 0) + counts.get(name, 0)
    return total


def gate_rejection_line(timeframe_minutes: int, coins: int,
                        data_fail: int, counts: dict) -> str:
    """Ek summary line: kis gate par kitni direction-check ruki."""
    checks = sum(counts.get(name, 0) for name in GATE_NAMES)
    parts = " ".join(
        f"{GATE_LABELS[name]}={counts.get(name, 0)}"
        for name in GATE_NAMES)
    return (f"Gate diagnostic {timeframe_minutes}m (sirf tashkhees, "
            f"qaida nahi badla): coin {coins} data_fail {data_fail} "
            f"direction_check {checks} | {parts}")


def backtest_cohort(candles: list[dict], timeframe_minutes: int,
                    config: dict | None = None) -> dict:
    """Ek coin, ek timeframe, ek saal. Overlap nahi, cooldown lazmi."""
    cfg = rcfg(config or {})
    indicators = _indicators(candles)
    max_hold = int(24 * 60 / timeframe_minutes)
    flip_candles = int(float(cfg.get("flip_cooldown_minutes", 240))
                       / timeframe_minutes)
    revenge_candles = int(float(cfg.get("revenge_cooldown_minutes", 120))
                          / timeframe_minutes)
    trades = []
    signals = 0
    last_loss = None  # (exit_index, direction)
    i = 210
    n = len(candles)
    while i < n - 1:
        sig = signal_at(candles, indicators, i, timeframe_minutes, config)
        if sig is None:
            i += 1
            continue
        signals += 1
        if last_loss is not None:
            age = i - last_loss[0]
            if sig["direction"] != last_loss[1] and age < flip_candles:
                i += 1
                continue
            if age < revenge_candles:
                i += 1
                continue
        sign = 1.0 if sig["direction"] == "long" else -1.0
        entry, stop, target = sig["entry"], sig["stop"], sig["target"]
        liq_dist_pct = 100.0 / LEVERAGE - 0.5
        liq_price = entry * (1.0 - sign * liq_dist_pct / 100.0)
        exit_price = exit_reason = None
        exit_idx = min(i + max_hold, n - 1)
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
            "symbol": sig["symbol"],
            "timeframe_minutes": timeframe_minutes,
            "direction": sig["direction"], "entry": entry,
            "exit": exit_price, "exit_reason": exit_reason,
            "pnl": round(pnl, 6), "gross_pnl": round(gross, 6),
            "costs": round(costs, 6),
            "volume_ratio": sig["volume_ratio"],
            "opened_at_ms": candles[i + 1].get("open_time_ms"),
            "exit_at_ms": candles[exit_idx].get("open_time_ms"),
            "holding_minutes": holding,
            "outcome": "win" if pnl > 0 else
                       "lose" if pnl < 0 else "breakeven"})
        if pnl < 0:
            last_loss = (exit_idx, sig["direction"])
        i = exit_idx + 1
    return {"trades": trades, "signals": signals, "candles": n,
            "timeframe_minutes": timeframe_minutes}


def summarize_cohort(trades: list[dict]) -> dict:
    closed = len(trades)
    win = sum(t["outcome"] == "win" for t in trades)
    lose = sum(t["outcome"] == "lose" for t in trades)

    def pf(key):
        gw = sum(t[key] for t in trades if t[key] > 0)
        gl = -sum(t[key] for t in trades if t[key] < 0)
        return round(gw / gl, 3) if gl > 0 else None

    equity = peak = dd = 0.0
    for t in sorted(trades, key=lambda x: x.get("exit_at_ms") or 0):
        equity += t["pnl"]
        peak = max(peak, equity)
        dd = max(dd, peak - equity)
    net = round(sum(t["pnl"] for t in trades), 4)
    return {"closed": closed, "win": win, "lose": lose,
            "breakeven": closed - win - lose,
            "liquidation": sum(t["exit_reason"] == "liquidation"
                               for t in trades),
            "win_rate_pct": round(win / closed * 100, 1) if closed else 0.0,
            "net_pnl": net,
            "gross_pnl": round(sum(t["gross_pnl"] for t in trades), 4),
            "costs": round(sum(t["costs"] for t in trades), 4),
            "expectancy": round(net / closed, 4) if closed else 0.0,
            "gross_profit_factor": pf("gross_pnl"),
            "net_profit_factor": pf("pnl"),
            "max_drawdown_usdt": round(dd, 4),
            "long_closed": sum(t["direction"] == "long" for t in trades),
            "short_closed": sum(t["direction"] == "short" for t in trades)}


def backtest_gate(oos: dict, full: dict,
                  config: dict | None = None) -> dict:
    """Gemini gate: OOS Gross PF>=1.25, Net PF>=1.15, sample kaafi."""
    cfg = rcfg(config or {})
    min_oos = int(cfg.get("gate_min_oos_trades", 30))
    reasons = []
    if oos["closed"] < min_oos:
        reasons.append(f"OOS band {oos['closed']} < {min_oos} — "
                       "sample na-kaafi")
    if (oos["gross_profit_factor"] or 0) < float(
            cfg.get("gate_gross_pf", 1.25)):
        reasons.append(f"OOS Gross PF {oos['gross_profit_factor']} "
                       "< 1.25")
    if (oos["net_profit_factor"] or 0) < float(
            cfg.get("gate_net_pf", 1.15)):
        reasons.append(f"OOS Net PF {oos['net_profit_factor']} < 1.15")
    if full["expectancy"] <= 0:
        reasons.append(f"kul expectancy {full['expectancy']} manfi/sifar")
    return {"passed": not reasons, "reasons": reasons}


def aggregate(candles: list[dict], factor: int) -> list[dict]:
    """15m candles se 30m/1H — sirf mukammal bucket."""
    if factor <= 1:
        return list(candles)
    out = []
    bucket_ms = factor * 15 * 60_000
    s = 0
    while s < len(candles):
        first_ms = candles[s].get("open_time_ms") or 0
        if first_ms % bucket_ms != 0:
            s += 1
            continue
        group = candles[s:s + factor]
        if len(group) < factor:
            break
        # Bucket mukammal aur musalsal ho
        if any((group[k].get("open_time_ms") or 0)
               != first_ms + k * 15 * 60_000 for k in range(factor)):
            s += 1
            continue
        s += factor
        out.append({"symbol": group[0].get("symbol"),
                    "open_time_ms": first_ms,
                    "open": group[0]["open"],
                    "high": max(float(c["high"]) for c in group),
                    "low": min(float(c["low"]) for c in group),
                    "close": group[-1]["close"],
                    "volume": sum(float(c["volume"]) for c in group)})
    return out


def fetch_binance_15m(symbol: str, days: int = 365,
                      opener=None) -> list[dict]:
    """Binance mirror public 15m klines, bina key, pagination."""
    end_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    start_ms = end_ms - days * 24 * 3600 * 1000
    candles = []
    cursor = start_ms
    while cursor < end_ms:
        url = ("https://data-api.binance.vision/api/v3/klines"
               f"?symbol={symbol}&interval=15m&limit=1000"
               f"&startTime={cursor}&endTime={end_ms}")
        request = urllib.request.Request(
            url, headers={"User-Agent": "paper-trade-bot (paper only)"})
        for attempt in range(3):
            try:
                with (opener or urllib.request.urlopen)(
                        request, timeout=30) as r:
                    payload = json.loads(r.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                if exc.code in (418, 429) and attempt < 2:
                    time.sleep(20 * (attempt + 1))
                    continue
                raise
        time.sleep(0.3)
        if not payload:
            break
        for row in payload:
            # Sirf band candle: close time guzar chuka ho
            if int(row[6]) > end_ms:
                continue
            candles.append({"symbol": symbol,
                            "open_time_ms": int(row[0]),
                            "open": float(row[1]), "high": float(row[2]),
                            "low": float(row[3]), "close": float(row[4]),
                            "volume": float(row[5])})
        cursor = int(payload[-1][0]) + 15 * 60_000
        if len(payload) < 1000:
            break
    seen = {}
    for c in candles:
        seen[c["open_time_ms"]] = c
    return [seen[k] for k in sorted(seen)]


# ------------------------------------------------------------------
# Cohort ledger: teeno timeframe alag ginti
# ------------------------------------------------------------------

def new_cohorts(config: dict | None = None) -> dict:
    return {"paper_only": True, "shadow_only": True,
            "warning": "15m/30m/1H cohort SHADOW hai: sirf farzi "
                       "paisa, asal order/login kabhi nahi.",
            "rotation_anchor_pkt": ROTATION_ANCHOR.isoformat(),
            "cohorts": {f"{tf}m": {"timeframe_minutes": tf,
                                   "open_trade": None,
                                   "closed_trades": [],
                                   "signal_log": []}
                        for tf in ROTATION}}


def load_cohorts(path: str | Path, config: dict | None = None) -> dict:
    path = Path(path)
    if not path.exists():
        return new_cohorts(config)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("shadow_only"):
        raise ValueError("cohort ledger shadow_only nahi — ruk gaya")
    for tf in ROTATION:
        data["cohorts"].setdefault(
            f"{tf}m", {"timeframe_minutes": tf, "open_trade": None,
                       "closed_trades": [], "signal_log": []})
    return data


def save_cohorts(path: str | Path, data: dict) -> None:
    """Atomic write: tmp file, fsync, phir replace.

    Beech mein crash/power jaye to purani file mehfooz rehti hai,
    aadhi likhi file kabhi asal ledger nahi banti. Tmp naam mein
    pid hai taake parallel run ek doosray ki tmp na kuchlay.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    payload = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(payload)
        fh.flush()
        os.fsync(fh.fileno())
    tmp.replace(path)
    try:
        dir_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass  # kuch filesystem par dir fsync nahi hota, replace atomic hai


def cohort_stats(cohorts: dict) -> dict:
    out = {}
    for key, cohort in sorted(cohorts["cohorts"].items()):
        s = summarize_cohort(cohort["closed_trades"])
        s["open_trade"] = (cohort["open_trade"]["symbol"]
                           if cohort.get("open_trade") else None)
        out[key] = s
    return out


def cohort_line(cohorts: dict) -> str:
    parts = []
    for key, s in cohort_stats(cohorts).items():
        parts.append(f"{key} cohort: band {s['closed']} win {s['win']} "
                     f"lose {s['lose']} gross {s['gross_pnl']:+.4f} "
                     f"costs {s['costs']:.4f} net {s['net_pnl']:+.4f} "
                     f"khuli {s['open_trade']}")
    return " | ".join(parts)


def open_cohort_trade(cohorts: dict, signal: dict,
                      closed_trades: list[dict], config: dict,
                      now: datetime | None = None) -> dict | None:
    """Cohort trade kholo — checklist, hadd, ek khuli per cohort."""
    cfg = rcfg(config)
    now = now or datetime.now(PKT)
    tf = int(signal["timeframe_minutes"])
    cohort = cohorts["cohorts"][f"{tf}m"]
    check = entry_checklist(signal, closed_trades, config, now=now)
    reasons = list(check["blocks"])
    if cohort.get("open_trade"):
        reasons.append(f"{tf}m cohort mein pehle se khuli trade hai")
    day = now.strftime("%Y-%m-%d")
    today = [t for t in cohort["closed_trades"]
             if str(t.get("exit_at", ""))[:10] == day]
    if len(today) >= int(cfg.get("cohort_max_trades_per_day", 3)):
        reasons.append(f"{tf}m cohort rozana trade hadd poori")
    day_loss = -sum(float(t["pnl"]) for t in today if float(t["pnl"]) < 0)
    if day_loss >= float(cfg.get("cohort_daily_loss_limit", 20.0)):
        reasons.append(f"{tf}m cohort rozana nuqsan hadd poori")
    cohort.setdefault("signal_log", []).append({
        "at": now.isoformat(), "symbol": signal["symbol"],
        "direction": signal["direction"], "timeframe_minutes": tf,
        "opened": not reasons, "reasons": reasons,
        "trader_library": check.get("trader_library")})
    if reasons:
        return None
    sign = 1.0 if signal["direction"] == "long" else -1.0
    entry = float(signal["entry"])
    liq = entry * (1.0 - sign * (100.0 / LEVERAGE - 0.5) / 100.0)
    trade = {"symbol": signal["symbol"], "direction": signal["direction"],
             "strategy": signal["strategy"], "timeframe_minutes": tf,
             "timeframe_label": f"{tf}m", "leverage": LEVERAGE,
             "entry": entry, "stop": float(signal["stop"]),
             "target": float(signal["target"]),
             "liquidation_price": liq, "margin": live_margin(config),
             "notional": live_margin(config) * LEVERAGE,
             "size_basis": "chief_2027-01-01_margin_50_100",
             "opened_at": now.isoformat(),
             "entry_candle_open_time_ms": signal.get(
                 "candle_open_time_ms"),
             "entry_price_basis": signal.get("entry_price_basis",
                                             "live_ticker"),
             "entry_price_source": signal.get("entry_price_source"),
             "entry_price_at_pkt": signal.get("entry_price_at_pkt"),
             "order_book_depth": signal.get("order_book_depth"),
             "latency_capture": signal.get("latency_capture"),
             "signal": {k: signal.get(k) for k in (
                 "volume_ratio", "rsi", "stop_distance_pct",
                 "target_distance_pct")},
             "trader_library": check.get("trader_library"),
             "shadow_only": True}
    cohort["open_trade"] = trade
    return trade


def check_cohort_exit(cohorts: dict, timeframe_minutes: int,
                      candles: list[dict],
                      now: datetime | None = None) -> dict | None:
    """Khuli cohort trade exit — max-hold 24h pehle, horizon bounded.

    candles usi timeframe ki band candles (dict shakal).
    """
    now = now or datetime.now(PKT)
    cohort = cohorts["cohorts"][f"{timeframe_minutes}m"]
    trade = cohort.get("open_trade")
    if not trade:
        return None
    opened = _parse_time(trade["opened_at"])
    deadline = opened + timedelta(hours=24)
    sign = 1.0 if trade["direction"] == "long" else -1.0
    entry_ms = trade.get("entry_candle_open_time_ms") or 0
    tf_ms = timeframe_minutes * 60_000
    in_horizon = sorted(
        [c for c in candles
         if (c.get("open_time_ms") or 0) > entry_ms
         and (c.get("open_time_ms") or 0) + tf_ms
         <= int(deadline.timestamp() * 1000)],
        key=lambda c: c["open_time_ms"])
    exit_price = exit_reason = None
    exit_at = now
    for c in in_horizon:
        o, h, l = float(c["open"]), float(c["high"]), float(c["low"])
        if sign * (o - trade["liquidation_price"]) <= 0:
            exit_price, exit_reason = trade["liquidation_price"], \
                "liquidation"
        elif (l <= trade["stop"] if sign > 0 else h >= trade["stop"]):
            exit_price, exit_reason = trade["stop"], "stop"
        elif (h >= trade["target"] if sign > 0
              else l <= trade["target"]):
            exit_price, exit_reason = trade["target"], "target"
        if exit_reason:
            exit_at = datetime.fromtimestamp(
                (c["open_time_ms"] + tf_ms) / 1000, tz=PKT)
            break
    if exit_reason is None:
        if now < deadline:
            return None
        if not in_horizon:
            trade["data_gap"] = True
            trade["data_gap_reason"] = "max-hold guzra, in-horizon " \
                                       "band candle nahi"
            return None
        exit_price = float(in_horizon[-1]["close"])
        exit_reason = "time_stop"
        exit_at = deadline
    holding = max(0.0, (exit_at - opened).total_seconds() / 60.0)
    costs = _costs(holding, float(trade.get("notional", NOTIONAL)))
    if exit_reason == "liquidation":
        pnl = -float(trade.get("margin", MARGIN))
        gross = pnl + costs
    else:
        gross = sign * float(trade.get("notional", NOTIONAL)) * (exit_price / trade["entry"] - 1.0)
        pnl = max(gross - costs, -float(trade.get("margin", MARGIN)))
    closed = {**trade, "exit": exit_price, "exit_reason": exit_reason,
              "outcome": "win" if pnl > 0 else
                         "lose" if pnl < 0 else "breakeven",
              "pnl": round(pnl, 6), "gross_pnl": round(gross, 6),
              "costs": round(costs, 6),
              "holding_minutes": round(holding, 2),
              "exit_at": exit_at.isoformat()}
    cohort["closed_trades"].append(closed)
    cohort["open_trade"] = None
    return closed


# ------------------------------------------------------------------
# Profit focus: jo cohort munafa de aagay, jo haar de ruk jaye
# Chief hukm 2026-12-27 12:12 PKT.
# ------------------------------------------------------------------

def profit_gate(closed_trades: list[dict], config: dict | None = None,
                label: str = "cohort") -> dict:
    """Sample kaafi ho aur net manfi ho to cohort band.

    Chhota sample sirf note hai — ek haar par band karna seekhna
    nahi, ghabrahat hai. Default min sample 10 band trades.
    """
    cfg = rcfg(config or {})
    min_sample = int(cfg.get("profit_gate_min_trades", 10))
    s = summarize_cohort(closed_trades)
    if s["closed"] < min_sample:
        return {"allowed": True, "stats": s,
                "reason": f"{label}: band {s['closed']} < {min_sample} "
                          "— sample chhota, trial jaari"}
    if s["net_pnl"] <= 0:
        return {"allowed": False, "stats": s,
                "reason": f"{label} BAND: band {s['closed']} win "
                          f"{s['win']} lose {s['lose']} net "
                          f"{s['net_pnl']:+.4f} — haar wala cohort "
                          "aagay nahi chalega"}
    return {"allowed": True, "stats": s,
            "reason": f"{label}: net {s['net_pnl']:+.4f} munafa — "
                      "aagay chalega"}


# ------------------------------------------------------------------
# Daily target cohort: din 10 farzi, target 100 par out
# Chief maqsad 2026-12-27 12:10 PKT. Sach saaf: roz 10x ka matlab
# har din balance 10 guna — leverage 20x par bhi ek stop balance
# ka takreeban 15% khata hai aur costs har trade notional ka
# 0.14% hain. Target takreeban 9-10 saaf jeeton ki lari maangta
# hai baghair bari haar ke; aksar din target nahi milega. Ye
# paper parakh hai, waada nahi. Asal paisa kabhi nahi.
# ------------------------------------------------------------------

DAILY_START = 10.0
DAILY_TARGET = 100.0
DAILY_LOSS_FLOOR = 5.0
DAILY_LEVERAGE = 20.0


def _new_day(day: str) -> dict:
    return {"date": day, "start_balance": DAILY_START,
            "balance": DAILY_START, "target": DAILY_TARGET,
            "status": "active", "open_trade": None,
            "closed_trades": [], "signal_log": []}


def new_daily_target() -> dict:
    return {"paper_only": True, "shadow_only": True,
            "warning": "Daily 10 se 100 SHADOW cohort: sirf farzi "
                       "paisa, asal order/login kabhi nahi. Roz "
                       "10x zamanat nahi, aksar din target nahi "
                       "milega — exact ginti hi saboot hai.",
            "days": {}}


def load_daily_target(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        return new_daily_target()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("shadow_only"):
        raise ValueError("daily target ledger shadow_only nahi — ruk gaya")
    return data


def save_daily_target(path: str | Path, data: dict,
                      now: datetime | None = None) -> None:
    # Save tartib ki kamzori theek (Chief haan 2026-12-27 14:16
    # PKT): din ka record pehle banao, phir save karo. Pehle
    # record sirf daily_line print par banta tha aur save us se
    # pehle ho jata tha, is liye disk par days {} reh jata tha.
    daily_day(data, now)
    save_cohorts(path, data)


def daily_day(data: dict, now: datetime | None = None) -> dict:
    """Aaj ka din; naya din ho to 10 farzi se fresh shuru.

    Purana din active reh gaya ho to expired darj hota hai —
    khuli trade ho to woh pehle band honay ka intezaar karegi,
    din ka hisaab gum nahi hoga.
    """
    now = now or datetime.now(PKT)
    today = now.astimezone(PKT).strftime("%Y-%m-%d")
    for day, record in data["days"].items():
        if day < today and record["status"] == "active" \
                and not record.get("open_trade"):
            record["status"] = "expired"
    if today not in data["days"]:
        data["days"][today] = _new_day(today)
    return data["days"][today]


def open_daily_trade(data: dict, signal: dict,
                     closed_trades: list[dict], config: dict,
                     now: datetime | None = None) -> dict | None:
    """Daily-target trade: margin poora balance, leverage 20x.

    Target mil gaya ya nuqsan hadd lag gayi to din out — nayi
    entry band. Checklist aur profit gate lazmi.
    """
    cfg = rcfg(config)
    now = now or datetime.now(PKT)
    day = daily_day(data, now)
    check = entry_checklist(signal, closed_trades, config, now=now)
    reasons = list(check["blocks"])
    gate = profit_gate(day["closed_trades"], config,
                       label="daily-target")
    # Daily cohort ka profit gate din ke andar nahi, kul dinon par
    # lagta hai — yahan sirf din ki haddain hain.
    if day["status"] != "active":
        reasons.append(f"din out hai ({day['status']}) — entry band")
    if day.get("open_trade"):
        reasons.append("daily-target mein pehle se khuli trade hai")
    if len(day["closed_trades"]) >= int(
            cfg.get("daily_max_trades", 12)):
        reasons.append("daily-target rozana trade hadd poori — out")
        if day["status"] == "active":
            day["status"] = "expired"
    day.setdefault("signal_log", []).append({
        "at": now.isoformat(), "symbol": signal["symbol"],
        "direction": signal["direction"],
        "timeframe_minutes": signal["timeframe_minutes"],
        "opened": not reasons, "reasons": reasons,
        "trader_library": check.get("trader_library")})
    if reasons:
        return None
    margin = float(day["balance"])
    sign = 1.0 if signal["direction"] == "long" else -1.0
    entry = float(signal["entry"])
    liq = entry * (1.0 - sign * (100.0 / DAILY_LEVERAGE - 0.5) / 100.0)
    trade = {"symbol": signal["symbol"], "direction": signal["direction"],
             "strategy": "daily_target_10_to_100",
             "timeframe_minutes": int(signal["timeframe_minutes"]),
             "timeframe_label": f"{signal['timeframe_minutes']}m",
             "leverage": DAILY_LEVERAGE, "entry": entry,
             "entry_price_basis": signal.get("entry_price_basis", "live_ticker"),
             "entry_price_source": signal.get("entry_price_source"),
             "entry_price_at_pkt": signal.get("entry_price_at_pkt"),
             "order_book_depth": signal.get("order_book_depth"),
             "stop": float(signal["stop"]),
             "target": float(signal["target"]),
             "liquidation_price": liq, "margin": margin,
             "notional": margin * DAILY_LEVERAGE,
             "opened_at": now.isoformat(),
             "entry_candle_open_time_ms": signal.get(
                 "candle_open_time_ms"),
             "signal": {k: signal.get(k) for k in (
                 "volume_ratio", "rsi", "stop_distance_pct",
                 "target_distance_pct")},
             "trader_library": check.get("trader_library"),
             "shadow_only": True}
    day["open_trade"] = trade
    return trade


def check_daily_exit(data: dict, candles: list[dict],
                     now: datetime | None = None) -> dict | None:
    """Khuli daily trade exit; band honay par target/hadd jaanch."""
    now = now or datetime.now(PKT)
    # Khuli trade jis din ki bhi ho, pehle woh band hogi
    for day in data["days"].values():
        trade = day.get("open_trade")
        if not trade:
            continue
        holder = {"cohorts": {f"{trade['timeframe_minutes']}m": day}}
        closed = check_cohort_exit(holder, trade["timeframe_minutes"],
                                   candles, now=now)
        if closed is None:
            return None
        day["balance"] = round(float(day["balance"])
                                + float(closed["pnl"]), 6)
        if day["balance"] >= DAILY_TARGET:
            day["status"] = "target_hit"
        elif day["balance"] <= DAILY_LOSS_FLOOR:
            day["status"] = "loss_out"
        closed["day_balance_after"] = day["balance"]
        closed["day_status"] = day["status"]
        return closed
    return None


def daily_stats(data: dict) -> dict:
    days = list(data["days"].values())
    closed = [t for d in days for t in d["closed_trades"]]
    s = summarize_cohort(closed)
    return {"days_total": len(days),
            "days_target_hit": sum(d["status"] == "target_hit"
                                   for d in days),
            "days_loss_out": sum(d["status"] == "loss_out"
                                 for d in days),
            "days_expired": sum(d["status"] == "expired" for d in days),
            "days_active": sum(d["status"] == "active" for d in days),
            **s}


def daily_line(data: dict, now: datetime | None = None) -> str:
    day = daily_day(data, now)
    s = daily_stats(data)
    return (f"Daily 10->100: aaj balance {day['balance']:.4f} "
            f"haalat {day['status']} band {len(day['closed_trades'])} | "
            f"kul din {s['days_total']} target walay "
            f"{s['days_target_hit']} nuqsan-out {s['days_loss_out']} "
            f"expired {s['days_expired']} | kul band {s['closed']} "
            f"win {s['win']} lose {s['lose']} gross "
            f"{s['gross_pnl']:+.4f} costs {s['costs']:.4f} net "
            f"{s['net_pnl']:+.4f}")


def fetch_okx_15m(symbol: str, days: int = 365,
                  opener=None, end_ms: int | None = None) -> list[dict]:
    """OKX public history-candles 15m, bina key, pagination.

    Binance mirror bulk tareekhi data par 418 rok laga de to ye
    fallback hai. Sirf confirm=1 (band) candles rakhi jati hain.
    end_ms diya jaye to window usi par freeze hota hai: start usi se
    banta hai aur end_ms ke baad band honay wali candle nahi aati.
    end_ms=None par bartao bilkul pehle jaisa (abhi ka waqt).
    """
    inst = symbol[:-4] + "-USDT" if symbol.endswith("USDT") else symbol
    if end_ms is None:
        end_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    start_ms = end_ms - days * 24 * 3600 * 1000
    candles = {}
    after = end_ms
    while after > start_ms:
        url = ("https://www.okx.com/api/v5/market/history-candles"
               f"?instId={inst}&bar=15m&limit=100&after={after}")
        request = urllib.request.Request(
            url, headers={"User-Agent": "paper-trade-bot (paper only)"})
        for attempt in range(3):
            try:
                with (opener or urllib.request.urlopen)(
                        request, timeout=30) as r:
                    payload = json.loads(r.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                if exc.code in (418, 429) and attempt < 2:
                    time.sleep(10 * (attempt + 1))
                    continue
                raise
        rows = payload.get("data") or []
        if not rows:
            break
        for row in rows:
            ts = int(row[0])
            if (ts < start_ms or ts + 15 * 60 * 1000 > end_ms
                    or str(row[8]) != "1"):
                continue
            candles[ts] = {"symbol": symbol, "open_time_ms": ts,
                           "open": float(row[1]), "high": float(row[2]),
                           "low": float(row[3]), "close": float(row[4]),
                           "volume": float(row[5])}
        oldest = min(int(r[0]) for r in rows)
        if oldest >= after:
            break
        after = oldest
        time.sleep(0.12)
    return [candles[k] for k in sorted(candles)]


def fetch_15m_history(symbol: str, days: int = 365) -> tuple[list, str]:
    """Binance pehle, rok lagay to OKX. Source saaf wapas."""
    try:
        return fetch_binance_15m(symbol, days), "binance"
    except Exception:
        return fetch_okx_15m(symbol, days), "okx"
