"""Dream engine — Regime-Adaptive Confluence Engine + RAMS (shadow).

Chief ka hadaf: 10 dollar se 100 dollar wala agent, har ghantay
multiple coins, dream strategy. Gemini Agent 1 (Neon) ka plan
"Regime-Adaptive Confluence Engine", Agent 2 ka "RAMS" aur Agent 2
profile ki 3 regime strategies (Rubber-Band, Shadow Sniper, Coiled
Spring) mila kar EK engine banaya gaya hai. ChatGPT (teesra
rehnuma) ke "Chief's Dream Strategy — Blueprint V1.0" se Market
Agreement Score weights (trend 25, momentum 20, volume 20,
structure 20, volatility 15), OBV/MACD, volume profile andaza,
RS rotation ranking aur rozana 1.5% sakht hadd mili hai.
Usool: Profit se pehle Survival, Survival ke baad Consistency.
80+ sirf high-priority observation hai, auto buy nahi. Claude
(chautha rehnuma) se "Healthy Dip" signal, band-candle-only
lookahead jaanch aur sakht risk haddain mili hain: 80% win fees
ke baad bhi nuqsan de sakta hai, asal paimana fees ke baad ausat
munafa per trade (expectancy) hai. DeepSeek (panchwan rehnuma) se
GHOST-LADDER signal (sirf ranging regime mein wick sweep), partial
exit ladder (50% 1R, 30% 2R, 20% trailing), coin tiers aur
survival/compounding nazariya mila hai: 10->100 prediction se nahi,
account kitne din zinda rehta hai yehi asal paimana hai.

SAKHT HADD: yeh SHADOW/CHALLENGE mode hai. Alag farzi 10 USDT
challenge ledger hai; live paper account (1,000 USDT, 8-point
checklist, risk 0.5%) ko yeh haath nahi lagata aur qawaid pehli
30 band trades tak nahi badaltay. Risk 2% sirf challenge shadow
hisaab mein hai, live mein nahi. Asal paisa/exchange login ka koi
rasta nahi, leverage nahi. 10x ki zamanat koi nahi — har ghantay
zabardasti trade (mahinay ~720) fees/slippage se chhota account
kha jayegi, is liye scan har ghantay, trade sirf 80+ score par.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .data import DataSet
from .indicators import (adx, atr, correlation, ema, macd, obv_series,
                         rsi, structure_uptrend, volume_profile,
                         volume_ratio, vwap)

WARNING = ("Dream challenge shadow hai: 10x zamanat nahi, win rate se "
           "zyada positive expectancy ahem hai. Asal paisa tab hi jab "
           "Chief khud kahen aur saboot ki sharaait poori hon.")


# --- Regime pehchan -------------------------------------------------

def detect_regime(dataset_1h: DataSet, config: dict) -> dict:
    """Trending / ranging / choppy — ADX + EMA slope + ATR% se."""
    dcfg = config["dream"]
    closes, highs, lows = dataset_1h.closes, dataset_1h.highs, dataset_1h.lows
    adx_info = adx(highs, lows, closes, 14)
    atr_value = atr(highs, lows, closes, 14)
    price = closes[-1] if closes else 0.0
    atr_pct = (atr_value / price * 100.0) if atr_value and price else None
    ema20_now = ema(closes, 20)
    ema20_prev = ema(closes[:-5], 20) if len(closes) > 25 else None
    slope_pct = None
    if ema20_now and ema20_prev:
        slope_pct = (ema20_now - ema20_prev) / ema20_prev * 100.0
    adx_value = adx_info["adx"] if adx_info else None
    if adx_value is not None and adx_value >= float(dcfg["adx_trending_min"]):
        regime = "trending"
    elif (adx_value is not None and adx_value < float(dcfg["adx_ranging_max"])
          and (atr_pct is None or atr_pct < float(dcfg["atr_pct_choppy_min"]))):
        regime = "ranging"
    else:
        regime = "choppy"
    return {"regime": regime, "adx": adx_value, "atr": atr_value,
            "atr_pct": atr_pct, "ema20_slope_pct": slope_pct,
            "plus_di": adx_info["plus_di"] if adx_info else None,
            "minus_di": adx_info["minus_di"] if adx_info else None}


def macro_direction(datasets_1h: dict[str, DataSet], config: dict) -> dict:
    """BTC/ETH compass: dono EMA50 se oopar hon to macro bullish."""
    detail = {}
    bullish = 0
    for symbol in config["dream"]["macro_filter"]:
        ds = datasets_1h.get(symbol)
        if ds is None or not ds.candles:
            detail[symbol] = None
            continue
        ema50 = ema(ds.closes, 50)
        above = bool(ema50 and ds.last.close > ema50)
        detail[symbol] = {"price": ds.last.close, "ema50": ema50,
                          "above_ema50": above}
        bullish += 1 if above else 0
    total = len([v for v in detail.values() if v is not None])
    return {"detail": detail, "bullish_count": bullish, "total": total,
            "macro_ok": total > 0 and bullish >= 1,
            "macro_strong": total > 0 and bullish == total,
            # Gemini Agent 2 (18:56 hourly): 1H macro bullish ko daily
            # trend se alag label karo, warna LIVE daily FAIL ke saath
            # takrao lagta hai. Yeh sirf label hai, gate nahi badalta.
            "label": ("intraday (1H EMA50) bullish, HTF daily "
                      "unconfirmed — live daily checklist alag hai")}


# --- Scoring (100 mein se, 4 layer) ---------------------------------

@dataclass
class DreamScore:
    symbol: str
    kind: str                      # core / scout / macro
    price: float
    regime: str
    total: float
    layers: dict = field(default_factory=dict)      # layer -> score
    layer_max: dict = field(default_factory=dict)   # layer -> max
    eligible: bool = False
    reasons: list = field(default_factory=list)
    entry: float = 0.0
    stop: float = 0.0
    target: float = 0.0
    risk_reward: float = 0.0
    profit_cost_multiple: float = 0.0
    friction_r: float = 0.0
    friction_breakdown: dict = field(default_factory=dict)
    shadow_capped_score: float | None = None
    cap_reasons: list = field(default_factory=list)
    atr_value: float | None = None
    volume_ratio_value: float | None = None
    relative_strength: float | None = None
    distance_in_atr: float | None = None
    signals: list = field(default_factory=list)     # regime strategies
    indicators: dict = field(default_factory=dict)  # OBV/MACD/POC waghera
    rs_rank: int | None = None
    tier: str = ""
    source: str = ""
    fetched_at: str = ""
    # Aakhri BAND 1H candle ki pehchan (open time, ms). Ek hi candle
    # par do execute scan hon to record duplicate nahi banna chahiye:
    # saboot ki ginti (signal/counterfactual/pullback) isi se dedupe
    # hoti hai, scan ke clock-hour se nahi (2026-12-24 19:56 sabak).
    candle_open_time_ms: int | None = None

    def summary(self) -> str:
        layers = " ".join(
            f"{k} {v:.0f}/{self.layer_max[k]:.0f}"
            for k, v in self.layers.items())
        state = ("80+ high-priority observation, tamam gates pass — "
                 "shadow trade ke qabil" if self.eligible else
                 "trade nahi (80+ bhi auto buy nahi)")
        sig = ", ".join(s["strategy"] for s in self.signals) or "koi nahi"
        of = self.indicators.get("order_flow_body_ratio")
        cap = (f" shadow-cap {self.shadow_capped_score:.2f}"
               if self.shadow_capped_score is not None
               and self.shadow_capped_score < self.total else "")
        fb = self.friction_breakdown or {}
        fric = (f" friction {fb.get('friction_r')}R "
                f"(fees {fb.get('fee_r')}R + slippage "
                f"{fb.get('slippage_r')}R, stop "
                f"{fb.get('stop_distance_pct')}%, spread data nahi)"
                if fb else "")
        return (f"{self.symbol} [{self.kind}/{self.tier}] score {self.total:.2f}/100{cap}{fric} "
                f"OF-body {of} "
                f"({layers}) regime {self.regime} qeemat {self.price:.4f} "
                f"vol {self.volume_ratio_value} RS {self.relative_strength} "
                f"signals: {sig} -> {state}; " + "; ".join(self.reasons))


def _layer_trend(ds1h: DataSet, ds15m: DataSet | None, weight: float,
                 regime_info: dict) -> tuple[float, list[str]]:
    closes = ds1h.closes
    price = closes[-1]
    e20, e50, e200 = ema(closes, 20), ema(closes, 50), ema(closes, 200)
    score, notes = 0.0, []
    checks = [
        (bool(e20 and e50 and e20 > e50), 0.30, "EMA20>EMA50 (1H)"),
        (bool(e50 and e200 and e50 > e200), 0.25, "EMA50>EMA200 (1H)"),
        (bool(e20 and price > e20), 0.20, "qeemat EMA20 se oopar"),
    ]
    if ds15m is not None and ds15m.candles:
        e20_15, e50_15 = ema(ds15m.closes, 20), ema(ds15m.closes, 50)
        checks.append((bool(e20_15 and e50_15 and e20_15 > e50_15),
                       0.10, "EMA20>EMA50 (15m)"))
    adx_value = regime_info.get("adx")
    if adx_value is not None and adx_value >= 25:
        checks.append((True, 0.15, f"ADX {adx_value:.0f} trending"))
    elif adx_value is not None and adx_value >= 20:
        score += weight * 0.075
        notes.append(f"ADX {adx_value:.0f} darmiyana")
    else:
        notes.append(f"ADX {adx_value} kamzor" if adx_value is not None
                     else "ADX data kam")
    for ok, frac, label in checks:
        if ok:
            score += weight * frac
        else:
            notes.append(f"{label} nahi")
    return min(score, weight), notes


def _layer_momentum(ds1h: DataSet, weight: float) -> tuple[float, list[str]]:
    """Momentum 20: VWAP, RSI(14), MACD histogram (Blueprint)."""
    closes, highs, lows, vols = ds1h.closes, ds1h.highs, ds1h.lows, ds1h.volumes
    price = closes[-1]
    score, notes = 0.0, []
    vwap_value = vwap(highs, lows, closes, vols, 24)
    if vwap_value and price > vwap_value:
        score += weight * 0.35
    else:
        notes.append("qeemat VWAP se neechay")
    rsi_value = rsi(closes, 14)
    if rsi_value is not None and 50 <= rsi_value <= 70:
        score += weight * 0.35
    elif rsi_value is not None and 45 <= rsi_value < 50:
        score += weight * 0.175
        notes.append(f"RSI {rsi_value:.0f} ubhar raha hai")
    else:
        notes.append(f"RSI {rsi_value} zone se bahar" if rsi_value is not None
                     else "RSI data kam")
    macd_info = macd(closes, 12, 26, 9)
    if macd_info is None:
        notes.append("MACD data kam")
    elif macd_info["histogram"] > 0 and macd_info["histogram"] >= macd_info["prev_histogram"]:
        score += weight * 0.30
    elif macd_info["histogram"] > 0:
        score += weight * 0.15
        notes.append("MACD histogram musbat lekin kam ho raha hai")
    else:
        notes.append("MACD histogram manfi")
    return min(score, weight), notes


def _layer_volume(ds1h: DataSet, weight: float, config: dict,
                  kind: str) -> tuple[float, float | None, list[str]]:
    """Volume 20: relative volume spike, OBV simt, volume delta andaza."""
    ratio = volume_ratio(ds1h.volumes, 20)
    notes = []
    if ratio is None:
        return 0.0, None, ["volume data kam"]
    spike = float(config["dream"]["volume_spike_min"])
    if ratio >= spike:
        score = weight * 0.55
    elif ratio >= 1.2:
        score = weight * 0.35
        notes.append(f"volume {ratio:.2f} guna, spike {spike} se kam")
    elif ratio >= 1.0:
        score = weight * 0.20
        notes.append(f"volume {ratio:.2f} guna aam")
    else:
        score = weight * 0.05
        notes.append(f"volume {ratio:.2f} guna kam")
    # OBV: aakhri OBV apni 20-candle ausat se oopar aur barh raha ho
    obv_values = obv_series(ds1h.closes, ds1h.volumes)
    if len(obv_values) >= 21:
        obv_avg = sum(obv_values[-21:-1]) / 20.0
        if obv_values[-1] > obv_avg and obv_values[-1] >= obv_values[-2]:
            score += weight * 0.30
        elif obv_values[-1] > obv_avg:
            score += weight * 0.15
            notes.append("OBV ausat se oopar lekin aakhri candle manfi")
        else:
            notes.append("OBV apni ausat se neechay")
    else:
        notes.append("OBV data kam")
    # Volume delta andaza: candle green ho to volume ka zyada hissa
    # khareed samjha jata hai (asal buy/sell data public nahi milta).
    last = ds1h.last
    if last is not None and last.close >= last.open:
        score += weight * 0.15
    else:
        notes.append("aakhri candle red, volume delta manfi andaza")
    if kind == "scout" and ratio < float(config["dream"]["scout_volume_min"]):
        notes.append("scout shart: volume 2 guna se kam, eligible nahi")
    return min(score, weight), ratio, notes


def _layer_structure(ds1h: DataSet, weight: float,
                     rs: float | None) -> tuple[float, list[str], dict]:
    """Structure 20: 24h zone, HH/HL structure, volume profile POC
    andaza, aur BTC ke muqablay relative strength (Blueprint)."""
    closes, highs, lows, vols = ds1h.closes, ds1h.highs, ds1h.lows, ds1h.volumes
    price = closes[-1]
    score, notes = 0.0, []
    recent_high = max(highs[-24:]) if highs else price
    recent_low = min(lows[-24:]) if lows else price
    if recent_high > recent_low:
        pos = (price - recent_low) / (recent_high - recent_low)
        if 0.55 <= pos <= 0.92:
            score += weight * 0.30
        elif pos > 0.92:
            score += weight * 0.10
            notes.append(f"24h high se chipki qeemat, position {pos:.2f}")
        else:
            notes.append(f"24h zone position {pos:.2f}")
    if structure_uptrend(highs, lows, 30):
        score += weight * 0.25
    else:
        notes.append("HH/HL structure tasdeeq nahi")
    profile = volume_profile(highs, lows, closes, vols, period=72, bins=12)
    profile_info = {}
    if profile is None:
        notes.append("volume profile andaza data kam")
    else:
        poc = profile["poc"]
        profile_info = {"poc_estimate": round(poc, 6),
                        "poc_volume_pct": round(profile["poc_volume_pct"], 2),
                        "value_area_low": round(profile["value_area_low"], 6),
                        "value_area_high": round(profile["value_area_high"], 6)}
        if poc <= price <= poc * 1.03:
            score += weight * 0.25
        elif price > poc:
            score += weight * 0.10
            notes.append("qeemat POC andazay se 3% se zyada oopar")
        else:
            notes.append("qeemat POC andazay se neechay")
    if rs is None:
        notes.append("relative strength data kam")
    elif rs > 0:
        score += weight * 0.20
    elif rs > -1.0:
        score += weight * 0.10
        notes.append(f"RS {rs}% BTC se halka peechay")
    else:
        notes.append(f"RS {rs}% BTC se peechay")
    return min(score, weight), notes, profile_info


def _layer_volatility(ds1h: DataSet, weight: float,
                      regime_info: dict) -> tuple[float, list[str]]:
    atr_pct = regime_info.get("atr_pct")
    if atr_pct is None:
        return 0.0, ["ATR data kam"]
    if 0.3 <= atr_pct <= 2.0:
        return weight, []
    if 0.15 <= atr_pct < 0.3 or 2.0 < atr_pct <= 3.0:
        return weight * 0.6, [f"ATR {atr_pct:.2f}% darmiyana"]
    return weight * 0.25, [f"ATR {atr_pct:.2f}% hadd se bahar"]


def relative_strength(ds1h: DataSet, btc_1h: DataSet | None,
                      lookback: int = 24) -> float | None:
    """Coin ki harkat minus BTC ki — RAMS RS (lookback ghantay, 168 = 7 din)."""
    if btc_1h is None or len(ds1h.closes) <= lookback or len(btc_1h.closes) <= lookback:
        return None
    coin = ds1h.closes[-1] / ds1h.closes[-lookback - 1] - 1.0
    btc = btc_1h.closes[-1] / btc_1h.closes[-lookback - 1] - 1.0
    return round((coin - btc) * 100.0, 3)


def tier_for_symbol(symbol: str, config: dict) -> str:
    """DeepSeek coin tiers config se (tier label score/log mein)."""
    tiers = config["dream"].get("tiers", {})
    symbol = symbol.upper()
    for label, key in (("tier1", "tier1_macro"), ("tier2", "tier2_core"),
                       ("tier3", "tier3_scout_half_size"),
                       ("scout", "scout_extra")):
        if symbol in [str(s).upper() for s in tiers.get(key, [])]:
            return label
    if symbol in [str(s).upper() for s in config["dream"].get("core_coins", [])]:
        return "core"
    # 150+ universe se aaya ghair-watchlist coin candidate hai:
    # scout gates (volume 2 guna, funding) aur aadha size laagu.
    return "candidate"


def order_flow_proxy(candle) -> dict:
    """Candle body vs wick — order-flow proxy (DeepSeek chaar indicator).

    Asal order-flow data public nahi milta; yeh candle ki shakal se
    bana andaza hai, dawa nahi. body_ratio zyada ho to candle mein
    simt wali taqat zyada, lower_wick_ratio zyada ho to neechay se
    khareed ne qeemat wapas dhakeli.
    """
    if candle is None:
        return {"body_ratio": None, "lower_wick_ratio": None,
                "upper_wick_ratio": None}
    rng = candle.high - candle.low
    if rng <= 0:
        return {"body_ratio": 0.0, "lower_wick_ratio": 0.0,
                "upper_wick_ratio": 0.0}
    body = abs(candle.close - candle.open)
    lower = min(candle.open, candle.close) - candle.low
    upper = candle.high - max(candle.open, candle.close)
    return {"body_ratio": round(body / rng, 4),
            "lower_wick_ratio": round(lower / rng, 4),
            "upper_wick_ratio": round(upper / rng, 4)}


def ghost_ladder_signal(symbol: str, ds15m, ds5m, config: dict,
                        regime_info: dict) -> dict | None:
    """DeepSeek GHOST-LADDER: sirf ranging regime, wick sweep + retest.

    Sharaait (tamam band candles): regime ranging/consolidation ho
    (trending/choppy mein signal nahi — no-trade filter hi 80/20 ka
    asal raaz hai); 15m range/session high-low pehchana jaye; haal ki
    15m candle range low ke neechay wick sweep karay lekin body close
    range ke andar wapas ho; phir 5m displacement candle (mazboot
    green body) aaye; aur aakhri 5m candle entry retest par ho
    (range low ke qareeb, close oopar). Sirf shadow signal hai.
    """
    if regime_info.get("regime") != "ranging":
        return None
    if ds15m is None or ds5m is None:
        return None
    gcfg = config["dream"].get("ghost_ladder", {})
    lookback = int(gcfg.get("range_lookback_15m", 32))
    recent_n = int(gcfg.get("sweep_recent_15m", 4))
    if len(ds15m.candles) < lookback + recent_n or len(ds5m.candles) < 12:
        return None
    base = ds15m.candles[-(lookback + recent_n):-recent_n]
    range_low = min(c.low for c in base)
    range_high = max(c.high for c in base)
    if range_high <= range_low:
        return None
    sweep = None
    for candle in ds15m.candles[-recent_n:]:
        proxy = order_flow_proxy(candle)
        body = abs(candle.close - candle.open)
        lower_wick = min(candle.open, candle.close) - candle.low
        if (candle.low < range_low and candle.close > range_low
                and lower_wick > body):
            sweep = (candle, proxy)
    if sweep is None:
        return None
    sweep_candle, sweep_proxy = sweep
    disp_n = int(gcfg.get("displacement_lookback_5m", 12))
    body_min = float(gcfg.get("displacement_body_ratio_min", 0.6))
    displacement = None
    for candle in ds5m.candles[-disp_n:]:
        proxy = order_flow_proxy(candle)
        if (candle.close > candle.open and candle.close > range_low
                and proxy["body_ratio"] is not None
                and proxy["body_ratio"] >= body_min):
            displacement = (candle, proxy)
    if displacement is None:
        return None
    last5 = ds5m.candles[-1]
    tol = float(gcfg.get("retest_tolerance_pct", 0.3)) / 100.0
    retest = (last5.low <= range_low * (1.0 + tol)
              and last5.close > range_low
              and last5.close <= range_low * (1.0 + max(tol * 4, 0.01)))
    if not retest:
        return None
    return {
        "strategy": "ghost_ladder", "symbol": symbol,
        "reason": (f"ranging regime; 15m range {range_low:.4f}-"
                   f"{range_high:.4f}; wick sweep low "
                   f"{sweep_candle.low:.4f} body close range ke andar; "
                   f"5m displacement body ratio "
                   f"{displacement[1]['body_ratio']}; entry retest "
                   f"{last5.close:.4f}"),
        "range_low": round(range_low, 8),
        "range_high": round(range_high, 8),
        "sweep_low": round(sweep_candle.low, 8),
        "order_flow": sweep_proxy,
        "shadow_only": True}


# --- Regime strategies (shadow signals) -----------------------------

def healthy_dip_signal(symbol: str, ds1h: DataSet,
                       ds4h: DataSet | None, btc_4h: DataSet | None,
                       btc_1h: DataSet | None, config: dict,
                       regime_info: dict,
                       vol_ratio: float | None) -> dict | None:
    """Claude ka Healthy Dip: market healthy, strong coin, dip entry.

    Tamam candles band (closed) honi chahiyein — data fetch par
    incomplete candle gira di jati hai. Sharaait: 4h BTC EMA200 ke
    oopar aur EMA50 barh raha ho; coin 4h EMA50 ke oopar; 1h dip
    EMA20/50 tak aaya ho aur qeemat EMA20 wapas paar karay; RSI
    35-45 se wapas 45 ke oopar; volume 20-candle ausat se zyada;
    7 din mein BTC se behtar coin pasand hai (RS 7d musbat, BTC
    khud ho to yeh shart laagu nahi). Exit khaaka: stop 1.5xATR,
    target stop ka 2 guna. Sirf shadow signal hai.
    """
    if ds4h is None or btc_4h is None:
        return None
    if len(ds1h.closes) < 60 or len(ds4h.closes) < 60 or len(btc_4h.closes) < 60:
        return None
    hcfg = config["dream"].get("healthy_dip", {})
    btc_ema200 = ema(btc_4h.closes, 200)
    btc_ema50 = ema(btc_4h.closes, 50)
    btc_ema50_prev = ema(btc_4h.closes[:-5], 50)
    if not (btc_ema200 and btc_4h.closes[-1] > btc_ema200):
        return None
    if not (btc_ema50 and btc_ema50_prev and btc_ema50 > btc_ema50_prev):
        return None
    coin_ema50_4h = ema(ds4h.closes, 50)
    if not (coin_ema50_4h and ds4h.closes[-1] > coin_ema50_4h):
        return None
    closes = ds1h.closes
    price = closes[-1]
    e20, e50 = ema(closes, 20), ema(closes, 50)
    if not (e20 and e50 and price > e20):
        return None
    dip_low = min(ds1h.lows[-3:])
    dip_zone_high = max(e20, e50) * 1.002
    dip_zone_low = min(e20, e50) * 0.98
    if not (dip_zone_low <= dip_low <= dip_zone_high):
        return None
    rsi_now = rsi(closes, 14)
    rsi_recent = [rsi(closes[:len(closes) - k], 14) for k in (1, 2, 3)]
    rsi_recent = [r for r in rsi_recent if r is not None]
    if rsi_now is None or rsi_now <= float(hcfg.get("rsi_reclaim_above", 45)):
        return None
    if not any(float(hcfg.get("rsi_dip_low", 35)) <= r
               <= float(hcfg.get("rsi_dip_high", 45)) for r in rsi_recent):
        return None
    if vol_ratio is None or vol_ratio <= float(hcfg.get("volume_ratio_min", 1.0)):
        return None
    rs_7d = relative_strength(ds1h, btc_1h, lookback=168)
    if symbol.upper() != "BTCUSDT" and (rs_7d is None or rs_7d <= 0):
        return None
    atr_value = regime_info.get("atr")
    stop = target = None
    if atr_value:
        stop = price - float(hcfg.get("atr_stop_multiplier", 1.5)) * atr_value
        target = price + float(hcfg.get("target_risk_reward", 2.0)) * (price - stop)
    return {
        "strategy": "healthy_dip", "symbol": symbol,
        "reason": (f"4h BTC EMA200 ke oopar, EMA50 barh raha hai; coin "
                   f"4h EMA50 ke oopar; 1h dip EMA20/50 tak "
                   f"({dip_low:.4f}), RSI {min(rsi_recent):.0f} se wapas "
                   f"{rsi_now:.0f}, volume {vol_ratio:.2f} guna, "
                   f"RS 7d {rs_7d}%"),
        "rs_7d_pct": rs_7d, "rsi": round(rsi_now, 2),
        "stop": round(stop, 8) if stop else None,
        "target": round(target, 8) if target else None,
        "shadow_only": True}


def regime_signals(symbol: str, ds1h: DataSet, config: dict,
                   regime_info: dict, macro: dict,
                   btc_1h: DataSet | None,
                   vol_ratio: float | None,
                   ds4h: DataSet | None = None,
                   btc_4h: DataSet | None = None,
                   ds15m: DataSet | None = None,
                   ds5m: DataSet | None = None) -> list[dict]:
    """Rubber-Band / Shadow Sniper / Coiled Spring / Healthy Dip /
    GHOST-LADDER — shadow log.

    Regime dekh kar sahi strategy chunti hai; har signal alag log
    hota hai taake saboot bane kaun si asal mein kaam karti hai.
    Challenge trade phir bhi sirf 80+ score par hoti hai.
    """
    signals = []
    closes, highs, lows, vols = ds1h.closes, ds1h.highs, ds1h.lows, ds1h.volumes
    if len(closes) < 30:
        return signals
    price = closes[-1]
    atr_value = regime_info.get("atr")
    corr = correlation(closes, btc_1h.closes, 30) if btc_1h else None
    rs = relative_strength(ds1h, btc_1h)
    e20 = ema(closes, 20)
    vwap_value = vwap(highs, lows, closes, vols, 24)
    regime = regime_info["regime"]

    # 1. Rubber-Band: BTC bullish, lagging alt catch-up
    if (macro.get("macro_strong") and corr is not None and corr >= 0.7
            and rs is not None and rs < 0
            and vol_ratio is not None and vol_ratio >= 1.2
            and e20 and price > e20):
        signals.append({
            "strategy": "rubber_band", "symbol": symbol,
            "reason": (f"BTC macro mazboot, correlation {corr:.2f}, "
                       f"RS {rs}% peechay, volume {vol_ratio:.2f} guna"),
            "shadow_only": True})

    # 2. Shadow Sniper: sideways mein VWAP/EMA20 se 2-2.5 ATR neechay,
    #    lambi neeche wick ke baad wapas close (liquidity sweep)
    if atr_value and vwap_value and e20:
        mean_level = (vwap_value + e20) / 2.0
        dist_atr = (mean_level - price) / atr_value
        last = ds1h.last
        body = abs(last.close - last.open) if last else 0.0
        lower_wick = (min(last.open, last.close) - last.low) if last else 0.0
        sweep = lower_wick > max(body, atr_value * 0.3) and last.close > last.open
        btc_crash = False
        if btc_1h is not None and len(btc_1h.closes) >= 2:
            btc_crash = (btc_1h.closes[-1] / btc_1h.closes[-2] - 1.0) < -0.03
        if 1.8 <= dist_atr <= 2.8 and sweep and not btc_crash:
            signals.append({
                "strategy": "shadow_sniper", "symbol": symbol,
                "reason": (f"mean se {dist_atr:.2f} ATR neechay, "
                           f"liquidity sweep wick, target mean {mean_level:.4f}"),
                "target_mean": round(mean_level, 6), "shadow_only": True})

    # 3. Coiled Spring: ATR 20 ghantay ki kam tareen satah par squeeze,
    #    1.8 guna volume ke saath range se oopar close
    if atr_value and len(closes) >= 40:
        # Squeeze breakout candle se PEHLE ki haalat hai — breakout
        # candle khud ATR barha deti hai, usay shamil karna ghalat hoga.
        atr_series = []
        for end in range(len(closes) - 21, len(closes) - 1):
            value = atr(highs[:end + 1], lows[:end + 1], closes[:end + 1], 14)
            if value is not None:
                atr_series.append(value)
        atr_before = atr(highs[:-1], lows[:-1], closes[:-1], 14)
        squeeze = bool(atr_series and atr_before is not None
                       and atr_before <= min(atr_series) * 1.05)
        range_high = max(highs[-21:-1]) if len(highs) > 21 else price
        breakout = price > range_high
        if (squeeze and breakout and vol_ratio is not None
                and vol_ratio >= 1.8
                and (corr is None or corr < 0.7)):
            signals.append({
                "strategy": "coiled_spring", "symbol": symbol,
                "reason": (f"ATR squeeze, range high {range_high:.4f} se "
                           f"oopar close, volume {vol_ratio:.2f} guna, "
                           f"correlation {corr}"),
                "shadow_only": True})

    # 4. Healthy Dip (Claude): healthy market mein strong coin ki dip
    dip = healthy_dip_signal(symbol, ds1h, ds4h, btc_4h, btc_1h,
                             config, regime_info, vol_ratio)
    if dip is not None:
        signals.append(dip)

    # 5. GHOST-LADDER (DeepSeek): sirf ranging, trending mein bahar
    ghost = ghost_ladder_signal(symbol, ds15m, ds5m, config, regime_info)
    if ghost is not None:
        signals.append(ghost)
    return signals


def friction_decomposition(price: float, stop_dist: float,
                           config: dict) -> dict:
    """Friction ko hison mein toro (Gemini teeno agents, 18:56 hourly).

    Gate 0.20R barqarar hai — yeh sirf saboot hai ke reject ki wajah
    fees hai, slippage hai ya stop bohat tight hai. Spread ka
    tasdeeq-shuda public data nahi, is liye spread_pct None
    ("data nahi") hai, andaza nahi lagaya jata.
    """
    fees = config["fees"]
    fee_pct = float(fees["buy_pct"]) + float(fees["sell_pct"])
    slippage_pct = 2.0 * float(fees.get("slippage_pct", 0.0))
    total_pct = fee_pct + slippage_pct
    stop_pct = (stop_dist / price * 100.0) if price > 0 else 0.0
    def in_r(pct):
        return round(pct / stop_pct, 3) if stop_pct > 0 else 999.0
    friction_r = in_r(total_pct)
    rr = float(config["dream"].get("min_risk_reward", 1.5))
    # Breakeven win rate: p*(RR-f) = (1-p)*(1+f)  =>  p=(1+f)/(RR+1)
    breakeven = round((1.0 + friction_r) / (rr + 1.0) * 100.0, 1)
    return {"fee_pct_roundtrip": round(fee_pct, 4),
            "slippage_pct_roundtrip": round(slippage_pct, 4),
            "spread_pct": None,
            "spread_note": "data nahi — public spread source tay nahi",
            "total_cost_pct": round(total_pct, 4),
            "stop_distance_pct": round(stop_pct, 3),
            "fee_r": in_r(fee_pct), "slippage_r": in_r(slippage_pct),
            "friction_r": friction_r,
            "max_friction_r": float(config["dream"].get(
                "max_friction_r", 0.20)),
            "breakeven_win_rate_pct_at_min_rr": breakeven}


def shadow_capped_score(total: float, regime: str,
                        vol_ratio: float | None,
                        config: dict) -> tuple[float, list]:
    """Choppy/low-volume par shadow cap — sirf diagnostic.

    Asal score aur eligibility NAHI badaltay (choppy pehle hi
    no-trade hai). Maqsad: LINK 93 jaisay score log mein jhooti
    taqat na dikhayen; cap qaida tab bane ga jab 30-50 rejected
    shadow outcomes saboot dein.
    """
    cap_cfg = config["dream"].get("shadow_score_cap", {})
    capped, reasons = float(total), []
    choppy_cap = float(cap_cfg.get("choppy_cap", 75))
    if regime == "choppy" and capped > choppy_cap:
        capped = choppy_cap
        reasons.append(f"choppy regime shadow cap {choppy_cap:.0f}")
    low_thr = float(cap_cfg.get("low_volume_threshold", 0.8))
    low_cap = float(cap_cfg.get("low_volume_cap", 79))
    if vol_ratio is not None and vol_ratio < low_thr and capped > low_cap:
        capped = low_cap
        reasons.append(
            f"volume {vol_ratio:.2f} guna kam, shadow cap {low_cap:.0f}")
    return round(capped, 2), reasons


def candle_dedupe_key(symbol: str, candle_open_time_ms,
                      recorded_at: str = "") -> tuple:
    """Ek band candle = ek record. Candle time na ho (purana/CSV
    data) to scan ke ghantay par fallback, taake purane records se
    takrao bhi pakra jaye."""
    if candle_open_time_ms is not None:
        return (symbol, "candle", int(candle_open_time_ms))
    return (symbol, "hour", str(recorded_at)[:13])


def already_logged(log: list, symbol: str, candle_open_time_ms,
                   recorded_at: str = "", strategy: str | None = None) -> bool:
    """Kya yehi symbol (+strategy) yehi band candle par pehle se
    darj hai? Purane records jin mein candle time nahi, un ka
    ghanta fallback key se milaya jata hai."""
    key = candle_dedupe_key(symbol, candle_open_time_ms, recorded_at)
    for rec in log or []:
        if rec.get("symbol") != symbol:
            continue
        if strategy is not None and rec.get("strategy") != strategy:
            continue
        rec_key = candle_dedupe_key(
            symbol, rec.get("candle_open_time_ms"),
            rec.get("recorded_at") or rec.get("at") or "")
        if rec_key == key:
            return True
        # Purana record (candle time nahi) aur naya scan usi ghantay
        # mein: wohi candle honay ka imkaan hai, duplicate roko.
        if (rec.get("candle_open_time_ms") is None
                and candle_open_time_ms is not None
                and str(rec.get("recorded_at") or rec.get("at") or "")[:13]
                == str(recorded_at)[:13]):
            return True
    return False


def build_pullback_shadow_record(score: "DreamScore", config: dict,
                                 now: datetime) -> dict | None:
    """80+ friction-rejected coin ke liye virtual pullback-limit record.

    Limit = qeemat - 0.5 ATR. Fill sirf tab mana jayega jab qeemat
    limit se kam az kam 0.05% neechay jaye (Agent 1 ki sakht shart:
    sirf wick touch par asal order aksar fill nahi hota). Yeh
    shadow hisaab hai, koi order nahi lagta.
    """
    if score.total < float(config["dream"].get("min_score", 80)):
        return None
    if score.friction_r <= float(config["dream"].get(
            "max_friction_r", 0.20)):
        return None
    if not score.atr_value:
        return None
    log_cfg = config["dream"].get("friction_logger", {})
    limit = score.price - float(log_cfg.get("pullback_atr", 0.5)) * score.atr_value
    stop_dist = score.price - score.stop
    return {
        "symbol": score.symbol, "recorded_at": now.isoformat(),
        "candle_open_time_ms": score.candle_open_time_ms,
        "score": score.total,
        "shadow_capped_score": score.shadow_capped_score,
        "regime": score.regime, "price_at_scan": score.price,
        "limit_price": round(limit, 8),
        "fill_threshold": round(
            limit * (1 - float(log_cfg.get(
                "fill_below_limit_pct", 0.05)) / 100.0), 8),
        "fill_window_hours": float(log_cfg.get("fill_window_hours", 2)),
        "stop": round(limit - stop_dist, 8),
        "target": round(limit + float(config["dream"].get(
            "min_risk_reward", 1.5)) * stop_dist, 8),
        "friction_breakdown": score.friction_breakdown,
        "status": "tracking", "filled_at": None, "outcome": None,
        "note": "virtual shadow, koi order nahi; fill sirf limit se "
                "0.05% neechay janay par"}


def evaluate_pullback_shadow(record: dict, candles: list) -> dict:
    """Band candles (dict: at/high/low/close) se fill/outcome parkho."""
    if record.get("status") != "tracking":
        return record
    start = datetime.fromisoformat(record["recorded_at"])
    deadline = start + timedelta(
        hours=float(record.get("fill_window_hours", 2)))
    for candle in candles:
        at = candle["at"]
        if isinstance(at, str):
            at = datetime.fromisoformat(at)
        if at <= start:
            continue
        if record.get("filled_at") is None:
            if at > deadline:
                record["status"] = "expired_no_fill"
                record["outcome"] = "no_fill"
                return record
            if candle["low"] <= record["fill_threshold"]:
                record["filled_at"] = at.isoformat()
                continue
        else:
            if candle["low"] <= record["stop"]:
                record["status"] = "closed"
                record["outcome"] = "would_lose"
                return record
            if candle["high"] >= record["target"]:
                record["status"] = "closed"
                record["outcome"] = "would_win"
                return record
    return record



def score_bucket(total: float) -> str:
    """Score calibration bucket (Gemini hourly 20:56, sirf diagnostic)."""
    if total >= 90:
        return "90+"
    if total >= 85:
        return "85-89"
    if total >= 80:
        return "80-84"
    if total >= 70:
        return "70-79"
    if total >= 60:
        return "60-69"
    return "60-"


def block_reasons(score: "DreamScore") -> list[str]:
    """Gate block wajahen tag ki shakal mein (diagnostic sirf)."""
    joined = " ".join(score.reasons)
    tags = []
    for label, needle in (("friction", "friction"),
                          ("choppy", "choppy"),
                          ("scout_volume", "scout shart"),
                          ("macro", "macro filter"),
                          ("funding", "funding"),
                          ("blacklist", "blacklist"),
                          ("profit_cost", "expected profit")):
        if needle in joined:
            tags.append(label)
    return tags


def build_capacity_blocked_counterfactual(
        score: "DreamScore", config: dict, now: datetime,
        incumbent_symbol: str | None) -> dict | None:
    """Gates pass lekin 1-position cap ki wajah se ruka setup.

    Gemini teeno agents 2026-12-24 20:56: yeh rejected_gate se
    alag bucket hai — opportunity cost naapna hai, position hadd
    barhana nahi. Hindsight warning barqarar, kam az kam 30
    resolved pairs se pehle koi qaida nahi badlega.
    """
    if not score.eligible or not incumbent_symbol:
        return None
    if score.symbol == incumbent_symbol:
        return None
    horizons = config["dream"].get("friction_logger", {}).get(
        "counterfactual_horizons_hours", [1, 4, 24])
    return {"symbol": score.symbol, "recorded_at": now.isoformat(),
            "candle_open_time_ms": score.candle_open_time_ms,
            "score": score.total, "score_bucket": score_bucket(score.total),
            "shadow_capped_score": score.shadow_capped_score,
            "layers": dict(score.layers), "regime": score.regime,
            "price_at_scan": score.price, "entry": score.entry,
            "stop": score.stop, "target": score.target,
            "friction_breakdown": score.friction_breakdown,
            "block_reason": "capacity_cap",
            "incumbent_symbol": incumbent_symbol,
            "htf_aligned": False,
            "htf_note": "HTF daily unconfirmed (1H macro label)",
            "horizons": {str(h): None for h in horizons},
            "status": "tracking"}


def build_rejected_counterfactual(score: "DreamScore", config: dict,
                                  now: datetime) -> dict | None:
    """80+ rejected setup ka 1H/4H/24H counterfactual record.

    30-50 aisay records ke baad hi pata chale ga friction gate ne
    haar se bachaya ya trend miss karwaya (Agent 2/3). Hindsight
    warning: yeh data qaida dheela karne ke liye akela kafi nahi.
    """
    if score.total < float(config["dream"].get("min_score", 80)):
        return None
    if score.eligible:
        return None
    horizons = config["dream"].get("friction_logger", {}).get(
        "counterfactual_horizons_hours", [1, 4, 24])
    return {"symbol": score.symbol, "recorded_at": now.isoformat(),
            "candle_open_time_ms": score.candle_open_time_ms,
            "score": score.total, "score_bucket": score_bucket(score.total),
            "shadow_capped_score": score.shadow_capped_score,
            "layers": dict(score.layers),
            "block_reasons": block_reasons(score),
            "htf_aligned": False,
            "htf_note": "HTF daily unconfirmed (1H macro label)",
            "regime": score.regime, "price_at_scan": score.price,
            "friction_breakdown": score.friction_breakdown,
            "reject_reasons": list(score.reasons),
            "horizons": {str(h): None for h in horizons},
            "status": "tracking"}


def evaluate_counterfactual(record: dict, price_now: float,
                            now: datetime) -> dict:
    start = datetime.fromisoformat(record["recorded_at"])
    for horizon in list(record.get("horizons", {})):
        if record["horizons"][horizon] is not None:
            continue
        if now >= start + timedelta(hours=float(horizon)):
            base = record["price_at_scan"]
            record["horizons"][horizon] = {
                "price": price_now,
                "move_pct": round((price_now - base) / base * 100.0, 3)
                if base else None,
                "at": now.isoformat()}
    if all(v is not None for v in record.get("horizons", {}).values()):
        record["status"] = "resolved"
    return record


def score_coin(symbol: str, kind: str, ds1h: DataSet,
               ds15m: DataSet | None, config: dict, macro: dict,
               btc_1h: DataSet | None,
               weights: dict | None = None,
               ds4h: DataSet | None = None,
               btc_4h: DataSet | None = None,
               ds5m: DataSet | None = None,
               funding_rate: float | None = None) -> DreamScore:
    dcfg = config["dream"]
    weights = weights or dict(dcfg["weights"])
    total_weight = sum(weights.values()) or 100.0
    regime_info = detect_regime(ds1h, config)
    price = ds1h.last.close
    trend, trend_notes = _layer_trend(ds1h, ds15m, weights["trend"], regime_info)
    momentum, mom_notes = _layer_momentum(ds1h, weights["momentum"])
    volume, vol_ratio, vol_notes = _layer_volume(
        ds1h, weights["volume"], config, kind)
    volatility, vola_notes = _layer_volatility(
        ds1h, weights["volatility"], regime_info)
    rs = relative_strength(ds1h, btc_1h)
    structure, struct_notes, profile_info = _layer_structure(
        ds1h, weights["structure"], rs)
    layers = {"trend": trend, "momentum": momentum, "volume": volume,
              "structure": structure, "volatility": volatility}
    total = sum(layers.values()) / total_weight * 100.0
    reasons = trend_notes + mom_notes + vol_notes + struct_notes + vola_notes

    # ATR dynamic stop/target + fees ka 5 guna shart (RAMS sakht wala)
    atr_value = regime_info.get("atr") or price * 0.01
    stop_dist = float(dcfg["atr_stop_multiplier"]) * atr_value
    stop = price - stop_dist
    cost_pct = (float(config["fees"]["buy_pct"])
                + float(config["fees"]["sell_pct"])
                + 2.0 * float(config["fees"].get("slippage_pct", 0.0)))
    min_target_dist = price * cost_pct / 100.0 * float(
        dcfg["min_profit_cost_multiple"])
    target_dist = max(float(dcfg["min_risk_reward"]) * stop_dist,
                      min_target_dist * 1.05)
    target = price + target_dist
    rr = target_dist / stop_dist if stop_dist > 0 else 0.0
    profit_cost_multiple = ((target_dist / price * 100.0) / cost_pct
                            if cost_pct > 0 else 0.0)

    signals = regime_signals(symbol, ds1h, config, regime_info, macro,
                             btc_1h, vol_ratio, ds4h=ds4h, btc_4h=btc_4h,
                             ds15m=ds15m, ds5m=ds5m)
    eligible = total >= float(dcfg["min_score"])
    if kind == "scout" and (vol_ratio is None
                            or vol_ratio < float(dcfg["scout_volume_min"])):
        eligible = False
    if regime_info["regime"] == "choppy":
        eligible = False
        reasons.append("regime choppy — no-trade (RAMS gatekeeper)")
    if not macro.get("macro_ok"):
        eligible = False
        reasons.append("BTC/ETH macro filter fail")
    # Friction gate (Agent 3): round-trip cost risk ka 0.20R se zyada
    # ho to stop itna tight hai ke fees hi edge kha jayengi — reject.
    friction_r = ((price * cost_pct / 100.0) / stop_dist
                  if stop_dist > 0 else 999.0)
    breakdown = friction_decomposition(price, stop_dist, config)
    capped_score, cap_reasons = shadow_capped_score(
        total, regime_info["regime"], vol_ratio, config)
    if friction_r > float(dcfg.get("max_friction_r", 0.20)):
        eligible = False
        reasons.append(
            f"friction {friction_r:.2f}R hai, hadd "
            f"{dcfg.get('max_friction_r', 0.20)}R se zyada — reject")
    if profit_cost_multiple < float(dcfg["min_profit_cost_multiple"]):
        eligible = False
        reasons.append(
            f"expected profit fees ka {profit_cost_multiple:.1f} guna, "
            f"{dcfg['min_profit_cost_multiple']} se kam — reject")
    if symbol in [s.upper() for s in dcfg.get("blacklist", [])]:
        eligible = False
        reasons.append("blacklist coin (meme/hype) — trade nahi")
    # DeepSeek: high-funding scout se bacho (data ho to; na ho to
    # "data nahi" log hota hai, andaza nahi, trade is wajah se nahi rukti)
    if kind == "scout" and funding_rate is not None and abs(
            funding_rate) > float(dcfg.get("max_funding_rate_abs", 0.0005)):
        eligible = False
        reasons.append(
            f"funding rate {funding_rate:.4%} zyada hai — scout skip")
    support_dist_atr = None
    if atr_value:
        recent_low = min(ds1h.lows[-30:])
        support_dist_atr = round((price - recent_low) / atr_value, 3)
    proxy = order_flow_proxy(ds1h.last)
    return DreamScore(
        symbol=symbol, kind=kind, tier=tier_for_symbol(symbol, config),
        price=price, regime=regime_info["regime"],
        total=round(total, 2), layers={k: round(v, 2) for k, v in layers.items()},
        layer_max=dict(weights), eligible=eligible, reasons=reasons,
        entry=price, stop=stop, target=target, risk_reward=round(rr, 3),
        profit_cost_multiple=round(profit_cost_multiple, 2),
        friction_r=round(friction_r, 3),
        friction_breakdown=breakdown,
        shadow_capped_score=capped_score, cap_reasons=cap_reasons,
        atr_value=round(atr_value, 8) if atr_value else None,
        volume_ratio_value=(round(vol_ratio, 3) if vol_ratio is not None else None),
        relative_strength=rs, distance_in_atr=support_dist_atr,
        signals=signals, source=ds1h.source, fetched_at=ds1h.fetched_at,
        candle_open_time_ms=ds1h.last.open_time_ms,
        indicators={
            "obv": (round(obv_series(ds1h.closes, ds1h.volumes)[-1], 2)
                    if ds1h.closes else None),
            "macd_histogram": (round(macd(ds1h.closes, 12, 26, 9)["histogram"], 6)
                               if macd(ds1h.closes, 12, 26, 9) else None),
            "rsi": (round(rsi(ds1h.closes, 14), 2)
                    if rsi(ds1h.closes, 14) is not None else None),
            "rs_7d_pct": relative_strength(ds1h, btc_1h, lookback=168),
            "order_flow_body_ratio": proxy["body_ratio"],
            "order_flow_lower_wick_ratio": proxy["lower_wick_ratio"],
            "order_flow_upper_wick_ratio": proxy["upper_wick_ratio"],
            "funding_rate": funding_rate,
            **profile_info,
        })


def rank_relative_strength(scores: list[DreamScore]) -> list[dict]:
    """Cross-Coin Relative Strength Rotation ranking (Blueprint).

    Tamam scored coins RS ke hisaab se rank hotay hain; rotation
    umeedwar woh ghair-macro coin hai jis ki RS sab se zyada ho.
    Ranking sirf observation hai — trade phir bhi 80+ score aur
    tamam gates par hai, ranking akeli buy signal nahi.
    """
    ranked = sorted(
        [s for s in scores if s.relative_strength is not None],
        key=lambda s: s.relative_strength, reverse=True)
    out = []
    for i, score in enumerate(ranked, start=1):
        score.rs_rank = i
        out.append({"rank": i, "symbol": score.symbol, "kind": score.kind,
                    "relative_strength": score.relative_strength,
                    "score": score.total, "eligible": score.eligible,
                    "rotation_candidate": bool(
                        score.kind != "macro" and i == min(
                            (j for j, s in enumerate(ranked, start=1)
                             if s.kind != "macro"), default=None))})
    return out


# --- Challenge ledger (10 -> 100, shadow) ---------------------------

class DreamError(ValueError):
    pass


def phase_for(balance: float, config: dict) -> str:
    for phase in config["dream"]["phases"]:
        if float(phase["from"]) <= balance < float(phase["to"]):
            return phase["name"]
    return "target_poora" if balance >= float(
        config["dream"]["target_capital"]) else "calibration"


def new_challenge(config: dict, created: str = "") -> dict:
    capital = float(config["dream"]["initial_capital"])
    return {
        "paper_only": True, "shadow_only": True, "warning": WARNING,
        "account": {"currency": "USDT", "initial_capital": capital,
                    "target_capital": float(config["dream"]["target_capital"]),
                    "cash": capital, "created": created,
                    "note": "challenge shadow hai, live 1000 USDT account alag hai"},
        "open_trade": None, "closed_trades": [], "signal_log": [],
        "cooldown_until": None, "day_start": {"day": None, "balance": capital},
        "peak_balance": capital,
    }


def load_challenge(path: str | Path, config: dict) -> dict:
    path = Path(path)
    if not path.exists():
        return new_challenge(config)
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    for key in ("account", "closed_trades"):
        if key not in data:
            raise DreamError(f"challenge file mein '{key}' nahi hai")
    data.setdefault("open_trade", None)
    data.setdefault("signal_log", [])
    data.setdefault("cooldown_until", None)
    data.setdefault("peak_balance", float(data["account"]["cash"]))
    return data


def save_json_atomic(path: str | Path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_name, path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def balance(challenge: dict) -> float:
    cash = float(challenge["account"]["cash"])
    trade = challenge.get("open_trade")
    if trade:
        remaining = float(trade.get("remaining_quantity",
                                    trade["quantity"]))
        cash += float(trade["entry_fill"]) * remaining
    return round(cash, 6)


def consecutive_losses(challenge: dict) -> int:
    count = 0
    for trade in reversed(challenge["closed_trades"]):
        if trade["outcome"] == "lose":
            count += 1
        else:
            break
    return count



def actual_risk_amount(trade: dict, config: dict) -> float:
    """Asal risk: cap ke baad quantity x stop doori + entry fee +
    stop par exit fee/slippage ka andaza. Claude 2026-12-24: intended
    2% risk cap se ghata to R intended par ginna ghalat hai."""
    if trade.get("actual_risk"):
        return float(trade["actual_risk"])
    qty = float(trade.get("quantity", 0.0))
    entry_fill = float(trade.get("entry_fill", trade.get("entry", 0.0)))
    stop = float(trade.get("stop", entry_fill))
    slippage = float(config["fees"].get("slippage_pct", 0.0)) / 100.0
    exit_fill = stop * (1.0 - slippage)
    exit_fee = exit_fill * qty * float(config["fees"]["sell_pct"]) / 100.0
    entry_fee = float(trade.get("entry_fee", 0.0))
    return round(qty * max(entry_fill - stop, 0.0) + entry_fee
                 + qty * max(stop - exit_fill, 0.0) + exit_fee, 6)

def open_challenge_trade(challenge: dict, score: DreamScore, config: dict,
                         *, now: datetime) -> dict:
    """80+ score par shadow trade — tamam risk sharaait ke saath."""
    dcfg = config["dream"]
    if not score.eligible or score.total < float(dcfg["min_score"]):
        raise DreamError(
            f"score {score.total} hai, {dcfg['min_score']}+ chahiye — trade nahi")
    if challenge.get("open_trade"):
        raise DreamError("ek shadow trade pehle se khuli hai (hadd 1)")
    cooldown = challenge.get("cooldown_until")
    if cooldown and now < datetime.fromisoformat(cooldown):
        raise DreamError(f"circuit breaker cooldown {cooldown} tak hai")
    bal = balance(challenge)
    # Claude halt: balance 8 USDT par ruk kar jaanch. Drawdown 12%
    # halt (10 se 8.8) is se pehle aata hai; dono rakhe hain, sakht pehle.
    if bal <= float(dcfg.get("halt_balance_usdt", 8.0)):
        raise DreamError(
            f"balance {bal:.2f} USDT hai, {dcfg.get('halt_balance_usdt', 8.0)} "
            "par halt hai — pehle wajah jaancho, nayi trade nahi")
    day = now.date().isoformat()
    losses_today = sum(1 for tr in challenge["closed_trades"]
                       if tr.get("outcome") == "lose"
                       and tr.get("exit_at", "")[:10] == day)
    if losses_today >= int(dcfg.get("losses_day_band", 2)):
        raise DreamError(
            "aaj 2 haar ho chuki hain — din band hai (Claude sakht qaida), "
            "revenge trading mana hai")
    day_start = challenge.setdefault("day_start", {"day": day, "balance": bal})
    if day_start.get("day") != day:
        day_start.update({"day": day, "balance": bal})
    today_pnl = sum(t["pnl"] for t in challenge["closed_trades"]
                    if t["exit_at"][:10] == day)
    if today_pnl <= -float(dcfg["daily_loss_limit_pct"]) / 100.0 * float(
            day_start["balance"]):
        raise DreamError(
            f"rozana nuqsan hadd {dcfg['daily_loss_limit_pct']}% poori — "
            "aaj rukna hai (ChatGPT sakht 1.5%); revenge trading mana hai")
    # Kill-switch (Agent 3): haftawar nuqsan 5% ya peak se 12%
    # drawdown ho to halt — wajah jaanch ke baghair nayi trade nahi.
    week_ago = (now - timedelta(days=7)).date().isoformat()
    weekly_pnl = sum(t["pnl"] for t in challenge["closed_trades"]
                     if t["exit_at"][:10] >= week_ago)
    if weekly_pnl <= -float(dcfg.get("weekly_loss_limit_pct", 5.0)) / 100.0 * bal:
        raise DreamError("haftawar nuqsan hadd 5% poori — kill-switch halt")
    peak = max(float(challenge.get("peak_balance", bal)), bal)
    if peak > 0 and (peak - bal) / peak * 100.0 >= float(
            dcfg.get("max_drawdown_halt_pct", 12.0)):
        raise DreamError(
            "peak se 12% drawdown — halt mode, pehle wajah jaancho")
    risk_amount = bal * float(dcfg["risk_pct"]) / 100.0
    tier = getattr(score, "tier", "") or tier_for_symbol(score.symbol, config)
    if tier in ("tier3", "candidate"):
        # DeepSeek Tier 3 (ARB/OP/INJ) aur 150+ universe candidate:
        # aadha size, zyada se zyada ek (challenge mein ek waqt mein
        # ek trade pehle se hai, is liye doosri scout position nahi).
        risk_amount = risk_amount / 2.0
    slippage = float(config["fees"].get("slippage_pct", 0.0)) / 100.0
    entry_fill = score.entry * (1.0 + slippage)
    stop_dist = entry_fill - score.stop
    if stop_dist <= 0:
        raise DreamError("stop entry se oopar hai — trade nahi")
    stop_pct = stop_dist / entry_fill * 100.0
    if stop_pct > float(dcfg.get("max_stop_distance_pct", 3.5)):
        raise DreamError(
            f"stop {stop_pct:.2f}% door hai, hadd "
            f"{dcfg.get('max_stop_distance_pct', 3.5)}% se zyada — skip")
    quantity = risk_amount / stop_dist
    # Leverage nahi + Claude position cap: position challenge
    # balance ka zyada se zyada 50% (10 USDT par takreeban 5 USDT).
    fee_factor = 1.0 + float(config["fees"]["buy_pct"]) / 100.0
    max_qty = float(challenge["account"]["cash"]) / (entry_fill * fee_factor)
    cap_value = bal * float(dcfg.get("max_position_pct", 50.0)) / 100.0
    if tier in ("tier3", "candidate"):
        cap_value = cap_value / 2.0
    cap_qty = cap_value / (entry_fill * fee_factor)
    quantity = min(quantity, max_qty, cap_qty)
    if quantity <= 0:
        raise DreamError("quantity sifar hai")
    fee = entry_fill * quantity * float(config["fees"]["buy_pct"]) / 100.0
    cost = entry_fill * quantity + fee
    intended_risk = risk_amount
    _probe = {"quantity": quantity, "entry_fill": entry_fill,
              "stop": score.stop, "entry_fee": fee}
    actual_risk = actual_risk_amount(_probe, config)
    partial_cfg = dcfg.get("partial_exit", {})
    trade = {
        "symbol": score.symbol, "kind": score.kind, "tier": tier,
        "score": score.total,
        "layers": score.layers, "layer_max": score.layer_max,
        "indicators": score.indicators, "regime": score.regime,
        "signals": [s["strategy"] for s in score.signals],
        "entry": score.entry, "entry_fill": round(entry_fill, 8),
        "stop": score.stop, "target": score.target,
        "trailing_stop": score.stop if phase_for(bal, config) == "trailing" else None,
        "quantity": round(quantity, 8),
        "intended_risk": round(intended_risk, 6),
        "actual_risk": round(actual_risk, 6),
        "risk_amount": round(actual_risk, 6),
        "accounting_version": 2,
        "position_cap_applied": bool(actual_risk < intended_risk * 0.999),
        "position_value": round(entry_fill * quantity, 6),
        "stop_distance_pct": round(stop_pct, 4),
        "entry_fee": round(fee, 6),
        "remaining_quantity": round(quantity, 8),
        "partial_exits": [],
        "partial_exit_enabled": bool(partial_cfg.get("enabled", False)),
        "ladder_done_r": [],
        "phase": phase_for(bal, config),
        "opened_at": now.isoformat(), "source": score.source,
        "shadow_only": True,
    }
    challenge["account"]["cash"] = round(
        float(challenge["account"]["cash"]) - cost, 6)
    challenge["open_trade"] = trade
    return trade


def _sell_portion(challenge: dict, trade: dict, config: dict, *,
                  quantity: float, exit_price: float, reason: str,
                  now: datetime) -> dict:
    """Trade ka ek hissa farzi becho; fees/slippage is hisay par bhi."""
    slippage = float(config["fees"].get("slippage_pct", 0.0)) / 100.0
    exit_fill = exit_price * (1.0 - slippage)
    fee = exit_fill * quantity * float(config["fees"]["sell_pct"]) / 100.0
    proceeds = exit_fill * quantity - fee
    original_qty = float(trade["quantity"])
    entry_fee_part = float(trade["entry_fee"]) * (
        quantity / original_qty if original_qty else 0.0)
    cost = float(trade["entry_fill"]) * quantity + entry_fee_part
    record = {
        "quantity": round(quantity, 8),
        "fraction_of_original": round(
            quantity / original_qty, 4) if original_qty else 0.0,
        "exit": exit_price, "exit_fill": round(exit_fill, 8),
        "exit_fee": round(fee, 6), "entry_fee_part": round(entry_fee_part, 6),
        "proceeds": round(proceeds, 6), "pnl": round(proceeds - cost, 6),
        "exit_reason": reason, "exit_at": now.isoformat()}
    challenge["account"]["cash"] = round(
        float(challenge["account"]["cash"]) + proceeds, 6)
    trade.setdefault("partial_exits", []).append(record)
    trade["remaining_quantity"] = round(
        float(trade.get("remaining_quantity", original_qty)) - quantity, 8)
    return record


def check_challenge_exit(challenge: dict, config: dict, *, price: float,
                         high: float | None = None,
                         low: float | None = None,
                         atr_value: float | None = None,
                         now: datetime) -> dict | None:
    """Stop/target/trailing/time-stop (4 ghantay) + partial ladder.

    DeepSeek partial exit ladder (config se on/off, default on):
    50% 1R par, 30% 2R par, baqi 20% trailing. Fees/slippage har
    hisay par lagti hai. Maujooda single target se farq yeh hai ke
    1R par aadha munafa band ho jata hai; baqi hissa target (agar
    2R se pehle aaye), trailing ya time-stop par band hota hai.
    Stop aur partial ek hi candle mein hon to mehfooz qaida: stop
    pehle (poora baqi hissa stop par). Partial-only natija
    {"partial": True, ...} ke saath wapas aata hai, trade khuli
    rehti hai; poori band trade par mukammal record aata hai jis
    ka pnl tamam hison ka kul hai.
    """
    trade = challenge.get("open_trade")
    if not trade:
        return None
    high = high if high is not None else price
    low = low if low is not None else price
    dcfg = config["dream"]
    partial_cfg = dcfg.get("partial_exit", {})
    ladder_on = bool(trade.get(
        "partial_exit_enabled", partial_cfg.get("enabled", False)))
    entry_fill = float(trade["entry_fill"])
    risk_dist = entry_fill - float(trade["stop"])
    # Trailing phase ya ladder ka aakhri 20%: stop sirf oopar jata hai.
    ladder_trailing = bool(ladder_on and trade.get("ladder_done_r")
                           and max(trade["ladder_done_r"]) >= 2.0)
    if (trade.get("trailing_stop") is not None or ladder_trailing) and atr_value:
        current = float(trade["trailing_stop"]
                        if trade.get("trailing_stop") is not None
                        else trade["stop"])
        candidate = high - float(dcfg["trailing_atr_multiplier"]) * atr_value
        if candidate > current:
            trade["trailing_stop"] = round(candidate, 8)
    effective_stop = float(trade["trailing_stop"]
                           if trade.get("trailing_stop") is not None
                           else trade["stop"])
    opened = datetime.fromisoformat(trade["opened_at"])
    held_hours = (now - opened).total_seconds() / 3600.0

    def close_remaining(exit_price: float, reason: str) -> dict:
        remaining = float(trade.get("remaining_quantity",
                                    trade["quantity"]))
        if remaining > 0:
            _sell_portion(challenge, trade, config, quantity=remaining,
                          exit_price=exit_price, reason=reason, now=now)
        partials = trade.get("partial_exits", [])
        pnl = sum(r["pnl"] for r in partials)
        last = partials[-1] if partials else {}
        closed = {**trade,
                  "exit": exit_price,
                  "exit_fill": last.get("exit_fill"),
                  "exit_fee": round(sum(r["exit_fee"] for r in partials), 6),
                  "exit_at": now.isoformat(), "exit_reason": reason,
                  "pnl": round(pnl, 6),
                  "outcome": "win" if pnl > 0 else (
                      "lose" if pnl < 0 else "breakeven"),
                  "intended_risk": trade.get("intended_risk",
                                             trade.get("risk_amount")),
                  "actual_risk": actual_risk_amount(trade, config),
                  "accounting_version": trade.get("accounting_version", 1),
                  "r_multiple": round(
                      pnl / actual_risk_amount(trade, config), 4)
                  if actual_risk_amount(trade, config) else 0.0,
                  "partial": False}
        challenge["open_trade"] = None
        challenge["closed_trades"].append(closed)
        bal = balance(challenge)
        challenge["peak_balance"] = max(
            float(challenge.get("peak_balance", bal)), bal)
        losses = consecutive_losses(challenge)
        if losses >= 2:
            # Claude sakht qaida: 2 haar ke baad din band. 3 haar par
            # kam az kam 6 ghantay bhi — jo waqt zyada door ho wohi.
            next_midnight = (now + timedelta(days=1)).replace(
                hour=0, minute=0, second=0, microsecond=0)
            until = next_midnight
            if losses >= 3:
                until = max(until, now + timedelta(hours=float(
                    dcfg["cooldown_after_3_losses_hours"])))
            challenge["cooldown_until"] = until.isoformat()
        return closed

    if low <= effective_stop:
        return close_remaining(
            effective_stop,
            "trailing-stop" if trade.get("trailing_stop") is not None
            else "stop-loss")

    partial_done_now = []
    if ladder_on and risk_dist > 0:
        done_r = list(trade.get("ladder_done_r", []))
        for level in partial_cfg.get("levels", []):
            r_level = float(level["r"])
            if r_level in done_r:
                continue
            level_price = entry_fill + r_level * risk_dist
            if high < level_price:
                break
            qty = float(trade["quantity"]) * float(level["fraction"])
            # Claude 2026-12-24: hissa min-notional se chhota ho to
            # asal market mein sale nahi hogi — partial simulate mat
            # karo, poora exit stop/target/time par hoga.
            if qty * level_price < float(
                    dcfg.get("min_notional_usdt", 0.0)):
                break
            qty = min(qty, float(trade.get(
                "remaining_quantity", trade["quantity"])))
            if qty <= 0:
                break
            record = _sell_portion(
                challenge, trade, config, quantity=qty,
                exit_price=level_price,
                reason=f"partial {r_level:g}R "
                       f"({float(level['fraction']) * 100:.0f}%)",
                now=now)
            done_r.append(r_level)
            partial_done_now.append(record)
        trade["ladder_done_r"] = done_r

    remaining = float(trade.get("remaining_quantity", trade["quantity"]))
    if remaining <= 1e-12:
        return close_remaining(price, "partial ladder mukammal")
    # Fixed target: ladder ka aakhri 20% trailing par hai, is liye
    # target sirf tab band karta hai jab 2R ladder poora na hua ho.
    ladder_complete = bool(ladder_on and trade.get("ladder_done_r")
                           and max(trade["ladder_done_r"]) >= 2.0)
    if high >= float(trade["target"]) and not ladder_complete:
        return close_remaining(float(trade["target"]), "target")
    if held_hours >= float(dcfg["time_stop_hours"]):
        return close_remaining(price, f"time-stop ({held_hours:.1f} ghantay)")
    if partial_done_now:
        return {"partial": True, "symbol": trade["symbol"],
                "partial_exits": partial_done_now,
                "remaining_quantity": remaining,
                "realized_pnl": round(
                    sum(r["pnl"] for r in trade["partial_exits"]), 6),
                "exit_reason": partial_done_now[-1]["exit_reason"]}
    return None


def challenge_stats(challenge: dict, config: dict,
                    now: datetime | None = None) -> dict:
    closed = challenge["closed_trades"]
    wins = [t for t in closed if t["outcome"] == "win"]
    losses = [t for t in closed if t["outcome"] == "lose"]
    breakeven = [t for t in closed if t["outcome"] == "breakeven"]
    total_pnl = sum(t["pnl"] for t in closed)
    gross_win = sum(t["pnl"] for t in wins)
    gross_loss = abs(sum(t["pnl"] for t in losses))
    bal = balance(challenge)
    peak = max(float(challenge.get("peak_balance", bal)), bal)
    # Max drawdown band trades ki equity curve se
    equity = float(challenge["account"]["initial_capital"])
    run_peak, max_dd = equity, 0.0
    for trade in closed:
        equity += trade["pnl"]
        run_peak = max(run_peak, equity)
        if run_peak > 0:
            max_dd = max(max_dd, (run_peak - equity) / run_peak * 100.0)
    target = float(config["dream"]["target_capital"])
    # DeepSeek nazariya: asal paimana account kitne din zinda rehta hai.
    created_raw = challenge["account"].get("created")
    age_days = None
    if created_raw:
        try:
            created = datetime.fromisoformat(str(created_raw))
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            moment = now or datetime.now(timezone.utc)
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            age_days = round(max(
                0.0, (moment - created).total_seconds() / 86400.0), 2)
        except ValueError:
            age_days = None
    halt_balance = float(config["dream"].get("halt_balance_usdt", 8.0))
    alive = bal > halt_balance and bal < target
    status = ("target_poora" if bal >= target else
              "zinda" if alive else "halt (balance hadd par)")
    return {
        "age_days": age_days, "alive": alive, "alive_status": status,
        "balance": bal, "cash": float(challenge["account"]["cash"]),
        "phase": phase_for(bal, config),
        "closed_trades": len(closed), "win": len(wins),
        "lose": len(losses), "breakeven": len(breakeven),
        "win_ratio_pct": round(len(wins) / len(closed) * 100, 2) if closed else None,
        "avg_win": round(gross_win / len(wins), 4) if wins else None,
        "avg_loss": round(-gross_loss / len(losses), 4) if losses else None,
        "expectancy_per_trade": round(total_pnl / len(closed), 4) if closed else None,
        "expectancy_r": (round(sum(t["r_multiple"] for t in closed) / len(closed), 4)
                         if closed else None),
        "total_pnl": round(total_pnl, 4),
        "profit_factor": (round(gross_win / gross_loss, 3)
                          if gross_loss > 0 else None),
        "max_drawdown_pct": round(max_dd, 2),
        "peak_balance": peak,
        "distance_to_target": round(target - bal, 4),
        "progress_pct": round(bal / target * 100, 2),
        "open_trade": challenge.get("open_trade"),
        "cooldown_until": challenge.get("cooldown_until"),
    }


# --- Self-learning weights (sirf shadow, hadd ke andar) --------------

def load_weights(path: str | Path, config: dict) -> dict:
    path = Path(path)
    if path.exists():
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh)
        data.setdefault("weights", dict(config["dream"]["weights"]))
        data.setdefault("log", [])
        if set(data["weights"]) != set(config["dream"]["weights"]):
            # Purana 4-layer khaaka Blueprint 5-component mein badla
            # gaya hai; purani weights ka koi band trade saboot nahi
            # tha, is liye blueprint weights se nayi shuruaat, log ke saath.
            data["log"].append({
                "note": "weights khaaka Blueprint V1.0 mein migrate hua "
                        "(trend 25/momentum 20/volume 20/structure 20/"
                        "volatility 15); purani weights mehfooz nahi ki "
                        "gayin kyunke band shadow trade koi nahi thi",
                "before": data["weights"]})
            data["weights"] = dict(config["dream"]["weights"])
        return data
    return {"weights": dict(config["dream"]["weights"]), "log": [],
            "warning": ("Weights sirf shadow score mein badaltay hain, "
                        "live qawaid nahi. Overfitting ka khatra hai — "
                        "chhoti tabdeeli, hadd ke andar, wajah ke saath.")}


def update_weights_after_trade(weights_data: dict, closed_trade: dict,
                               config: dict) -> dict:
    """Band shadow trade ke baad layer weights ki tajweez + chhoti tabdeeli.

    Jeet par woh layer mazboot jis ka score zyada tha, haar par woh
    layer kamzor jis ne dhoka diya — lekin tabdeeli hadd (max_step)
    ke andar aur sirf shadow score ke liye. Live checklist is se
    bilkul nahi badalti.
    """
    bounds = config["dream"]["weight_bounds"]
    weights = dict(weights_data["weights"])
    layers = closed_trade.get("layers") or {}
    if not layers:
        return weights_data
    layer_max = closed_trade.get("layer_max") or config["dream"]["weights"]
    ratios = {k: (layers.get(k, 0) / layer_max[k] if layer_max.get(k) else 0)
              for k in weights}
    strongest = max(ratios, key=ratios.get)
    weakest = min(ratios, key=ratios.get)
    step = float(bounds["max_step"])
    before = dict(weights)
    if closed_trade["outcome"] == "win":
        weights[strongest] = min(float(bounds["max"]), weights[strongest] + step)
        weights[weakest] = max(float(bounds["min"]), weights[weakest] - step)
        reason = f"jeet: {strongest} layer mazboot, {weakest} kamzor"
    elif closed_trade["outcome"] == "lose":
        weights[strongest] = max(float(bounds["min"]), weights[strongest] - step)
        weights[weakest] = min(float(bounds["max"]), weights[weakest] + step)
        reason = f"haar: {strongest} layer ne dhoka diya, {weakest} ko wazan do"
    else:
        reason = "breakeven: weights barqarar"
    # Kul 100 par renormalize
    total = sum(weights.values()) or 100.0
    weights = {k: round(v / total * 100.0, 2) for k, v in weights.items()}
    weights_data["weights"] = weights
    weights_data.setdefault("log", []).append({
        "at": closed_trade.get("exit_at"), "symbol": closed_trade.get("symbol"),
        "outcome": closed_trade.get("outcome"), "reason": reason,
        "before": before, "after": weights,
        "note": "sirf shadow score; live qawaid nahi badlay"})
    return weights_data
