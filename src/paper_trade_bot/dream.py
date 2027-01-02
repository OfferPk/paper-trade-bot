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
from .diagnostics import virtual_be_partial_1r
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
    volume_current: float | None = None
    volume_avg20: float | None = None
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
    # Chief hukm 2026-12-26 short/long: simt diagnostic hai —
    # challenge spot long qaida proof-lock par barqarar hai, short
    # trade challenge mein nahi khulti; short simt leverage/wallet
    # shadow mein chalti hai. short_stop/target mirror faasla hai.
    direction: str = "long"
    short_stop: float = 0.0
    short_target: float = 0.0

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
                f"({layers}) regime {self.regime} simt {self.direction} qeemat {self.price:.4f} "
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
                          ("profit_cost", "expected profit"),
                          ("stop_cap", "stop-cap")):
        if needle in joined:
            tags.append(label)
    return tags


# ChatGPT 2026-12-24 23:56 diagnostic (SHADOW/EXPERIMENTAL sirf):
# IDs, capacity ranking, friction components, universe audit aur
# Signal Quality Decay — koi live qaida (80+, 0.20R, checklist,
# 0.5% risk, capacity) nahi badalta.
def signal_ids(score: "DreamScore", experiment_id: str) -> dict:
    candle = score.candle_open_time_ms or 0
    return {
        "signal_id": f"{score.symbol}:{candle}",
        "event_id": f"scan:{candle}",
        "experiment_id": experiment_id,
        "shadow_label": "SHADOW/EXPERIMENTAL",
    }


def friction_components(breakdown: dict, config: dict) -> dict:
    """Entry/exit fee, spread, slippage alag (data na ho to None)."""
    fees = config.get("fees", {})
    stop_pct = breakdown.get("stop_distance_pct") or 0
    def _r(pct):
        return round(pct / stop_pct, 4) if stop_pct else None
    buy = float(fees.get("buy_pct", 0.0))
    sell = float(fees.get("sell_pct", 0.0))
    slip = float(fees.get("slippage_pct", 0.0))
    return {
        "entry_fee_pct": buy, "exit_fee_pct": sell,
        "entry_fee_r": _r(buy), "exit_fee_r": _r(sell),
        "spread_pct": breakdown.get("spread_pct"),
        "spread_note": breakdown.get("spread_note"),
        "slippage_pct_roundtrip": round(2 * slip, 4),
        "slippage_r": breakdown.get("slippage_r"),
        "market_impact_pct": None,
        "market_impact_note": "data nahi — andaza nahi lagaya",
        "total_roundtrip_pct": breakdown.get("total_cost_pct"),
        "total_friction_r": breakdown.get("friction_r"),
        "max_friction_r": breakdown.get("max_friction_r", 0.20),
    }


def rank_capacity_candidates(scores: list) -> dict:
    """Signal-waqt ki maloomat par ranking (future outcome kabhi nahi).

    Tartib: score zyada pehle, barabar ho to friction kam pehle.
    Sirf diagnostic — capacity hadd aur incumbent nahi badaltay.
    """
    ordered = sorted(scores, key=lambda s: (-s.total, s.friction_r,
                                             s.symbol))
    return {s.symbol: i + 1 for i, s in enumerate(ordered)}


def universe_audit(universe_info: dict, scored_symbols: list) -> dict:
    """160 universe mein scored/excluded ki wajah-ginti (bias jaanch)."""
    universe = [u["symbol"] for u in universe_info.get("universe", [])]
    scored = [s for s in scored_symbols if s in universe]
    not_scored = [s for s in universe if s not in scored_symbols]
    return {
        "universe_size": universe_info.get("universe_size", len(universe)),
        "deep_scored_count": len(scored_symbols),
        "universe_scored_count": len(scored),
        "not_deep_scored_count": len(not_scored),
        "not_deep_scored_reason": "light_scan_not_selected_for_deep_score",
        "liquidity_rejected": universe_info.get("rejected"),
        "note": "data-missing aur kamzor signal alag cheezein hain; "
                "denominator 43 scored aur 160 universe alag rakho",
    }


def build_sqd_record(score: "DreamScore", now: datetime) -> dict | None:
    """Signal Quality Decay: asal 80+ signal immutable, baad ki
    readings alag diagnostic list mein (entry qaida nahi badalta)."""
    if score.total < 80:
        return None
    return {
        **signal_ids(score, "signal_quality_decay"),
        "symbol": score.symbol, "recorded_at": now.isoformat(),
        "original_score": score.total, "original_price": score.price,
        "regime": score.regime, "immutable": True,
        "readings": [], "horizons_hours": [1, 4, 24],
        "status": "tracking",
    }


# ChatGPT 2026-12-25 01:56 diagnostic (SHADOW/DIAGNOSTIC sirf):
# scout-volume rejected 80+ alag bucket, score calibration
# INSUFFICIENT_DATA label, market-event attribution. Koi live qaida
# (80+, scout volume gate, friction 0.20R, checklist) nahi badalta.
SCOUT_VOLUME_BUCKET = "SCOUT_VOLUME_REJECTED_80_PLUS"
CALIBRATION_THRESHOLDS = ((300, "better_validation"),
                          (200, "strong_calibration"),
                          (100, "initial_calibration"),
                          (30, "initial_signal"))



def raw_signal_fields(score, config):
    """Claude 2026-12-25 06:56 diagnostic: raw signal fields abhi
    mehfooz karo, baad mein dobara nahi ban sakenge. Spread data na
    ho to None, andaza nahi."""
    fb = score.friction_breakdown or {}
    return {"coin": score.symbol, "kind": score.kind,
            "candle_open_time_ms": score.candle_open_time_ms,
            "regime": score.regime, "score": score.total,
            "score_layers": dict(score.layers),
            "score_layer_max": dict(score.layer_max),
            "volume_current": getattr(score, "volume_current", None),
            "volume_avg20": getattr(score, "volume_avg20", None),
            "volume_ratio": score.volume_ratio_value,
            "spread_pct": fb.get("spread_pct"),
            "stop_distance_pct": fb.get("stop_distance_pct"),
            "gate_results": {"eligible": score.eligible,
                             "block_reasons": block_reasons(score)},
            "price_at_scan": score.price}


def build_scout_volume_control_record(score, config, now):
    """Claude 2026-12-25 06:56: 2+ volume wala HAR 80+ signal
    control group mein, capacity-blocked samet, usi simulation se
    resolve hoga — warna 30 control der tak poora nahi hoga."""
    if score.total < float(config["dream"].get("min_score", 80)):
        return None
    if (score.volume_ratio_value or 0) < float(
            config["dream"].get("scout_volume_min", 2.0)):
        return None
    horizons = config["dream"].get("friction_logger", {}).get(
        "counterfactual_horizons_hours", [1, 4, 24])
    return {"bucket": "SCOUT_VOLUME_CONTROL_2PLUS",
            "symbol": score.symbol, "recorded_at": now.isoformat(),
            **signal_ids(score, "scout_volume_control"),
            "candle_open_time_ms": score.candle_open_time_ms,
            "score": score.total, "volume_group": "2+",
            "price_at_scan": score.price,
            "observed_volume_ratio": score.volume_ratio_value,
            "raw_signal": raw_signal_fields(score, config),
            "resolve_rule": {"entry": "signal ke baad pehli dastyab qeemat",
                             "candles": "band 5m tarteeb se",
                             "time_stop_hours": 4,
                             "data_gap_after_hours": 5},
            "horizons": {str(h): None for h in horizons},
            "status": "tracking",
            "claude_review": {"decision_min_resolved": 100,
                              "decision_min_weeks": 4,
                              "control_2plus_min": 30}}


def vol_band(ratio):
    """Gemini 2026-12-25 10:56 diagnostic sub-band; gate 2.0 barqarar,
    1.5-2.0 sirf alag saboot hai, qaida nahi badalta."""
    r = float(ratio or 0)
    if r < 0.5:
        return "lt_0.5"
    if r < 1.0:
        return "0.5_to_1.0"
    if r < 1.5:
        return "1.0_to_1.5"
    if r < 1.8:
        return "1.5_to_1.8"
    if r < 2.0:
        # Gemini 2026-12-25 20:56: near-miss band alag, gate 2.0 barqarar
        return "1.8_to_2.0"
    return "2plus"


def counterfactual_data_quality(records):
    """data_gap hamesha ginna hai (survivorship bias rokna):
    rate aur wajah ki taqseem, win/lose denominator se alag."""
    total = len(records)
    gaps = [r for r in records if r.get("data_gap")]
    reasons = {}
    for r in gaps:
        reason = r.get("data_gap_reason") or "unspecified_legacy"
        reasons[reason] = reasons.get(reason, 0) + 1
    return {"records": total, "data_gap": len(gaps),
            "data_gap_rate": round(len(gaps) / total, 4) if total else None,
            "data_gap_reasons": reasons}


def scout_volume_bucket_counts(challenge):
    """Report ginti: records ke saath resolved aur data_gap bhi."""
    out = {}
    for key in ("scout_volume_rejected_log", "scout_volume_control_log"):
        log = challenge.get(key, [])
        out[key] = {"records": len(log),
                    "resolved": sum(1 for r in log
                                    if r.get("status") == "resolved"),
                    "data_gap": sum(1 for r in log if r.get("data_gap"))}
    return out


TERMINAL_OUTCOME_STATUSES = {"resolved", "closed", "expired_no_fill"}


def outcome_state(record):
    """Claude 2026-12-25 20:56: ek hi outcome khata.

    Health aur registry dono yahi bulayein taake pullback jaisa
    0-bamuqabla-70 farq na bane (health sirf status='resolved'
    gin raha tha, registry closed/expired_no_fill bhi).
    'filled' akela resolved nahi; sirf terminal status ya
    seq_status='resolved' resolved hai. Record badla nahi jata.
    """
    status = record.get("status")
    seq = record.get("seq_status")
    if status in TERMINAL_OUTCOME_STATUSES:
        return {"state": "resolved", "basis": f"status:{status}"}
    if seq == "resolved":
        return {"state": "resolved", "basis": "seq_status:resolved"}
    if seq == "data_gap_retry" or record.get("data_gap"):
        return {"state": "data_gap", "basis": "seq_status/data_gap"}
    return {"state": "open", "basis": f"status:{status}"}


def resolver_health(challenge):
    """Gemini 2026-12-25 11:56 diagnostic: har hourly report mein
    CF total/resolved/data_gap/open exact ginti. Sirf diagnostic,
    qaida nahi badalta; data_gap denominator se alag dikhta hai."""
    out = {}
    for key in ("rejected_counterfactual_log", "capacity_blocked_log",
                "scout_volume_rejected_log", "friction_pullback_log"):
        log = challenge.get(key, []) or []
        status_resolved = sum(1 for r in log
                              if r.get("status") == "resolved")
        seq_resolved = sum(1 for r in log
                           if r.get("seq_status") == "resolved")
        both = sum(1 for r in log if r.get("status") == "resolved"
                   and r.get("seq_status") == "resolved")
        # Claude 20:56: resolved/open/gap ek hi outcome_state se,
        # registry bhi yahi istemal karta hai.
        resolved = sum(1 for r in log
                       if outcome_state(r)["state"] == "resolved")
        gaps = sum(1 for r in log
                   if outcome_state(r)["state"] == "data_gap")
        # Gemini 19:56: status (legacy horizon) aur seq_status
        # (sequential) alag resolver hain; union ke saath dono alag
        # ginno taake 50 vs 6 jaisa farq ghalat sample na banay.
        # Claude 2026-12-25 22:56: resolved_by breakdown lazmi hai.
        # status='resolved' legacy horizon (1/4/24h price move) hai,
        # sequential stop/target/time-stop NAHI — is liye horizon_only
        # alag ginna hai taake gate faisla ghalat sample par na ho.
        # pullback closed/expired_no_fill = pullback_sim. Unknown
        # resolved test fail samjha jayega (diagnostics invariant).
        resolved_by = {"status_horizon": 0, "seq": 0,
                       "pullback_sim": 0, "unknown": 0}
        for r in log:
            if outcome_state(r)["state"] != "resolved":
                continue
            if r.get("seq_status") == "resolved":
                resolved_by["seq"] += 1
            elif r.get("status") in ("closed", "expired_no_fill"):
                resolved_by["pullback_sim"] += 1
            elif r.get("status") == "resolved":
                resolved_by["status_horizon"] += 1
            else:
                resolved_by["unknown"] += 1
        out[key] = {"total": len(log), "resolved": resolved,
                    "status_resolved": status_resolved,
                    "seq_resolved": seq_resolved,
                    "resolved_both": both,
                    "resolved_by": resolved_by,
                    "horizon_only_resolved":
                        resolved_by["status_horizon"],
                    "sequential_resolved": resolved_by["seq"],
                    "integrity_mismatch": bool(
                        resolved != sum(
                            1 for r in log
                            if r.get("status")
                            in TERMINAL_OUTCOME_STATUSES
                            or r.get("seq_status") == "resolved")),
                    # Gemini 2026-12-25 20:56: persisted status hi
                    # verified floor hai; seq se farq SYNC_ERROR nishan,
                    # gate faisla seq ginti par nahi hoga jab tak hum-aahang na ho.
                    "verified_floor_resolved": status_resolved,
                    "resolution_sync_error": bool(
                        seq_resolved != status_resolved),
                    "data_gap": gaps,
                    "open": max(0, len(log) - resolved - gaps)}
    return out


def giveback_record(trade, exit_price):
    """Claude 2026-12-25 06:56 diagnostic: MFE se exit tak giveback.
    Qaida nahi badalta; pehli nazar 30 band, faisla 100 + 4 hafte."""
    entry = float(trade.get("entry_fill", trade.get("entry", 0)) or 0)
    stop = float(trade.get("stop", entry) or entry)
    risk = entry - stop
    mfe = trade.get("mfe_r_v2", trade.get("mfe_r"))
    exit_r = round((float(exit_price) - entry) / risk, 4) if risk > 0 else None
    return {"mfe_price_r": mfe, "exit_price_r": exit_r,
            "giveback_r": (round(float(mfe) - exit_r, 4)
                           if mfe is not None and exit_r is not None
                           else None),
            "time_to_mfe": trade.get("mfe_at"),
            "giveback_basis": "price_R"}


def build_scout_volume_rejected_record(score, config, now):
    """80+ lekin scout volume gate par ruka setup, alag bucket.

    Gate ki predictive value naapna hai, gate naram karna nahi.
    Faisla hadd: 30 initial, 100 first review, 200 strong, 300
    research decision; kam az kam 8 haftay (ChatGPT 01:56).
    """
    if score.total < float(config["dream"].get("min_score", 80)):
        return None
    if score.eligible or "scout_volume" not in block_reasons(score):
        return None
    required = float(config["dream"].get("scout_volume_min", 2.0))
    horizons = config["dream"].get("friction_logger", {}).get(
        "counterfactual_horizons_hours", [1, 4, 24])
    return {"bucket": SCOUT_VOLUME_BUCKET, "symbol": score.symbol,
            "recorded_at": now.isoformat(),
            **signal_ids(score, "scout_volume_rejected"),
            "candle_open_time_ms": score.candle_open_time_ms,
            "score": score.total, "score_bucket": score_bucket(score.total),
            "regime": score.regime, "price_at_scan": score.price,
            "required_volume_ratio": required,
            "observed_volume_ratio": score.volume_ratio_value,
            # Claude 2026-12-25 02:56 diagnostic: volume group aur
            # stop-cap saaf nishan; record delete nahi hota.
            "volume_group": ("<1" if (score.volume_ratio_value or 0) < 1
                             else "1-2" if (score.volume_ratio_value or 0) < 2
                             else "2+"),
            "vol_band": vol_band(score.volume_ratio_value),
            "stop_distance_pct": (score.friction_breakdown or {}).get(
                "stop_distance_pct"),
            "overextension": overextension_tags(score),
            "stop_cap_pass": (
                (score.friction_breakdown or {}).get(
                    "stop_distance_pct") is not None
                and float(score.friction_breakdown["stop_distance_pct"])
                <= float(config["dream"].get("max_stop_distance_pct", 3.5))),
            "resolve_rule": {"entry": "signal ke baad pehli dastyab qeemat",
                             "candles": "band 5m tarteeb se",
                             "time_stop_hours": 4,
                             "data_gap_after_hours": 5},
            "claude_review": {"health_check_resolved": 30,
                              "decision_min_resolved": 100,
                              "decision_min_weeks": 4,
                              "control_2plus_min": 30},
            "raw_signal": raw_signal_fields(score, config),
            "rejection_reason": "scout_volume",
            # ChatGPT 2026-12-25 03:56 diagnostic: sub-band aur
            # gate attribution — ek signal, ek rejection ginti,
            # tamam wajahen record (gate 2x barqarar).
            "volume_sub_band": volume_sub_band(score.volume_ratio_value),
            "primary_rejection_reason": "scout_volume",
            "all_rejection_reasons": block_reasons(score),
            "friction_components": friction_components(
                score.friction_breakdown, config),
            # Gemini hourly 2026-12-25 15:56 diagnostic: passive
            # friction_band + stop_distance_pct tag, gate barqarar.
            "friction_band": friction_band_1156(
                (score.friction_breakdown or {}).get("friction_r")),
            "stop_distance_pct": (score.friction_breakdown or {}).get(
                "stop_distance_pct"),
            "overextension": overextension_tags(score),
            "horizons": {str(h): None for h in horizons},
            # ChatGPT 2026-12-25 05:56: counterfactual status alag,
            # candle touch automatic fill nahi; volume lookback
            # versioned config se, data na ho to None (andaza nahi).
            "data_version": DIAGNOSTIC_DATA_VERSION,
            "volume_ratio_at_signal": score.volume_ratio_value,
            "volume_lookback_start": None,
            "volume_lookback_end": None,
            "volume_source_ts": score.fetched_at or None,
            "scout_threshold": required,
            "regime_at_signal": score.regime,
            "btc_correlation_at_signal": None,
            "counterfactual_1h_status": "PENDING",
            "counterfactual_4h_status": "PENDING",
            "counterfactual_24h_status": "PENDING",
            "hypothetical_fill_status": None,
            "hypothetical_net_r": None,
            "candle_touch_is_fill": False,
            "status": "tracking",
            "review_thresholds": {"initial": 30, "first_review": 100,
                                  "strong_review": 200,
                                  "research_decision": 300,
                                  "min_weeks": 8}}


def score_calibration_report(records):
    """Bucket calibration: sirf resolved, deduped observations.

    30 se kam resolved par INSUFFICIENT_DATA — zero performance
    kabhi nahi likha jayega (ChatGPT 01:56). Win rate akela nahi:
    net expectancy R, avg win/loss R, profit factor bhi.
    """
    buckets = ["90+", "85-89", "80-84", "70-79", "60-69", "60-"]
    seen, grouped = set(), {b: [] for b in buckets}
    for rec in records:
        if rec.get("status") != "resolved":
            continue
        key = rec.get("signal_id") or (
            f"{rec.get('symbol')}:{rec.get('candle_open_time_ms')}")
        if key in seen:
            continue
        seen.add(key)
        bucket = rec.get("score_bucket") or score_bucket(
            float(rec.get("score", 0)))
        if bucket in grouped and rec.get("net_r") is not None:
            grouped[bucket].append(float(rec["net_r"]))
    report = {}
    for bucket in buckets:
        values = grouped[bucket]
        n = len(values)
        stage = "INSUFFICIENT_DATA"
        for threshold, label in CALIBRATION_THRESHOLDS:
            if n >= threshold:
                stage = label
                break
        wins = [v for v in values if v > 0]
        losses = [v for v in values if v < 0]
        report[bucket] = {
            "resolved_independent": n, "stage": stage,
            "net_expectancy_r": round(sum(values) / n, 4) if n else None,
            "avg_win_r": round(sum(wins) / len(wins), 4) if wins else None,
            "avg_loss_r": (round(sum(losses) / len(losses), 4)
                           if losses else None),
            "profit_factor": (round(sum(wins) / abs(sum(losses)), 4)
                              if wins and losses else None),
            "min_weeks": 8}
    return report


def market_event_attribution(records):
    """Ek market event ke kai coin signals ek event ginna.

    Original records kabhi overwrite nahi hotay; sirf ginti ka
    diagnostic khulasa banta hai (ChatGPT 01:56). Event pehchan
    event_id, warna band candle open time.
    """
    events, seen_signals = {}, set()
    for rec in records:
        signal_id = rec.get("signal_id") or (
            f"{rec.get('symbol')}:{rec.get('candle_open_time_ms')}")
        if signal_id in seen_signals:
            continue
        seen_signals.add(signal_id)
        event_id = rec.get("event_id") or (
            f"scan:{rec.get('candle_open_time_ms')}")
        event = events.setdefault(event_id, {"event_id": event_id,
                                             "symbols": [],
                                             "signal_ids": []})
        event["symbols"].append(rec.get("symbol"))
        event["signal_ids"].append(signal_id)
    return {"unique_signals": len(seen_signals),
            "unique_market_events": len(events),
            "events": sorted(events.values(),
                             key=lambda e: e["event_id"]),
            "note": "correlated signals independent experiments nahi; "
                    "100 initial events, 200-300 behtar validation, "
                    "kam az kam 3 regimes"}


# ChatGPT 2026-12-25 03:56 diagnostic (SHADOW/DIAGNOSTIC sirf):
# volume sub-bands, Gate Attribution Matrix, signal/event/rejection/
# trade ginti alag. Koi qaida (80+, scout 2x, friction 0.20R,
# choppy, checklist) nahi badalta. 50x/100x freeze tajweez Chief ke
# leverage-shadow hukm se takrati hai — implement nahi, note sirf.
def volume_sub_band(ratio):
    """A <0.5, B 0.5-0.99, C 1.0-1.49, D 1.5-<2.0, 2+ gate pass."""
    if ratio is None:
        return None
    r = float(ratio)
    if r < 0.5:
        return "A_<0.5"
    if r < 1.0:
        return "B_0.5-0.99"
    if r < 1.5:
        return "C_1.0-1.49"
    if r < 2.0:
        return "D_1.5-<2.0"
    return "2+_gate_pass"


SUB_BAND_REVIEW = {"initial_observation": {"resolved_events": 20,
                                           "min_weeks": 4},
                   "initial_comparison": {"resolved_events": 30,
                                          "min_weeks": 8},
                   "first_serious_review": {"resolved_events": 50,
                                            "min_weeks": 12},
                   "strong_validation": {"resolved_events": 100,
                                         "min_weeks": 12},
                   "insufficient_below": 30,
                   "note": "12 haftay baad sub-band mein 30 se kam "
                           "independent resolved hon to muqabla "
                           "faisla nahi, INSUFFICIENT_DATA"}


def gate_attribution_matrix(records):
    """Har rejected signal ek rejection ginti, tamam wajahen alag.

    Primary = pehli decisive wajah, all = tamam failed gates.
    Category jaiza: 50 unique resolved initial, 100 strong;
    pehlay 8 haftay, review 12 haftay. Data quality: 5% se zyada
    unresolved timestamp/duplicate/unverifiable ho to strategy
    natija nahi (ChatGPT 03:56).
    """
    seen, primary, all_reasons = set(), {}, {}
    total = bad = 0
    for rec in records:
        total += 1
        sid = rec.get("signal_id") or (
            f"{rec.get('symbol')}:{rec.get('candle_open_time_ms')}")
        if sid in seen or not rec.get("recorded_at"):
            bad += 1
            if sid in seen:
                continue
        seen.add(sid)
        reasons = rec.get("all_rejection_reasons") or (
            [rec["rejection_reason"]] if rec.get("rejection_reason")
            else [])
        prim = rec.get("primary_rejection_reason") or (
            reasons[0] if reasons else "unknown")
        primary[prim] = primary.get(prim, 0) + 1
        for r in reasons:
            all_reasons[r] = all_reasons.get(r, 0) + 1
        if len(reasons) > 1:
            all_reasons["multiple_gate"] = (
                all_reasons.get("multiple_gate", 0) + 1)
    bad_pct = round(100 * bad / total, 2) if total else 0.0
    return {"unique_rejected_signals": len(seen),
            "primary_rejection_counts": primary,
            "all_rejection_reason_counts": all_reasons,
            "data_quality_bad_pct": bad_pct,
            "strategy_conclusion_allowed": bad_pct <= 5.0,
            "review": {"initial_resolved_per_category": 50,
                       "strong_resolved_per_category": 100,
                       "min_weeks": 8, "review_weeks": 12},
            "note": "ek signal ek rejection; wajahen kai ho sakti "
                    "hain, ginti nahi phoolti"}


def signal_event_counts(records, completed_trades=0):
    """signal_count, unique_event_count, rejection_count,
    completed_trade_count hamesha alag (ChatGPT 03:56)."""
    attribution = market_event_attribution(records)
    matrix = gate_attribution_matrix(records)
    return {"signal_count": attribution["unique_signals"],
            "unique_event_count": attribution["unique_market_events"],
            "rejection_count": matrix["unique_rejected_signals"],
            "completed_trade_count": completed_trades,
            "event_review": {"initial_events": 100,
                             "better_events": 200,
                             "strong_events": 300, "min_weeks": 8,
                             "clustering_accuracy_min_pct": 95}}


# ChatGPT 2026-12-25 05:56 diagnostic (SHADOW/DIAGNOSTIC sirf):
# IDDR divergence metric, append-only open-trade snapshot,
# gate-counterfactual export rows. Koi qaida (80+, scout 2x,
# choppy, friction 0.20R, checklist, 0.5% risk) nahi badalta;
# ChatGPT ne bhi koi QAIDA-TABDEELI tajweez nahi ki.
DIAGNOSTIC_DATA_VERSION = "chatgpt_2026-12-25_0556_v1"
DAILY_FAIL_REASONS = ("trend", "support", "confirmation", "stop", "fomo")


def intraday_daily_divergence(records):
    """IDDR = intraday bullish AND daily checklist FAIL / valid scans.

    Har record: scan_id, scan_ts, asset, intraday_macro_bullish,
    daily_<reason>_pass, daily_checklist_pass (0/1). Timestamp ya
    flag na ho to scan invalid (reproduce na ho to natija nahi).
    30 independent market events se pehle sirf descriptive metric;
    daily qaida override kabhi nahi (ChatGPT 05:56). DFC har wajah
    alag attribute hai, independent failed trade nahi.
    """
    valid, invalid, divergent = [], 0, 0
    fail_counts = {r: 0 for r in DAILY_FAIL_REASONS}
    events = set()
    for rec in records or []:
        flags = [rec.get("intraday_macro_bullish"),
                 rec.get("daily_checklist_pass")] + [
                     rec.get(f"daily_{r}_pass")
                     for r in DAILY_FAIL_REASONS]
        if (not rec.get("scan_ts") or not rec.get("asset")
                or any(f not in (0, 1, True, False) for f in flags)):
            invalid += 1
            continue
        valid.append(rec)
        events.add(rec.get("scan_id") or rec.get("scan_ts"))
        if rec["intraday_macro_bullish"] and not rec[
                "daily_checklist_pass"]:
            divergent += 1
        if not rec["daily_checklist_pass"]:
            for reason in DAILY_FAIL_REASONS:
                if not rec[f"daily_{reason}_pass"]:
                    fail_counts[reason] += 1
    n = len(valid)
    return {
        "valid_scans": n, "invalid_scans": invalid,
        "independent_market_events": len(events),
        "divergent_scans": divergent,
        "iddr_pct": round(100 * divergent / n, 2) if n else None,
        "daily_failure_composition_pct": {
            r: (round(100 * fail_counts[r] / n, 2) if n else None)
            for r in DAILY_FAIL_REASONS},
        "stage": ("descriptive_only" if len(events) < 30
                  else "initial_observation"),
        "min_independent_events": 30,
        "note": "IDDR daily checklist replace/override nahi karta"}


def diagnostic_snapshot_record(trade, snapshot_ts, *,
                               last_closed_1m_ts=None,
                               last_closed_5m_ts=None,
                               mark_price=None, mfe_r=None, mae_r=None,
                               spread_bps=None, slippage_bps=None,
                               fee_estimate=None, volume_ratio=None,
                               regime=None, btc_correlation=None):
    """Khuli shadow trade ka append-only snapshot (overwrite nahi).

    Candle close fill_ts se baad na ho to snapshot invalid;
    spread/slippage data na ho to None (andaza nahi). Har snapshot
    independent trade nahi hai (ChatGPT 05:56).
    """
    fill_ts = trade.get("opened_at")
    valid = True
    reasons = []
    for label, ts in (("1m", last_closed_1m_ts),
                      ("5m", last_closed_5m_ts)):
        if ts is not None and fill_ts is not None and str(ts) <= str(
                fill_ts):
            valid = False
            reasons.append(f"last_closed_{label}_ts fill_ts se "
                           "baad nahi")
    if snapshot_ts is None or fill_ts is None:
        valid = False
        reasons.append("timestamp missing")
    actual_risk = trade.get("actual_risk") or trade.get("risk_amount")
    unrealized = None
    if mark_price is not None and actual_risk:
        qty = float(trade.get("remaining_quantity",
                              trade.get("quantity", 0.0)))
        fill = float(trade.get("entry_fill", trade.get("entry", 0.0)))
        pnl = (float(mark_price) - fill) * qty - float(
            trade.get("entry_fee", 0.0))
        unrealized = round(pnl / float(actual_risk), 4)
    return {
        "data_version": DIAGNOSTIC_DATA_VERSION,
        "append_only": True, "independent_trade": False,
        "valid": valid, "invalid_reasons": reasons,
        "trade_id": trade.get("trade_id") or (
            f"{trade.get('symbol')}:{fill_ts}"),
        "signal_id": trade.get("signal_id"),
        "event_id": trade.get("event_id"),
        "symbol": trade.get("symbol"),
        "snapshot_ts": snapshot_ts,
        "last_closed_1m_ts": last_closed_1m_ts,
        "last_closed_5m_ts": last_closed_5m_ts,
        "entry_signal_ts": trade.get("signal_ts"),
        "fill_ts": fill_ts,
        "entry_price": trade.get("entry"),
        "fill_price": trade.get("entry_fill", trade.get("entry")),
        "stop_initial": trade.get("stop"),
        "target_initial": trade.get("target"),
        "planned_risk_usdt": trade.get("intended_risk"),
        "actual_risk_usdt": actual_risk,
        "mfe_r": mfe_r, "mae_r": mae_r,
        "mfe_mae_basis": MFE_MAE_BASIS_V2,
        "unrealized_net_r": unrealized,
        "spread_bps": spread_bps, "slippage_bps": slippage_bps,
        "fee_estimate": fee_estimate,
        "volume_ratio": volume_ratio, "regime": regime,
        "btc_correlation": btc_correlation}


def gate_counterfactual_export_rows(records):
    """Machine-readable gate counterfactual rows (CSV/JSONL tayyar).

    Har row: timestamp, event_id, data_version lazmi. Horizon
    status RESOLVED/PENDING/NO_FILL/INVALID_DATA alag; candle touch
    automatic fill nahi. Data completeness 95% se kam ho to
    performance natija rok do; category jaiza 50 resolved initial,
    100 strong, 8-12 haftay (ChatGPT 05:56).
    """
    rows, complete = [], 0
    for rec in records or []:
        horizons = rec.get("horizons") or {}
        statuses = {}
        for h in ("1", "4", "24"):
            value = horizons.get(h)
            if isinstance(value, dict) and value.get("status"):
                statuses[h] = value["status"]
            elif value is not None:
                statuses[h] = "RESOLVED"
            elif rec.get("status") == "invalid":
                statuses[h] = "INVALID_DATA"
            elif rec.get("hypothetical_fill_status") == "NO_FILL":
                statuses[h] = "NO_FILL"
            else:
                statuses[h] = "PENDING"
        row = {
            "timestamp": rec.get("recorded_at"),
            "event_id": rec.get("event_id"),
            "signal_id": rec.get("signal_id"),
            "data_version": DIAGNOSTIC_DATA_VERSION,
            "asset": rec.get("symbol"), "score": rec.get("score"),
            "score_bucket": rec.get("score_bucket"),
            "regime": rec.get("regime"),
            "primary_rejection_reason": rec.get(
                "primary_rejection_reason",
                rec.get("rejection_reason")),
            "all_rejection_reasons": rec.get(
                "all_rejection_reasons", []),
            "volume_ratio_at_signal": rec.get(
                "observed_volume_ratio"),
            "counterfactual_1h_status": statuses["1"],
            "counterfactual_4h_status": statuses["4"],
            "counterfactual_24h_status": statuses["24"],
            "hypothetical_fill_status": rec.get(
                "hypothetical_fill_status"),
            "hypothetical_net_r": rec.get("net_r"),
            "candle_touch_is_fill": False}
        if row["timestamp"] and row["event_id"] and row["signal_id"]:
            complete += 1
        rows.append(row)
    total = len(rows)
    completeness = round(100 * complete / total, 2) if total else None
    return {"rows": rows, "total": total,
            "data_completeness_pct": completeness,
            "performance_conclusion_allowed": (
                completeness is not None and completeness >= 95.0),
            "review": {"initial_resolved_per_category": 50,
                       "strong_resolved_per_category": 100,
                       "min_weeks": 8, "review_weeks": 12,
                       "insufficient_below_resolved": 30}}


# ChatGPT 2026-12-25 07:56 diagnostic: capacity/scout evidence
# reproducible banana hai, qaida (1-position cap, scout 2x) nahi
# badalna. QAIDA-TABDEELI proposals sirf note: scout 2x review tab
# jab har sub-band 100 independent resolved + 95% completeness/
# clustering + out-of-sample; capacity review tab jab 100
# independent capacity-blocked realistic counterfactual. Dono par
# Chief ki explicit approval lazmi, khud implement nahi.
CAPACITY_COUNTERFACTUAL_VERSION = "chatgpt_2026-12-25_0756_v1"
SCOUT_SUB_BANDS = ("A_<0.5", "B_0.5-0.99", "C_1.0-1.49",
                   "D_1.5-<2.0", "2+_gate_pass")


def _cohort_stats(records):
    """Resolved net-R stats; data na ho to INSUFFICIENT_DATA."""
    seen, rs, fills, no_fills = set(), [], 0, 0
    for rec in records or []:
        key = rec.get("event_id") or rec.get("signal_id")
        if key in seen:  # same event dobara nahi ginna
            continue
        seen.add(key)
        if rec.get("hypothetical_fill_status") == "NO_FILL":
            no_fills += 1
        elif rec.get("hypothetical_fill_status") == "FILLED":
            fills += 1
        net = rec.get("hypothetical_net_r", rec.get("net_r"))
        if rec.get("status") == "resolved" and net is not None:
            rs.append(float(net))
    n = len(rs)
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r < 0]
    return {"independent_events": len(seen), "resolved": n,
            "fill_count": fills, "no_fill_count": no_fills,
            "fill_rate": (round(fills / (fills + no_fills), 4)
                          if fills + no_fills else None),
            "avg_net_r": round(sum(rs) / n, 4) if n else None,
            "profit_factor": (round(sum(wins) / abs(sum(losses)), 4)
                              if losses else None),
            "stage": ("INSUFFICIENT_DATA" if n < 30 else
                      "exploratory_50" if n >= 50 else
                      "descriptive_30"),
            "strong_at_resolved": 100,
            "gate_change_allowed": False}


def scout_volume_cohort_report(rejected_records, control_records):
    """Sub-band cohort + 2x control, ek hi methodology (diagnostic).

    Delta-E sirf tab jab dono taraf resolved net-R ho; warna None,
    andaza nahi. 50/sub-band exploratory, 100 strong, 12 haftay par
    30 se kam resolved INSUFFICIENT_DATA (ChatGPT 07:56).
    """
    bands = {b: [] for b in SCOUT_SUB_BANDS}
    for rec in rejected_records or []:
        band = rec.get("volume_sub_band") or volume_sub_band(
            rec.get("observed_volume_ratio"))
        if band in bands:
            bands[band].append(rec)
    out = {b: _cohort_stats(rs) for b, rs in bands.items()}
    control = _cohort_stats(control_records)
    below = _cohort_stats(rejected_records)
    delta = None
    if below["avg_net_r"] is not None and control["avg_net_r"] is not None:
        delta = round(below["avg_net_r"] - control["avg_net_r"], 4)
    return {"sub_bands": out, "control_2plus": control,
            "below_2x": below, "delta_e_net_r": delta,
            "confidence_interval_95": None,
            "ci_note": "resolved net-R data ke baghair CI nahi",
            "review": {"exploratory_per_sub_band": 50,
                       "strong_per_sub_band": 100,
                       "observation_weeks": 8, "formal_review_weeks": 12,
                       "insufficient_below_resolved": 30,
                       "min_data_completeness_pct": 95,
                       "min_event_clustering_pct": 95},
            "gate_change_allowed": False}


def capacity_evidence_summary(records):
    """Capacity-blocked evidence ginti (opportunity cost, P&L nahi)."""
    stats = _cohort_stats(records)
    stats.update({"initial_comparison_resolved": 50,
                  "strong_validation_resolved": 100,
                  "min_data_completeness_pct": 95,
                  "min_event_clustering_pct": 95,
                  "actual_account_pnl": False,
                  "capacity_policy_change_allowed": False})
    return stats


def build_capacity_blocked_counterfactual(
        score: "DreamScore", config: dict, now: datetime,
        incumbent_symbol: str | None,
        capacity_rank: int | None = None) -> dict | None:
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
            **signal_ids(score, "capacity_ranking"),
            "capacity_rank_signal_time": capacity_rank,
            "candle_open_time_ms": score.candle_open_time_ms,
            "score": score.total, "score_bucket": score_bucket(score.total),
            "shadow_capped_score": score.shadow_capped_score,
            "layers": dict(score.layers), "regime": score.regime,
            "price_at_scan": score.price, "entry": score.entry,
            "stop": score.stop, "target": score.target,
            "friction_breakdown": score.friction_breakdown,
            "friction_components": friction_components(
                score.friction_breakdown, config),
            "block_reason": "capacity_cap",
            "incumbent_symbol": incumbent_symbol,
            # Gemini 2026-12-25 05:56 diagnostic pair logger:
            # incumbent badla nahi jata, sirf shadow muqabla
            "incumbent_challenger_pair": {
                "incumbent_symbol": incumbent_symbol,
                "challenger_symbol": score.symbol,
                "delta_r": None, "status": "pending_both_resolved",
                "formula": "challenger_R - incumbent_remaining_R "
                           "- extra_switch_cost_R",
                "rule_change_allowed": False},
            "htf_aligned": False,
            "htf_note": "HTF daily unconfirmed (1H macro label)",
            # ChatGPT 07:56: teen scenarios alag, simultaneous fill
            # assume nahi; planned risk signal waqt par freeze.
            "counterfactual_version": CAPACITY_COUNTERFACTUAL_VERSION,
            "primary_block_reason": "capacity_cap",
            "gate_results": {"eligible": True, "block_reasons": []},
            "capacity_at_signal": 1,
            "open_position_id": incumbent_symbol,
            "candidate_entry": score.entry,
            "candidate_stop": score.stop,
            "candidate_target": score.target,
            "initial_planned_risk_price": (
                round(float(score.entry) - float(score.stop), 10)
                if score.entry is not None and score.stop is not None
                else None),
            "hypothetical_fill_status": "PENDING",
            "hypothetical_fill_price": None,
            "hypothetical_fill_ts": None,
            "spread_bps": (score.friction_breakdown or {}).get(
                "spread_bps"),
            "slippage_bps": None, "fees": None,
            "outcome_1h_status": "PENDING",
            "outcome_4h_status": "PENDING",
            "outcome_24h_status": "PENDING",
            "gross_pnl_r": None, "hypothetical_net_r": None,
            "data_quality_status": "PENDING",
            "scenarios": {
                "A_signal_only": {"fill_claim": False,
                                  "status": "PENDING"},
                "B_realistic_hypothetical_fill": {
                    "status": "PENDING",
                    "no_fill_if_touch_without_evidence": True},
                "C_capacity_opportunity_cost": {
                    "incumbent_symbol": incumbent_symbol,
                    "challenger_symbol": score.symbol,
                    "simultaneous_execution_assumed": False,
                    "actual_account_pnl": False,
                    "status": "PENDING"}},
            "candle_touch_is_fill": False,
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
            **signal_ids(score, "rejected_counterfactual"),
            "candle_open_time_ms": score.candle_open_time_ms,
            "score": score.total, "score_bucket": score_bucket(score.total),
            "shadow_capped_score": score.shadow_capped_score,
            "layers": dict(score.layers),
            "friction_components": friction_components(
                score.friction_breakdown, config),
            # Gemini hourly 2026-12-25 15:56 diagnostic: passive
            # friction_band + stop_distance_pct tag, gate barqarar.
            "friction_band": friction_band_1156(
                (score.friction_breakdown or {}).get("friction_r")),
            "stop_distance_pct": (score.friction_breakdown or {}).get(
                "stop_distance_pct"),
            "overextension": overextension_tags(score),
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
            # Claude 2026-12-25 10:56 bug fix: scout control record
            # mein price_at_scan sirf raw_signal ke andar tha, poora
            # dream-scan KeyError par crash ho gaya aur scan save
            # nahi hua. Legacy record raw_signal se parho; qeemat
            # bilkul na ho to data_gap nishan, crash kabhi nahi.
            base = record.get("price_at_scan") or (
                record.get("raw_signal") or {}).get("price_at_scan")
            if base:
                record.setdefault("price_at_scan", base)
            else:
                record["data_gap"] = True
            record["horizons"][horizon] = {
                "price": price_now,
                "move_pct": round((price_now - base) / base * 100.0, 3)
                if base else None,
                "data_gap": not bool(base),
                "at": now.isoformat()}
    if all(v is not None for v in record.get("horizons", {}).values()):
        record["status"] = "resolved"
    return record


def validate_no_position_overlap(closed_trades, open_trade):
    """Claude 2026-12-25 10:56: nayi entry pichhli exit se pehle
    kabhi na ho. AERO exit_at 08:58 PKT, HYPE entry 08:58:27 PKT
    — overlap nahi tha, magar jaanch ab code mein hai. Backdated
    record mitaya nahi jata, invalid_backdated flag lagta hai."""
    if not open_trade or not closed_trades:
        return {"overlap": False, "checked": 0}
    entry_raw = (open_trade.get("entry_at")
                 or open_trade.get("opened_at"))
    if not entry_raw:
        return {"overlap": False, "checked": 0,
                "data_gap": "entry_at nahi"}
    entry = datetime.fromisoformat(entry_raw)
    worst = None
    for tr in closed_trades:
        if not tr.get("exit_at"):
            continue
        exit_at = datetime.fromisoformat(tr["exit_at"])
        if entry < exit_at:
            worst = {"symbol": tr.get("symbol"),
                     "exit_at": tr["exit_at"],
                     "entry_at": entry_raw,
                     "overlap_seconds": round(
                         (exit_at - entry).total_seconds(), 3)}
    if worst:
        open_trade["invalid_backdated"] = True
        open_trade["overlap_with"] = worst
    return {"overlap": bool(worst), "checked": len(closed_trades),
            "detail": worst}


def safe_evaluate_counterfactual(record, price_now, now, quarantine):
    """Kharab diagnostic record quarantine mein, poora scan kabhi
    na giray (Claude 2026-12-25 10:56). Trade ledger pehle,
    diagnostics baad mein — yeh sirf diagnostic hifazat hai."""
    try:
        return evaluate_counterfactual(record, price_now, now)
    except Exception as exc:  # diagnostic hai, scan nahi rukna
        quarantine.append({
            "symbol": record.get("symbol"),
            "recorded_at": record.get("recorded_at"),
            "error": f"{type(exc).__name__}: {exc}",
            "at": now.isoformat()})
        record["quarantined"] = True
        return record


def mark_same_coin_resignal(record, open_symbol, existing_log):
    """Khuli position walay coin ka dobara signal challenger nahi
    (Claude 2026-12-25 10:56): same_coin_resignal +
    overlaps_position nishan, incumbent-challenger pairs se bahar;
    ek khuli position ke doran sirf pehla record primary."""
    if not open_symbol or record.get("symbol") != open_symbol:
        record.setdefault("same_coin_resignal", False)
        record.setdefault("overlaps_position", False)
        return record
    record["same_coin_resignal"] = True
    record["overlaps_position"] = True
    record["incumbent_challenger_pair"] = None
    prior = [r for r in existing_log
             if r.get("symbol") == open_symbol
             and r.get("overlaps_position")]
    record["primary_resignal"] = not prior
    return record


# --- Gemini Agent 1 hourly 2026-12-25 08:56 diagnostic -------------
# Qaida koi nahi badalta: counterfactual resolver pehle, naye record
# baad mein — warna 85 unresolved record sirf log bloat hain.

DAILY_CAP_COUNTERFACTUAL_REVIEW = {
    "horizons_minutes": [5, 15, 30],
    "decision_min_resolved_independent": 50,
    "decision_min_trading_days": 10,
    "dedupe": "ek coin ek ghanta ek record",
    "qaida_tabdeeli": ("rozana hadd (10 exits / 2.00 USDT nuqsan) "
                       "badalna sirf 50+ resolved independent records "
                       "par positive net expectancy ke baad, "
                       "Chief ki manzoori se"),
}

# 100x retire hadd QAIDA-TABDEELI note hai, khudkaar nahi: faisla
# Chief ka. 50x 20 band ya 20% drawdown tak jaari tajweez.
LEVERAGE_RETIRE_NOTE_0856 = {
    "100x_kill_switch": {"max_drawdown_pct": 20.0,
                         "balance_floor_usdt": 8.00,
                         "or_profit_factor_below": 0.50,
                         "at_closed_trades": 10},
    "50x_continue_until": {"closed_trades": 20,
                           "or_max_drawdown_pct": 20.0},
    "size_kam_nahi": "fee/slippage ratio size se nahi badalta",
    "label": "QAIDA-TABDEELI — Chief ki manzoori ke baghair nahi",
}


def build_daily_cap_blocked_scalp_record(symbol, sleeve, block_reason,
                                         entry_price, stop_price,
                                         target_price, est_cost_r,
                                         liq_price, now):
    """Rozana hadd par rukay scalp signal ka counterfactual record.

    5m scalp ke liye horizon 5/15/30 minute hain, 1H/4H nahi
    (Agent 1 red-team). Record sirf naap hai; hadd naram nahi hoti.
    """
    if block_reason not in ("daily_exit_cap", "daily_loss_cap"):
        raise ValueError("block_reason daily_exit_cap/daily_loss_cap ho")
    return {"symbol": symbol, "sleeve": sleeve,
            "block_reason": block_reason,
            "recorded_at": now.isoformat(),
            "entry_price": entry_price, "stop_price": stop_price,
            "target_price": target_price, "est_cost_r": est_cost_r,
            "liq_price": liq_price,
            "horizons_minutes": {str(m): None for m in
                                 DAILY_CAP_COUNTERFACTUAL_REVIEW[
                                     "horizons_minutes"]},
            "outcome_30m_r": None, "status": "tracking",
            "review": dict(DAILY_CAP_COUNTERFACTUAL_REVIEW),
            "shadow_only": True}


def resolve_counterfactual_sequential(record, candles, now,
                                      horizon_hours=4.0,
                                      round_trip_cost_r=0.0):
    """Band 1m/5m candles tartib se parkh kar counterfactual resolve.

    candles: dicts {open_time (datetime), high, low, close} band
    candles, tartib mein. Ek candle mein stop+target dono hon to
    stop pehle (SL-first tie-breaker). Horizon tak kuch na lage to
    time-stop horizon close par. Idempotent: resolved record
    dobara nahi badalta. Sirf diagnostic, qaida nahi badalta.
    """
    if record.get("status") == "resolved":
        return record
    entry = float(record.get("entry_price",
                             record.get("price_at_scan", 0)) or 0)
    stop = float(record.get("stop_price", 0) or 0)
    target = float(record.get("target_price", 0) or 0)
    risk = entry - stop
    if entry <= 0 or risk <= 0 or target <= entry:
        record["data_gap"] = "entry/stop/target adhoora"
        return record
    start = datetime.fromisoformat(record["recorded_at"])
    deadline = start + timedelta(hours=float(horizon_hours))
    mfe_r = mae_r = 0.0
    outcome = exit_price = None
    for candle in candles:
        opened = candle["open_time"]
        if opened < start or opened >= deadline:
            continue
        high, low = float(candle["high"]), float(candle["low"])
        mfe_r = max(mfe_r, (high - entry) / risk)
        mae_r = max(mae_r, (entry - low) / risk)
        if low <= stop:  # SL-first: dono lagein to stop ginna hai
            outcome, exit_price = "stop", stop
            break
        if high >= target:
            outcome, exit_price = "target", target
            break
    if outcome is None:
        if now < deadline:
            return record  # abhi tracking, waqt poora nahi hua
        usable = [c for c in candles
                  if start <= c["open_time"] < deadline]
        if not usable:
            record["data_gap"] = "horizon mein band candle nahi"
            return record
        outcome = "time_stop"
        exit_price = float(usable[-1]["close"])
    gross_r = (exit_price - entry) / risk
    record.update({
        "status": "resolved", "resolved_at": now.isoformat(),
        "resolve_basis": "sequential_closed_candles_sl_first",
        "outcome": outcome, "exit_price": exit_price,
        "gross_r": round(gross_r, 4),
        "net_r": round(gross_r - float(round_trip_cost_r), 4),
        "mfe_r": round(mfe_r, 4), "mae_r": round(mae_r, 4)})
    return record


# --- Gemini Agent 1 hourly 2026-12-25 09:56 diagnostic -------------
# Counterfactual resolver ko dream-scan ke aakhir mein jorna: sirf
# band candles, batch hadd, data_gap jhoota resolve nahi. Qaida
# (80+, scout 2x, friction 0.20R) koi nahi badalta.

def _counterfactual_levels(record):
    entry = float(record.get("entry_price", record.get("entry",
                    record.get("price_at_scan", 0))) or 0)
    stop = float(record.get("stop_price", record.get("stop", 0)) or 0)
    target = float(record.get("target_price",
                              record.get("target", 0)) or 0)
    derived = False
    if entry > 0 and stop <= 0:
        pct = float((record.get("friction_breakdown") or {}).get(
            "stop_distance_pct", 0) or 0)
        if pct <= 0:
            # Scout bucket mein stop_distance_pct top-level hai
            # (Claude 14:56 registry: scout bhi resolver mein).
            pct = float(record.get("stop_distance_pct", 0) or 0)
        if pct > 0:
            stop = entry * (1 - pct / 100.0)
            derived = True
    if entry > stop > 0 and target <= entry:
        target = entry + 1.5 * (entry - stop)
        derived = True
    return entry, stop, target, derived


def resolve_pending_counterfactuals(records, fetch_candles, now,
                                    batch_limit=15,
                                    horizon_hours=4.0):
    """Sab se puranay tracking records batch mein resolve karo.

    fetch_candles(symbol, start, end) band 1m candle dicts
    {open_time, high, low, close} deta hai. Chalti candle
    (open_time+60s > now) gira di jati hai. Horizon poora honay
    par coverage 90% se kam ho to data_gap_retry, jhoota
    time_stop nahi. Idempotent: resolved dobara nahi badalta.
    """
    pending = [r for r in records
               if r.get("status") != "resolved"
               and r.get("seq_status") not in (
                   "resolved", "quarantine_bad_record")]
    # Gemini 2026-12-25 12:56 audit: data_gap_retry record queue
    # ke sar par jam kar batch ko rok rahay thay (94 mein resolved
    # 0 ki asal wajah: sab se puranay 15 har run dobara attempt,
    # naye 79 kabhi batch mein aaye hi nahi). Ab fresh/tracking
    # pehle (purana pehle), data_gap_retry aakhir mein — record
    # delete nahi hota, sirf tartib badalti hai.
    pending.sort(key=lambda r: (
        1 if r.get("seq_status") == "data_gap_retry" else 0,
        r.get("recorded_at", "")))
    summary = {"attempted": 0, "resolved": 0, "data_gap": 0,
               "still_tracking": 0,
               "reasons": {"resolved": 0, "data_gap_schema": 0,
                           "data_gap_coverage": 0,
                           "not_expired_yet": 0,
                           "still_tracking": 0}}
    cache = {}
    for record in pending[:int(batch_limit)]:
        summary["attempted"] += 1
        entry, stop, target, derived = _counterfactual_levels(record)
        if entry <= 0 or stop <= 0 or stop >= entry:
            # Claude 14:56: bad_record retry nahi, quarantine.
            record["seq_status"] = "quarantine_bad_record"
            record["data_gap"] = "entry/stop adhoora"
            record["data_gap_reason"] = "schema_missing_price"
            record["gap_code"] = "bad_record"
            summary["data_gap"] += 1
            summary["reasons"]["data_gap_schema"] += 1
            record["resolve_attempts"] = int(
                record.get("resolve_attempts", 0)) + 1
            record["last_attempt_reason"] = "data_gap_schema"
            continue
        start = datetime.fromisoformat(record["recorded_at"])
        deadline = start + timedelta(hours=float(horizon_hours))
        key = record["symbol"]
        if key not in cache:
            try:
                cache[key] = fetch_candles(
                    key, start, min(now, deadline)) or []
            except Exception as exc:  # fetch fail = data gap, andaza nahi
                cache[key] = []
                record["fetch_error"] = type(exc).__name__
        candles = [c for c in cache[key]
                   if c["open_time"] + timedelta(seconds=60) <= now
                   and start <= c["open_time"] < deadline]
        if now >= deadline:
            expected = max(1, int((deadline - start).total_seconds()
                                  // 60))
            if len(candles) < 0.9 * expected:
                record["seq_status"] = "data_gap_retry"
                record["data_gap"] = (
                    f"coverage {len(candles)}/{expected} band 1m")
                record["data_gap_reason"] = (
                    "api_error" if record.get("fetch_error")
                    else "missing_bars")
                # Claude 14:56: gap code + maanga gaya range +
                # mila pehla/aakhri candle, taake wajah ginti se
                # aagay jaanchi ja sakay. permanent_gap sirf
                # dobara maang kar bhi na milnay par (abhi nahi).
                record["gap_code"] = gap_reason_code(
                    record, candles, start, deadline)
                record["gap_requested_start"] = start.isoformat()
                record["gap_requested_end"] = deadline.isoformat()
                record["gap_first_candle"] = (
                    candles[0]["open_time"].isoformat()
                    if candles else None)
                record["gap_last_candle"] = (
                    candles[-1]["open_time"].isoformat()
                    if candles else None)
                summary["data_gap"] += 1
                summary["reasons"]["data_gap_coverage"] += 1
                record["resolve_attempts"] = int(
                    record.get("resolve_attempts", 0)) + 1
                record["last_attempt_reason"] = "data_gap_coverage"
                continue
        view = dict(record, entry_price=entry, stop_price=stop,
                    target_price=target, status="tracking")
        cost_r = float((record.get("friction_breakdown") or {}).get(
            "friction_r", 0) or 0)
        resolve_counterfactual_sequential(
            view, candles, now, horizon_hours=horizon_hours,
            round_trip_cost_r=cost_r)
        if view.get("status") == "resolved":
            for field in ("resolved_at", "resolve_basis", "outcome",
                          "exit_price", "gross_r", "net_r", "mfe_r",
                          "mae_r"):
                record[field] = view.get(field)
            record["seq_status"] = "resolved"
            record["resolution_tf"] = "1m"
            record["levels_derived"] = derived
            summary["resolved"] += 1
            summary["reasons"]["resolved"] += 1
            record["resolve_attempts"] = int(
                record.get("resolve_attempts", 0)) + 1
            record["last_attempt_reason"] = "resolved"
        else:
            record["seq_status"] = "tracking"
            summary["still_tracking"] += 1
            reason = ("not_expired_yet" if now < deadline
                      else "still_tracking")
            summary["reasons"][reason] += 1
            record["resolve_attempts"] = int(
                record.get("resolve_attempts", 0)) + 1
            record["last_attempt_reason"] = reason
    return summary


def post_exit_continuation_record(trade, exit_price, realized_r):
    """Time-stop ke baad shadow nigrani ke fields (Agent 1 Q2).

    Band trade ke baad 4-8 ghantay dekhna hai ke target/stop lagta
    ya nahi; virtual partial (50% 0.75R/1.0R, baqi breakeven) sirf
    hisaab hai. Asal exit qaida nahi badalta.
    """
    giveback = giveback_record(trade, exit_price)
    return {**giveback, "realized_r": realized_r,
            "post_timestop_4h_r": None, "post_timestop_8h_r": None,
            "virtual_partial_r": None,
            "virtual_partial_rule": ("50% 0.75R ya 1.0R par, baqi "
                                     "breakeven stop — sirf shadow "
                                     "hisaab"),
            "continuation_basis": "post_exit_closed_1m5m_shadow"}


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
    # Gemini 19:56: stop-cap trade-level gate hai; score eligible
    # mein shamil karo taake HOME jaisa 7.692% stop wala coin
    # "gates-pass" na kahlaye aur account gate (din band) asal
    # wajah ko na chhupaye. Hadd wohi 3.5%, naram nahi hui.
    stop_pct_score = stop_dist / price * 100.0 if price else 999.0
    if stop_pct_score > float(dcfg.get("max_stop_distance_pct", 3.5)):
        eligible = False
        reasons.append(
            f"stop-cap {stop_pct_score:.3f}% hadd "
            f"{dcfg.get('max_stop_distance_pct', 3.5)}% se door — skip")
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
    _e20, _e50 = ema(ds1h.closes, 20), ema(ds1h.closes, 50)
    _direction = ("short" if _e20 is not None and _e50 is not None
                  and _e20 < _e50 else "long")
    # Claude report #38: challenge spot long-only hai. Short simt
    # sirf diagnostic/observation hai; long wali score/gates par
    # "tamam gates pass" keh kar long trade kholna bug hai.
    if _direction == "short" and eligible:
        eligible = False
        reasons.append(
            "simt short — challenge long-only, short sirf observation")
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
        volume_current=(ds1h.volumes[-1] if ds1h.volumes else None),
        volume_avg20=(round(sum(ds1h.volumes[-21:-1]) / 20.0, 6)
                      if len(ds1h.volumes) >= 21 else None),
        relative_strength=rs, distance_in_atr=support_dist_atr,
        signals=signals, source=ds1h.source, fetched_at=ds1h.fetched_at,
        candle_open_time_ms=ds1h.last.open_time_ms,
        direction=_direction,
        short_stop=round(price + stop_dist, 8),
        short_target=round(price - target_dist, 8),
        indicators={
            "obv": (round(obv_series(ds1h.closes, ds1h.volumes)[-1], 2)
                    if ds1h.closes else None),
            "macd_histogram": (round(macd(ds1h.closes, 12, 26, 9)["histogram"], 6)
                               if macd(ds1h.closes, 12, 26, 9) else None),
            "rsi": (round(rsi(ds1h.closes, 14), 2)
                    if rsi(ds1h.closes, 14) is not None else None),
            "rs_7d_pct": relative_strength(ds1h, btc_1h, lookback=168),
            "ema20_1h": (round(ema(ds1h.closes, 20), 8)
                         if ema(ds1h.closes, 20) is not None else None),
            "dist_24h_high_pct": (
                round((price - max(ds1h.highs[-24:]))
                      / max(ds1h.highs[-24:]) * 100.0, 4)
                if ds1h.highs else None),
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

def risk_cap_reason(risk_qty: float, cash_qty: float, cap_qty: float,
                    tier: str = "") -> str:
    """Gemini Agent 1 2026-12-25 13:56 diagnostic: intended risk
    cap se ghata to wajah record ho (RUNE intended 0.0991 actual
    0.0466). Sirf label hai, sizing qaida nahi badalta."""
    chosen = min(risk_qty, cash_qty, cap_qty)
    if chosen >= risk_qty * 0.999:
        return "none"
    if cap_qty <= cash_qty:
        return ("position_cap_tier_half"
                if tier in ("tier3", "candidate") else "position_cap")
    return "cash_cap"


MFE_MAE_BASIS_V2 = "post_entry_closed_1m5m_v2"
MFE_MAE_BASIS_LEGACY = "pre_fix_1h"


def _candle_open_dt(candle) -> datetime | None:
    ms = getattr(candle, "open_time_ms", None)
    if ms is None and isinstance(candle, dict):
        ms = candle.get("open_time_ms")
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)


def post_entry_mfe_mae(trade: dict, candles_1m, candles_5m,
                       now: datetime) -> dict:
    """Claude 2026-12-25 04:56: MFE/MAE sirf entry ke BAAD ki band
    candles se. Entry wala adhoora minute bahar; us ke baad 5m block
    ke aakhir tak band 1m candles (bridge), phir band 5m candles.
    Entry se pehle band 1H candle ka high/low kabhi nahi (AERO
    hours_open 0 par MFE 0.59R/MAE 0.84R wala bug). Exit candle mein
    stop aur target dono hon to exit_bar_ambiguous nishan, stop ke
    baad ka high MFE mein nahi gina jata (mehfooz: us candle ka
    high bahar). uncovered_seconds entry se pehli saaf candle ke
    shuru tak ka andha waqt hai."""
    opened = datetime.fromisoformat(trade["opened_at"])
    if opened.tzinfo is None:
        opened = opened.replace(tzinfo=timezone.utc)
    entry_fill = float(trade.get("entry_fill", trade["entry"]))
    risk_dist = entry_fill - float(trade["stop"])
    first_clean = opened.replace(second=0, microsecond=0) \
        + timedelta(minutes=1)
    # 5m block ki hadd jahan se 5m candles saaf istemal hongi
    block_start = first_clean.replace(
        minute=(first_clean.minute // 5) * 5)
    if block_start < first_clean:
        block_start += timedelta(minutes=5)
    used = []
    for candle in candles_1m or []:
        start = _candle_open_dt(candle)
        if start is None or start < first_clean or start >= block_start:
            continue
        if start + timedelta(minutes=1) > now:
            continue
        used.append(candle)
    for candle in candles_5m or []:
        start = _candle_open_dt(candle)
        if start is None or start < block_start:
            continue
        if start + timedelta(minutes=5) > now:
            continue
        used.append(candle)
    used.sort(key=lambda c: _candle_open_dt(c))
    mfe = mae = 0.0
    mfe_at = None
    ambiguous = False
    stop = float(trade["stop"])
    target = float(trade["target"])
    for candle in used:
        high = float(candle.high if not isinstance(candle, dict)
                     else candle["high"])
        low = float(candle.low if not isinstance(candle, dict)
                    else candle["low"])
        if risk_dist <= 0:
            break
        if low <= stop and high >= target:
            ambiguous = True
            mae = max(mae, (entry_fill - low) / risk_dist)
            break
        if (high - entry_fill) / risk_dist > mfe:
            mfe_at = _candle_open_dt(candle)
        mfe = max(mfe, (high - entry_fill) / risk_dist)
        mae = max(mae, (entry_fill - low) / risk_dist)
        if low <= stop or high >= target:
            break
    return {
        "mfe_r_v2": round(max(mfe, 0.0), 4),
        "mae_r_v2": round(max(mae, 0.0), 4),
        "mfe_mae_basis": MFE_MAE_BASIS_V2,
        "mfe_mae_unit": "price_R",
        "uncovered_seconds": int(
            (first_clean - opened).total_seconds()),
        "exit_bar_ambiguous": ambiguous,
        "mfe_mae_candles_used": len(used),
        "mfe_at": mfe_at.isoformat() if mfe_at else None,
    }


def flag_legacy_mfe_mae(trade: dict) -> dict:
    """Purana 1H-basis MFE/MAE mehfooz rakho, invalid flag lagao;
    nayi v2 values alag fields mein aayengi, mix kabhi nahi."""
    if trade.get("mfe_r") is not None and not trade.get(
            "mfe_mae_legacy"):
        trade["mfe_mae_legacy"] = {
            "mfe_r": trade.get("mfe_r"), "mae_r": trade.get("mae_r"),
            "basis": MFE_MAE_BASIS_LEGACY, "unit": "price_R",
            "invalid_pre_entry_contaminated": True}
    return trade


def open_challenge_trade(challenge: dict, score: DreamScore, config: dict,
                         *, now: datetime) -> dict:
    """80+ score par shadow trade — tamam risk sharaait ke saath."""
    dcfg = config["dream"]
    if getattr(score, "direction", "long") == "short":
        raise DreamError(
            "simt short hai — challenge long-only, short trade nahi khulti")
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
    _risk_cap_reason = risk_cap_reason(quantity, max_qty, cap_qty, tier)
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
    # Claude 2026-12-24 22:56: net RR fees/slippage ke baad (1.5 gross
    # asal mein ~1.16), exit_mode entry par tay (ladder sirf tab jab
    # 20% hissa min-notional ka ho: balance ~50 USDT 50% cap par).
    _sell_fee = float(config["fees"].get("sell_pct", 0.0)) / 100.0
    _win = quantity * (score.target * (1.0 - slippage) * (1.0 - _sell_fee)
                       - entry_fill) - fee
    net_rr = round(_win / actual_risk, 4) if actual_risk else 0.0
    exit_mode = "ladder" if bal >= 50.0 else "full"
    trade = {
        "symbol": score.symbol, "kind": score.kind, "tier": tier,
        "score": score.total,
        "layers": score.layers, "layer_max": score.layer_max,
        "indicators": score.indicators, "regime": score.regime,
        "signals": [s["strategy"] for s in score.signals],
        "entry": score.entry, "entry_fill": round(entry_fill, 8),
        "entry_price_basis": getattr(score, "entry_price_basis", "live_ticker"),
        "entry_price_source": getattr(score, "entry_price_source", None),
        "entry_price_at_pkt": getattr(score, "entry_price_at_pkt", None),
        "order_book_depth": getattr(score, "order_book_depth", None),
        "stop": score.stop, "target": score.target,
        "trailing_stop": score.stop if phase_for(bal, config) == "trailing" else None,
        "quantity": round(quantity, 8),
        "intended_risk": round(intended_risk, 6),
        "actual_risk": round(actual_risk, 6),
        "risk_amount": round(actual_risk, 6),
        "accounting_version": 2,
        "position_cap_applied": bool(actual_risk < intended_risk * 0.999),
        "risk_cap_reason": _risk_cap_reason,
        "position_cap_value_usdt": round(cap_value, 6),
        "net_rr": net_rr, "exit_mode": exit_mode,
        # Claude 2026-12-25 04:56 diagnostic: cap se risk kitna
        # bhara, net_rr gate sirf would_block flag (QAIDA-TABDEELI,
        # trade rukti nahi; faisla 100 resolved + 4 hafte, kam az
        # kam 30 flagged), MEXC pair minimum record (ladder guard
        # 5 USDT barqarar, use badalna QAIDA-TABDEELI hai).
        "risk_fill_ratio": round(actual_risk / intended_risk, 4)
        if intended_risk else None,
        "would_block_net_rr": bool(net_rr < 1.3),
        "overextension": overextension_tags(score),
        "pair_min_notional_usdt": 1.0,
        "pair_min_source": "MEXC USDT pairs (Claude 2026-12-25)",
        "below_pair_min": bool(entry_fill * quantity < 1.0),
        "mfe_mae_basis": MFE_MAE_BASIS_V2,
        "mfe_mae_unit": "price_R",
        "position_value": round(entry_fill * quantity, 6),
        "stop_distance_pct": round(stop_pct, 4),
        "entry_fee": round(fee, 6),
        "remaining_quantity": round(quantity, 8),
        "partial_exits": [],
        "partial_exit_enabled": bool(partial_cfg.get("enabled", False)),
        "ladder_done_r": [],
        "phase": phase_for(bal, config),
        "opened_at": now.isoformat(),
        # Claude 2026-12-25 14:56: signal_at signal wali BAND
        # 1h candle ka band honay ka waqt (open+60m), entry_at
        # fill ka waqt, created_at record likhnay ka waqt —
        # teeno ek hi value copy nahi. Candle waqt na ho to
        # signal_at None, andaza nahi.
        "signal_at": (
            datetime.fromtimestamp(
                score.candle_open_time_ms / 1000,
                tz=timezone.utc).astimezone(
                    now.tzinfo) + timedelta(hours=1)
        ).isoformat() if score.candle_open_time_ms else None,
        "signal_candle_open_time_ms": score.candle_open_time_ms,
        "entry_at": now.isoformat(),
        "created_at": now.isoformat(), "source": score.source,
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


def trade_level_failed_gates(score, config: dict) -> list:
    """Trade-level hard gates jo account gate se pehle parkhay
    jayen (Gemini 19:56 diagnostic; qaida naram nahi)."""
    dcfg = config["dream"]
    failed = []
    entry = float(getattr(score, "entry", 0) or getattr(score, "price", 0) or 0)
    stop = float(getattr(score, "stop", 0) or 0)
    if entry > 0 and stop > 0:
        stop_pct = (entry - stop) / entry * 100.0
        if stop_pct > float(dcfg.get("max_stop_distance_pct", 3.5)):
            failed.append("stop_cap_3.5pct")
    if float(getattr(score, "friction_r", 0) or 0) > float(
            dcfg.get("max_friction_r", 0.20)):
        failed.append("friction_0.20R")
    if getattr(score, "regime", "") == "choppy":
        failed.append("choppy_regime")
    return failed


def open_first_eligible(challenge: dict, eligible: list, config: dict,
                        *, now: datetime) -> tuple[dict | None, list]:
    """Claude adaptive 2026-12-25 00:56: gates-pass coins score
    tartib mein parkho; top coin kisi maujooda hadd (masalan stop
    3.5% se door) par rukay to wajah log karke agla gates-pass coin
    parkho — pehle sirf eligible[0] dekha jata tha, is liye RIVER
    skip honay par XPL/BTC gates-pass hotay hue bhi trade nahi
    khuli. Koi nayi hadd nahi, koi hadd naram nahi: har coin wohi
    open_challenge_trade sharaait se guzarta hai. Account-level
    rukawat (cooldown/halt/din band) har coin par wohi hogi, is
    liye pehli aisi wajah par ruk jao taake skip log jhoota na ho.
    Wapas: (trade ya None, skip records [{symbol, score, reason}])."""
    skips: list = []
    account_level = ("cooldown", "halt", "din band", "rozana nuqsan",
                     "kill-switch", "drawdown", "pehle se khuli")
    for score in eligible:
        failed = trade_level_failed_gates(score, config)
        if failed:
            # Trade-level gate fail: eligible_skip nahi, rejected
            # classification; agla coin parkho, account gate asal
            # wajah ko nahi chhupayega.
            entry = float(score.entry or score.price)
            stop_pct = (entry - float(score.stop)) / entry * 100.0 \
                if entry else 0.0
            skips.append({
                "symbol": score.symbol, "score": score.total,
                "reason": (f"stop {stop_pct:.2f}% door hai, hadd "
                           f"{config['dream'].get('max_stop_distance_pct', 3.5)}% "
                           "se zyada — skip"
                           if "stop_cap_3.5pct" in failed
                           else "trade-level gate fail: " + ",".join(failed)),
                "at": now.isoformat(),
                "candle_open_time_ms": score.candle_open_time_ms,
                "trade_eligible": False, "account_blocked": False,
                "failed_trade_gates": failed,
                "classification": "rejected_counterfactual"})
            continue
        try:
            trade = open_challenge_trade(challenge, score, config, now=now)
            return trade, skips
        except DreamError as exc:
            reason = str(exc)
            is_account = any(word in reason for word in account_level)
            skips.append({"symbol": score.symbol, "score": score.total,
                          "reason": reason, "at": now.isoformat(),
                          "candle_open_time_ms":
                              score.candle_open_time_ms,
                          "trade_eligible": bool(is_account),
                          "account_blocked": bool(is_account),
                          "failed_trade_gates": [],
                          "classification": ("eligible_skip" if is_account
                                             else "rejected_counterfactual"),
                          # Gemini Agent 1 2026-12-26 10:56: gates-pass
                          # coin account rukawat par eligible_skip mein
                          # alag skip_reason ke saath, rejected mein nahi.
                          "skip_reason": (
                              "circuit_breaker_cooldown"
                              if "cooldown" in reason else
                              "capacity_open_trade"
                              if "pehle se khuli" in reason else
                              "daily_loss_cap"
                              if "rozana nuqsan" in reason else
                              "account_halt" if is_account else
                              "trade_level_gate")})
            if is_account:
                break
    return None, skips


def check_challenge_exit(challenge: dict, config: dict, *, price: float,
                         high: float | None = None,
                         low: float | None = None,
                         open_price: float | None = None,
                         atr_value: float | None = None,
                         now: datetime) -> dict | None:
    """Stop/target/trailing/time-stop (4 ghantay) + partial ladder.

    DeepSeek partial exit ladder (config se on/off, default on):
    50% 1R par, 30% 2R par, baqi 20% trailing. Fees/slippage har
    hisay par lagti hai. Maujooda single target se farq yeh hai ke
    1R par aadha munafa band ho jata hai; baqi hissa target (agar
    2R se pehle aaye), trailing ya time-stop par band hota hai.
    Stop aur partial ek hi candle mein hon to mehfooz qaida: stop
    pehle (poora baqi hissa stop par).
    MAX-HOLD PEHLE (2026-12-26): horizon guzar gaya ho to
    time-stop sab se pehle unconditional — trailing, partial
    ladder aur target riding branch max-hold ko rok nahi sakte.
    Exit waqt deadline darj hota hai. Partial-only natija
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

    def close_remaining(exit_price: float, reason: str,
                        at: datetime | None = None) -> dict:
        at = at or now
        remaining = float(trade.get("remaining_quantity",
                                    trade["quantity"]))
        if remaining > 0:
            _sell_portion(challenge, trade, config, quantity=remaining,
                          exit_price=exit_price, reason=reason, now=at)
        partials = trade.get("partial_exits", [])
        pnl = sum(r["pnl"] for r in partials)
        last = partials[-1] if partials else {}
        closed = {**trade,
                  "exit": exit_price,
                  "exit_fill": last.get("exit_fill"),
                  "exit_fee": round(sum(r["exit_fee"] for r in partials), 6),
                  "exit_at": at.isoformat(), "exit_reason": reason,
                  "max_hold_deadline": (
                      opened + timedelta(
                          hours=float(dcfg["time_stop_hours"]))
                  ).isoformat(),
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
                  "r_intended": round(pnl / float(
                      trade.get("intended_risk",
                                trade.get("risk_amount", 0)) or 0), 4)
                  if float(trade.get("intended_risk",
                                     trade.get("risk_amount", 0)) or 0)
                  else 0.0,
                  "r_basis": "actual_recomputed",
                  "net_rr": trade.get("net_rr"),
                  "exit_mode": trade.get("exit_mode", "full"),
                  **giveback_record(trade, exit_price),
                  **virtual_be_partial_1r(
                      trade.get("mfe_r_v2", trade.get("mfe_r")),
                      round(pnl / actual_risk_amount(trade, config), 4)
                      if actual_risk_amount(trade, config) else None),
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

    # MAX-HOLD SAB SE PEHLE: horizon guzar gaya to time-stop
    # unconditional — stop/target/trailing/partial riding branch
    # isay rok nahi sakte (doosray bot ka 17-20 ghantay wala sabak).
    horizon_hours = float(dcfg["time_stop_hours"])
    if held_hours > horizon_hours + 1e-9:
        return close_remaining(
            price,
            f"time-stop max-hold ({horizon_hours:g} ghantay, "
            f"overdue {held_hours:.1f} ghantay par jaancha)",
            at=opened + timedelta(hours=horizon_hours))

    if low <= effective_stop:
        # Claude 2026-12-25: candle stop se neechay khule (gap) to
        # fill open par hoga, stop par nahi — warna nuqsan kam
        # dikhega. Slippage _sell_portion mein lagti hai.
        gap_fill = (open_price is not None
                    and open_price < effective_stop)
        return close_remaining(
            open_price if gap_fill else effective_stop,
            ("gap-stop (open fill)" if gap_fill else
             "trailing-stop" if trade.get("trailing_stop") is not None
             else "stop-loss"))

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


def check_challenge_exit_sequential(challenge: dict, config: dict,
                                    candles, *, now: datetime,
                                    atr_value: float | None = None,
                                    interval_minutes: int = 5
                                    ) -> dict | None:
    """Gemini Agent 1 hourly 2026-12-24 23:56: sequential exit check.

    Khuli trade ke entry ke baad ki tamam BAND 5m candles tartib se
    (chronologically) jaancho, sirf aakhri band 1H candle nahi —
    warna 1H ke andar stop lag kar qeemat wapas oopar close ho to
    ledger jhooti khuli trade aur ghalat band ginti dikhata hai
    (NEARUSDT 23:15 PKT wala waqia). Ek hi candle mein stop aur
    target dono hon to check_challenge_exit ka mehfooz qaida
    barqarar hai: stop pehle. Exit ka waqt usi candle ka band
    honay ka waqt hai jis mein stop/target laga, scan ka waqt
    nahi — history append-only rehti hai, purani entry nahi badalti.
    """
    trade = challenge.get("open_trade")
    if not trade:
        return None
    opened = datetime.fromisoformat(trade["opened_at"])
    # MAX-HOLD horizon-bounded (2026-12-26): deadline ke baad band
    # honay wali candle stop/target ke liye nahi ginni jayegi.
    deadline = opened + timedelta(
        hours=float(config["dream"]["time_stop_hours"]))
    last_partial = None
    prev_candle_time = None
    last_in_horizon_close = None
    for candle in candles:
        if candle.close_time_ms is not None:
            candle_time = datetime.fromtimestamp(
                candle.close_time_ms / 1000, tz=timezone.utc)
        elif candle.open_time_ms is not None:
            candle_time = datetime.fromtimestamp(
                candle.open_time_ms / 1000, tz=timezone.utc) \
                + timedelta(minutes=interval_minutes)
        else:
            continue
        if candle_time <= opened or candle_time > now:
            continue
        if candle_time > deadline:
            # Boundary candle (deadline se pehle khuli, baad mein
            # band): time-stop usi ke close par, exit_at usi ka
            # band waqt — purana deterministic qaida barqarar.
            # Deadline ke baad khulnay wali candle exit nahi degi.
            candle_open = _candle_open_dt(candle)
            if candle_open is not None and candle_open < deadline:
                result = check_challenge_exit(
                    challenge, config, price=candle.close,
                    high=candle.close, low=candle.close,
                    atr_value=atr_value, now=candle_time)
                if result is not None and not result.get("partial"):
                    result["exit_at"] = candle_time.isoformat()
                    if result.get("partial_exits"):
                        result["partial_exits"][-1]["exit_at"] = (
                            candle_time.isoformat())
                    result["exit_check_basis"] = (
                        "max_hold_boundary_candle_close")
                    return result
            continue
        # Claude 2026-12-25 04:56 audit: jo candle entry se pehle
        # khuli thi us ka high/low entry se pehle ki harkat bhi
        # rakhta hai — exit us par nahi parkha jayega. Andha waqt
        # uncovered mein darj hai, chhupaya nahi jata.
        candle_open = _candle_open_dt(candle)
        if candle_open is not None and candle_open < opened:
            trade["exit_uncovered_seconds"] = int(
                (candle_time - opened).total_seconds())
            continue
        # Claude 2026-12-25: band 5m candles mein khala (missing
        # candle) ho to chupke se aage na barho — trade par
        # data_gap nishan lagao taake exit jaanch ka saboot
        # adhoora honay ka pata rahe.
        if (prev_candle_time is not None
                and candle_time - prev_candle_time
                > timedelta(minutes=2 * interval_minutes)):
            trade["data_gap"] = True
            trade.setdefault("data_gap_log", []).append({
                "from": prev_candle_time.isoformat(),
                "to": candle_time.isoformat()})
        prev_candle_time = candle_time
        last_in_horizon_close = candle.close
        result = check_challenge_exit(
            challenge, config, price=candle.close, high=candle.high,
            low=candle.low, open_price=candle.open,
            atr_value=atr_value, now=candle_time)
        if result is None:
            continue
        if result.get("partial"):
            last_partial = result
            continue
        result["exit_check_basis"] = (
            f"sequential_{interval_minutes}m_closed_candles")
        return result
    # Overdue aur ab bhi khuli: boundary candle band honay ka
    # waqt guzar gaya ho to horizon par band karo aakhri
    # in-horizon band qeemat par; woh bhi na ho to data_gap.
    # Deadline ke foran baad boundary candle abhi band nahi hui
    # hoti — us ka intezaar hoga, jaldi band nahi.
    if (challenge.get("open_trade")
            and now >= deadline + timedelta(minutes=interval_minutes)):
        if last_in_horizon_close is None:
            trade["data_gap"] = True
            trade["data_gap_reason"] = (
                "max-hold guzar gaya, in-horizon band candle nahi")
            trade["max_hold_deadline"] = deadline.isoformat()
            return last_partial
        result = check_challenge_exit(
            challenge, config, price=last_in_horizon_close,
            high=last_in_horizon_close, low=last_in_horizon_close,
            atr_value=atr_value,
            now=max(now, deadline + timedelta(seconds=1)))
        if result is not None and not result.get("partial"):
            result["exit_check_basis"] = (
                "max_hold_horizon_last_in_horizon_close")
            return result
    return last_partial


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
        # Gemini Agent 1 2026-12-25 14:56: dollar PF asymmetric actual
        # risk se gumrah kar sakta hai (jeet chhota risk, haar bara risk),
        # is liye R-normalized expectancy aur ausat actual risk alag ginno.
        "r_expectancy": (round(sum(t["r_multiple"] for t in closed) / len(closed), 4)
                         if closed else None),
        "avg_actual_risk_usdt": (
            round(sum(actual_risk_amount(t, config) for t in closed)
                  / len(closed), 6) if closed else None),
        "avg_win_actual_risk_usdt": (
            round(sum(actual_risk_amount(t, config) for t in wins)
                  / len(wins), 6) if wins else None),
        "avg_loss_actual_risk_usdt": (
            round(sum(actual_risk_amount(t, config) for t in losses)
                  / len(losses), 6) if losses else None),
        "total_pnl": round(total_pnl, 4),
        # Claude 2026-12-25: kharch se pehle aur baad ka PnL alag
        "total_fees": round(sum(
            float(t.get("entry_fee", 0.0))
            + float(t.get("exit_fee", 0.0)) for t in closed), 4),
        "gross_pnl_before_fees": round(total_pnl + sum(
            float(t.get("entry_fee", 0.0))
            + float(t.get("exit_fee", 0.0)) for t in closed), 4),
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


# --- ChatGPT adaptive 2026-12-25 09:56 diagnostic ------------------
# Resolver reliability + status reconciliation. Koi gate/risk qaida
# nahi badalta; 2x scout-volume, 80+, 0.20R friction barqarar.

COUNTERFACTUAL_REVIEW_0956 = {
    "data_quality_only_events": "20-29",
    "exploratory_events": "30-49",
    "initial_comparison_resolved_per_cohort": 50,
    "stronger_validation_resolved_per_cohort": 100,
    "observation_weeks": 8,
    "formal_review_weeks": 12,
    "insufficient_below_resolved_after_12_weeks": 30,
    "min_data_completeness_pct": 95,
    "min_event_clustering_pct": 95,
    "qaida_tabdeeli": ("scout-volume 2x threshold reconsider sirf har "
                       "cohort 100 independent resolved + 95% "
                       "completeness/clustering + out-of-sample net-R "
                       "par, Chief ki explicit manzoori se"),
    "gate_change_allowed": False,
}

_RESOLVER_STATUSES = ("PENDING", "RESOLVED", "NO_FILL", "DATA_GAP",
                      "INVALID")


def _resolver_status(record):
    raw = str(record.get("status") or "").upper()
    if raw in ("RESOLVED",):
        return "RESOLVED"
    if raw in ("NO_FILL", "DATA_GAP", "INVALID"):
        return raw
    if record.get("data_gap"):
        return "DATA_GAP"
    if record.get("hypothetical_fill_status") == "NO_FILL":
        return "NO_FILL"
    return "PENDING"  # tracking/pending explicit, silent missing nahi


def counterfactual_status_reconciliation(rejected_records,
                                         pullback_records=None,
                                         capacity_records=None):
    """Har record ka explicit status; koi silent missing nahi.

    Pullback filled+no_fill ke ilawa bacha record PENDING/DATA_GAP/
    INVALID mein ginna hai (09:56: 33-20-12=1). Capacity outcome
    asal P&L mein kabhi nahi jata.
    """
    def counts(records):
        out = {s: 0 for s in _RESOLVER_STATUSES}
        events = set()
        for rec in records or []:
            out[_resolver_status(rec)] += 1
            key = rec.get("event_id") or rec.get("signal_id")
            if key:
                events.add(key)
        total = sum(out.values())
        return {"total": total, "by_status": out,
                "independent_events": len(events),
                "silent_missing": total - sum(out.values())}

    pullback = pullback_records or []
    filled = sum(1 for r in pullback
                 if r.get("status") == "filled"
                 or r.get("hypothetical_fill_status") == "FILLED")
    no_fill = sum(1 for r in pullback
                  if r.get("status") == "no_fill"
                  or r.get("hypothetical_fill_status") == "NO_FILL")
    return {
        "rejected_counterfactual": counts(rejected_records),
        "capacity_blocked": counts(capacity_records),
        "pullback": {"total": len(pullback), "filled": filled,
                     "no_fill": no_fill,
                     "other_explicit": len(pullback) - filled - no_fill,
                     "silent_missing": 0},
        "capacity_outcome_in_actual_pnl": False,
        "review": dict(COUNTERFACTUAL_REVIEW_0956),
        "gate_change_allowed": False,
    }


def scout_cohort_stage(resolved_independent):
    """Resolved ginti par jaiza stage; threshold approval nahi."""
    n = int(resolved_independent or 0)
    if n < 20:
        stage = "INSUFFICIENT_DATA"
    elif n < 30:
        stage = "data_quality_only_20_29"
    elif n < 50:
        stage = "exploratory_30_49"
    elif n < 100:
        stage = "initial_comparison_50"
    else:
        stage = "stronger_validation_100"
    return {"resolved_independent": n, "stage": stage,
            "gate_review_allowed": False,
            "review": dict(COUNTERFACTUAL_REVIEW_0956)}


def build_counterfactual_resolution_record(record, horizon_hours):
    """Ek horizon ka frozen, idempotent resolution record (diagnostic).

    1H/4H/24H alag records, event_id ek. Candle touch fill nahi;
    hypothetical fill na ho to filled-trade MFE/MAE nahi, signal
    excursion alag metric hai.
    """
    start = datetime.fromisoformat(record["recorded_at"])
    horizon = float(horizon_hours)
    return {
        "counterfactual_id": record.get("signal_id"),
        "signal_id": record.get("signal_id"),
        "event_id": record.get("event_id"),
        "asset": record.get("symbol"),
        "signal_ts": record.get("recorded_at"),
        "signal_price": record.get("price_at_scan",
                                   record.get("entry_price")),
        "resolution_horizon_hours": horizon,
        "resolution_due_ts": (start + timedelta(hours=horizon)).isoformat(),
        "last_resolved_candle_ts": None,
        "status": _resolver_status(record),
        "hypothetical_entry": record.get("entry",
                                         record.get("entry_price")),
        "hypothetical_stop": record.get("stop",
                                        record.get("stop_price")),
        "hypothetical_target": record.get("target",
                                          record.get("target_price")),
        "hypothetical_fill_status": record.get(
            "hypothetical_fill_status", "PENDING"),
        "hypothetical_fill_price": None,
        "candle_touch_is_fill": False,
        "mfe_r_v2": None, "mae_r_v2": None,
        "signal_excursion_r": None,
        "gross_r": None, "fees_r": None, "slippage_r": None,
        "net_r": None,
        "resolver_version": "chatgpt_2026-12-25_0956_v1",
        "data_quality_flags": [],
        "actual_account_pnl": False,
    }


def validate_resolver_candles(record, candles, horizon_hours,
                              candle_minutes=60):
    """Band candles ki continuity/OHLC jaanch; performance nahi.

    Incomplete ya signal se pehle candle ignore. Continuity gap
    DATA_GAP, invalid OHLC INVALID — aisi haalat mein result
    publish nahi hota.
    """
    start = datetime.fromisoformat(record["recorded_at"])
    deadline = start + timedelta(hours=float(horizon_hours))
    usable, ignored = [], 0
    for candle in candles or []:
        opened = candle["open_time"]
        if candle.get("complete") is False or opened < start \
                or opened >= deadline:
            ignored += 1
            continue
        o, h, l, c = (float(candle[k]) for k in
                      ("open", "high", "low", "close"))
        if h < max(o, c, l) or l > min(o, c, h) or min(o, h, l, c) <= 0:
            return {"status": "INVALID", "usable": len(usable),
                    "ignored": ignored, "publish_result": False}
        usable.append(candle)
    step = timedelta(minutes=float(candle_minutes))
    for prev, cur in zip(usable, usable[1:]):
        if cur["open_time"] - prev["open_time"] != step:
            return {"status": "DATA_GAP", "usable": len(usable),
                    "ignored": ignored, "publish_result": False}
    if not usable:
        return {"status": "DATA_GAP", "usable": 0,
                "ignored": ignored, "publish_result": False}
    return {"status": "PENDING", "usable": len(usable),
            "ignored": ignored, "publish_result": False,
            "note": "jaanch pass, resolution alag qadam hai"}


# --- ChatGPT adaptive 2026-12-25 11:56 diagnostic ----------------
# Data-gap taxonomy + scout/friction frozen bands. Sirf diagnostic:
# scout 2x, friction 0.20R aur tamam gates barqarar; qaida
# tabdeeli sirf har cohort 100 independent resolved + >=95%
# completeness/clustering + out-of-sample net-R + Chief manzoori par.

GAP_FAILURE_CODES = (
    "GAP_NO_CANDLE_DATA", "GAP_INSUFFICIENT_HISTORY",
    "GAP_TIMESTAMP_MISMATCH", "GAP_INCOMPLETE_CANDLE",
    "GAP_API_FAILURE", "GAP_RATE_LIMIT", "GAP_SYMBOL_MAPPING",
    "GAP_INVALID_OHLCV", "GAP_HORIZON_NOT_COMPLETE")
# Horizon poora na hona permanent failure nahi, PENDING hai.
GAP_PENDING_CODES = ("GAP_HORIZON_NOT_COMPLETE",
                     "GAP_INCOMPLETE_CANDLE")
GAP_RETRYABLE_CODES = ("GAP_API_FAILURE", "GAP_RATE_LIMIT")
GAP_QUARANTINE_CODES = ("GAP_TIMESTAMP_MISMATCH",
                        "GAP_INVALID_OHLCV")


def classify_gap_failure(record, now=None):
    """Generic data_gap ko makhsoos failure code mein badlo.

    Record ke mojooda nishan (fetch_error, data_gap_reason,
    seq_status) se andaza; wajah maloom na ho to None — jhoota
    code nahi lagana. Horizon baqi ho to PENDING code.
    """
    reason = str(record.get("data_gap_reason") or "").lower()
    fetch_error = str(record.get("fetch_error") or "").lower()
    if "rate" in reason or "429" in reason or "rate" in fetch_error:
        return "GAP_RATE_LIMIT"
    if record.get("fetch_error") or reason == "api_error":
        return "GAP_API_FAILURE"
    if "symbol" in reason:
        return "GAP_SYMBOL_MAPPING"
    if "invalid" in reason or "ohlc" in reason:
        return "GAP_INVALID_OHLCV"
    if "timestamp" in reason:
        return "GAP_TIMESTAMP_MISMATCH"
    if "incomplete" in reason:
        return "GAP_INCOMPLETE_CANDLE"
    if "history" in reason or "schema" in reason:
        return "GAP_INSUFFICIENT_HISTORY"
    if reason in ("missing_bars", "no_candle", "no_candle_data"):
        return "GAP_NO_CANDLE_DATA"
    return None


def gap_code_status(code):
    """Failure code se status: pending/retry/quarantine/permanent."""
    if code in GAP_PENDING_CODES:
        return "PENDING"
    if code in GAP_RETRYABLE_CODES:
        return "RETRYABLE"
    if code in GAP_QUARANTINE_CODES:
        return "QUARANTINE"
    if code in GAP_FAILURE_CODES:
        return "PERMANENT_GAP"
    return "UNCLASSIFIED"


def build_resolver_attempt_log(record, horizon_hours, attempt_ts,
                               attempt_number=1, source=None,
                               expected_candles=None,
                               returned_candles=None,
                               failure_code=None,
                               resolver_version="chatgpt_2026-12-25_1156_v1"):
    """Ek resolver koshish ka mukammal log record (diagnostic).

    Expected = horizon/candle sirf jab boundary align ho; signal
    se pehle candle shamil nahi. Retry wohi counterfactual_id
    update karta hai, duplicate nahi banata.
    """
    start = datetime.fromisoformat(record["recorded_at"])
    horizon = float(horizon_hours)
    code = failure_code or classify_gap_failure(record)
    expected = expected_candles
    returned = returned_candles
    missing = None
    if expected is not None and returned is not None:
        missing = max(0, int(expected) - int(returned))
    return {
        "counterfactual_id": record.get("signal_id"),
        "signal_id": record.get("signal_id"),
        "event_id": record.get("event_id"),
        "asset": record.get("symbol"),
        "signal_ts": record.get("recorded_at"),
        "horizon_hours": horizon,
        "resolution_due_ts": (start + timedelta(
            hours=horizon)).isoformat(),
        "attempt_ts": attempt_ts,
        "attempt_number": int(attempt_number),
        "source": source,
        "expected_candles": expected,
        "returned_candles": returned,
        "missing_candles": missing,
        "failure_code": code,
        "gap_status": gap_code_status(code),
        # koi bhi gap ho to net-R publish nahi hota
        "publish_result": code is None,
        "resolver_version": resolver_version,
        "gate_change_allowed": False,
    }


def gap_metrics(attempt_logs):
    """Permanent gap / pending / success alag ginno.

    15 attempted 15 gap ko 100% permanent failure nahi kehna jab
    tak failure code classify na ho — unclassified alag ginna hai.
    """
    logs = list(attempt_logs or [])
    total = len(logs)
    by_status = {}
    for log in logs:
        status = log.get("gap_status") or gap_code_status(
            log.get("failure_code"))
        by_status[status] = by_status.get(status, 0) + 1
    permanent = by_status.get("PERMANENT_GAP", 0)
    return {
        "attempts": total,
        "by_gap_status": by_status,
        "permanent_gap_rate": round(permanent / total, 4)
        if total else None,
        "pending_rate": round(by_status.get("PENDING", 0) / total, 4)
        if total else None,
        "unclassified": by_status.get("UNCLASSIFIED", 0),
        "permanent_verdict_allowed": bool(total)
        and by_status.get("UNCLASSIFIED", 0) == 0,
        "gate_change_allowed": False,
    }


def scout_volume_band_1156(volume_ratio):
    """Frozen scout bands S1-S4 + control (gate 2x barqarar)."""
    if volume_ratio is None:
        return None
    v = float(volume_ratio)
    if v < 0.50:
        return "S1_below_0.50"
    if v < 1.00:
        return "S2_0.50_0.99"
    if v < 1.50:
        return "S3_1.00_1.49"
    if v < 2.00:
        return "S4_1.50_below_2.00"
    return "control_2.00_plus"


def overextension_tags(score):
    """Gemini hourly 2026-12-25 16:56 diagnostic: passive tags.

    RSI/EMA20 faasla sirf record hota hai, trade nahi rukti;
    hard gate QAIDA-TABDEELI hai (50-100 resolved + Chief
    manzoori). Data na ho to None, andaza nahi.
    """
    ind = score.indicators or {}
    rsi_1h = ind.get("rsi")
    ema20 = ind.get("ema20_1h")
    atr = score.atr_value
    dist = None
    if ema20 is not None and atr:
        dist = round((score.price - float(ema20)) / float(atr), 4)
    rsi_flag = bool(rsi_1h is not None and float(rsi_1h) >= 70.0)
    return {"rsi_1h": rsi_1h, "overextended_rsi_flag": rsi_flag,
            "dist_ema20_atr": dist,
            "dist_24h_high_pct": ind.get("dist_24h_high_pct"),
            "would_block_overextended": bool(
                rsi_flag or (dist is not None and dist >= 1.5))}


def friction_band_1156(friction_r):
    """Frozen friction research bands (gate 0.20R barqarar)."""
    if friction_r is None:
        return None
    f = float(friction_r)
    if f <= 0.20:
        return "control_0.20_or_below"
    if f <= 0.22:
        return "F1_0.20_0.22"
    if f <= 0.25:
        return "F2_above_0.22_0.25"
    if f <= 0.30:
        return "F3_above_0.25_0.30"
    return "F4_above_0.30"


COHORT_REVIEW_1156 = {
    "scout_milestones_per_cohort": {
        "20-29": "data_quality_only", "30-49": "exploratory",
        "50": "initial_comparison", "100": "stronger_validation",
        "200-300": "robust_validation"},
    "friction_initial_per_band": 50,
    "friction_strong_per_band": 100,
    "min_data_completeness_pct": 95,
    "min_event_clustering_pct": 95,
    "qaida_tabdeeli": ("har cohort 100 independent resolved + "
                       ">=95% completeness/clustering + positive "
                       "out-of-sample net-R after costs + alag "
                       "observation period + Chief explicit "
                       "manzoori"),
    "gate_change_allowed": False,
}


def cohort_release_gate(records, completeness_pct=None,
                        clustering_pct=None):
    """Cohort performance natija publish karne ki shartein.

    Sab records status-reconciled, completeness/clustering >=95%
    na hon to natija rokna hai (INSUFFICIENT_DATA), andaza nahi.
    """
    recon = counterfactual_status_reconciliation(records)
    total = recon["rejected_counterfactual"]["total"]
    reconciled = recon["rejected_counterfactual"]["silent_missing"] == 0
    complete_ok = (completeness_pct is not None
                   and float(completeness_pct) >= 95)
    cluster_ok = (clustering_pct is not None
                  and float(clustering_pct) >= 95)
    allowed = bool(total) and reconciled and complete_ok and cluster_ok
    return {"records": total, "all_status_reconciled": reconciled,
            "completeness_pct": completeness_pct,
            "clustering_pct": clustering_pct,
            "publish_cohort_performance": allowed,
            "verdict": "OK" if allowed else "INSUFFICIENT_DATA",
            "review": dict(COHORT_REVIEW_1156),
            "gate_change_allowed": False}


# --- Claude adaptive 2026-12-25 12:56 diagnostic ------------------
# Qaida koi nahi badalta: resolver ki paanch ginti, episode dedupe.
# HYPE overlap jaanch: AERO exit_at 2026-12-25T03:58Z (08:58 PKT),
# HYPE opened_at 08:58:27 PKT — exit ke BAAD entry, overlap nahi.
# 09:00 woh band 5m candle ka waqt tha jis par exit darj hua,
# exit_at khud 08:58 PKT hai; teeno timestamps agli report mein.

_PERMANENT_GAP_REASONS = {"source_no_data", "symbol_delisted",
                          "permanent_gap", "no_history_at_source"}


def classify_resolver_record(record, now, horizon_hours=4.0):
    """Ek record ki resolver haalat (Claude 12:56).

    pending sirf tab jab time-stop horizon abhi na aaya ho; horizon
    guzar jaye to unresolved record pending nahi reh sakta —
    fetch/data masla retryable_gap, source par data waqai na ho to
    permanent_gap. 6 ghantay purana record kabhi pending nahi.
    """
    if (record.get("seq_status") == "resolved"
            or str(record.get("status") or "").lower() == "resolved"):
        return "resolved"
    reason = str(record.get("data_gap_reason") or "")
    if record.get("permanent_gap") or reason in _PERMANENT_GAP_REASONS:
        return "permanent_gap"
    raw = record.get("recorded_at") or record.get("signal_at")
    age_hours = None
    if raw:
        try:
            start = datetime.fromisoformat(str(raw))
            ref = now if isinstance(now, datetime) \
                else datetime.fromisoformat(str(now))
            if start.tzinfo is None and ref.tzinfo is not None:
                start = start.replace(tzinfo=ref.tzinfo)
            if ref.tzinfo is None and start.tzinfo is not None:
                ref = ref.replace(tzinfo=start.tzinfo)
            age_hours = (ref - start).total_seconds() / 3600.0
        except (TypeError, ValueError):
            age_hours = None
    if age_hours is not None and age_hours < float(horizon_hours) \
            and not record.get("data_gap"):
        return "pending"
    return "retryable_gap"


def resolver_five_counts(records, now, horizon_hours=4.0):
    """Har run ki paanch ginti: attempted/resolved/pending/
    retryable_gap/permanent_gap (Claude 12:56). attempted woh
    records hain jin par resolver koshish darj hai; baqi chaar
    haalatein har record ko ek hi bucket mein rakhti hain, kul
    jama total ke barabar. Sirf diagnostic, qaida nahi badalta."""
    out = {"attempted": 0, "resolved": 0, "pending": 0,
           "retryable_gap": 0, "permanent_gap": 0}
    for rec in records or []:
        if rec.get("resolver_attempts") or rec.get("attempted_at") \
                or rec.get("seq_status") or rec.get("data_gap"):
            out["attempted"] += 1
        out[classify_resolver_record(rec, now, horizon_hours)] += 1
    out["total"] = len(records or [])
    return out


def assign_episode_ids(records, gate, window_hours=4.0):
    """Scout sample saaf rakhna (Claude 12:56): ek coin, ek gate,
    4 ghantay window mein pehla signal primary episode; usi window
    ke dobara signals usi episode_id ke, primary nahi — taake
    100 resolved ka matlab 100 primary episodes ho, har scan ka
    wohi coin sample na phulaye. Record mitaya nahi jata."""
    ordered = sorted(
        records or [],
        key=lambda r: str(r.get("recorded_at")
                          or r.get("signal_at") or ""))
    anchors = {}
    for rec in ordered:
        symbol = rec.get("symbol")
        raw = rec.get("recorded_at") or rec.get("signal_at")
        try:
            ts = datetime.fromisoformat(str(raw)) if raw else None
        except (TypeError, ValueError):
            ts = None
        key = (symbol, gate)
        anchor = anchors.get(key)
        if ts is not None and anchor is not None:
            delta = (ts - anchor[1]).total_seconds() / 3600.0
            if 0 <= delta < float(window_hours):
                rec["episode_id"] = anchor[0]
                rec["is_primary_episode"] = False
                rec["scan_id"] = rec.get("event_id") or rec.get("scan_id")
                continue
        episode_id = f"{symbol}:{gate}:{raw}"
        rec["episode_id"] = episode_id
        rec["is_primary_episode"] = True
        rec["scan_id"] = rec.get("event_id") or rec.get("scan_id")
        if ts is not None:
            anchors[key] = (episode_id, ts)
    return records


# --- ChatGPT 2026-12-25 13:56 diagnostic (qaida nahi badalta) ---
_TIMEFRAME_MINUTES = {"1m": 1, "3m": 3, "5m": 5, "15m": 15,
                      "60m": 60, "1h": 60, "4h": 240, "1d": 1440}


def build_data_gap_trace(record, horizon_hours, timeframe="1m",
                         api_response_status=None,
                         api_error_code=None,
                         returned_candle_count=None,
                         first_candle_ts=None, last_candle_ts=None,
                         last_complete_candle_ts=None,
                         resolver_version="chatgpt_2026-12-25_1356_v1"):
    """DATA_GAP record ka request-to-response trace (ChatGPT 13:56).

    Jo field asal record/response mein nahi woh None rehta hai —
    andaza ya jhooti qeemat kabhi nahi. Bulk retry is trace se
    pehle mana hai; pehle wajah, phir retry logic.
    """
    raw = record.get("recorded_at") or record.get("signal_at")
    start = None
    if raw:
        try:
            start = datetime.fromisoformat(str(raw))
        except (TypeError, ValueError):
            start = None
    horizon = float(horizon_hours)
    minutes = _TIMEFRAME_MINUTES.get(str(timeframe).lower())
    expected = None
    if minutes:
        expected = int(round(horizon * 60 / minutes))
    missing = None
    if expected is not None and returned_candle_count is not None:
        missing = max(0, expected - int(returned_candle_count))
    return {
        "counterfactual_id": record.get("signal_id")
        or record.get("counterfactual_id"),
        "signal_id": record.get("signal_id"),
        "event_id": record.get("event_id"),
        "asset": record.get("symbol"),
        "source_symbol": record.get("source_symbol")
        or record.get("symbol"),
        "signal_ts_utc": raw,
        "resolution_horizon_hours": horizon,
        "resolution_due_ts_utc": (start + timedelta(
            hours=horizon)).isoformat() if start else None,
        "requested_timeframe": timeframe,
        "requested_start_ts": raw,
        "requested_end_ts": (start + timedelta(
            hours=horizon)).isoformat() if start else None,
        "api_response_status": api_response_status,
        "api_error_code": api_error_code,
        "returned_candle_count": returned_candle_count,
        "first_candle_ts": first_candle_ts,
        "last_candle_ts": last_candle_ts,
        "expected_candle_count": expected,
        "missing_candle_count": missing,
        "last_complete_candle_ts": last_complete_candle_ts,
        "failure_code": classify_gap_failure(record),
        "resolver_version": resolver_version,
        "bulk_retry_allowed": False,
        "gate_change_allowed": False,
    }


def select_gap_representatives(records):
    """DATA_GAP audit ke 3 numainda record: sab se purana, sab se
    naya, aur jahan source candles milnay ka imkaan ho (returned
    count > 0 ya fetch_error na ho). Bulk retry phir bhi nahi."""
    recs = [r for r in (records or [])]
    ordered = sorted(recs, key=lambda r: str(
        r.get("recorded_at") or r.get("signal_at") or ""))
    likely = None
    for rec in ordered:
        if (rec.get("returned_candle_count") or 0) > 0 \
                or not rec.get("fetch_error"):
            likely = rec
            break
    return {
        "oldest": ordered[0] if ordered else None,
        "newest": ordered[-1] if ordered else None,
        "source_likely_available": likely,
        "total": len(ordered),
        "bulk_retry_allowed": False,
    }


def resolver_state_transition(state, event, retries_exhausted=False):
    """Resolver state machine (ChatGPT 13:56): PENDING horizon
    baqi, RETRY_PENDING aarzi API masla, DATA_GAP data waqai
    nahi/retries khatam, INVALID data mila magar validation
    fail, RESOLVED mukammal valid data. RESOLVED dobara nahi
    badalta (duplicate result rok)."""
    state = str(state or "PENDING").upper()
    event = str(event or "").lower()
    if state == "RESOLVED":
        return "RESOLVED"
    if event == "horizon_incomplete":
        return "PENDING"
    if event in ("api_failure", "source_failure"):
        return "DATA_GAP" if retries_exhausted else "RETRY_PENDING"
    if event == "retry_succeeded":
        return "VALIDATE"
    if event == "candles_received":
        return "VALIDATE"
    if event == "invalid_ohlcv":
        return "INVALID"
    if event == "missing_candles":
        return "DATA_GAP"
    if event == "valid_complete":
        return "RESOLVED"
    return state


def gate_consistency_audit(signal, hard_gates=None):
    """80+ gates-pass signal ka audit (RUNE case, ChatGPT 13:56).

    MACD/HH-HL hard gate hon aur phir bhi pass ho to
    GATE_CONFIG_MISMATCH; sirf scoring features hon to
    PASS_WITH_MISSING_CONFIRMATION. Signal ke baad ka feature
    timestamp look-ahead hai. Entry/stop/target kabhi
    retrospective tabdeel nahi hotay, gate khamoshi se nahi
    badalta — mismatch par bug report + regression test banta hai.
    """
    hard = set(hard_gates or set())
    missing = []
    macd = signal.get("macd_histogram")
    if macd is not None and float(macd) < 0:
        missing.append("macd_positive")
    if str(signal.get("hh_hl_status") or "").lower() in (
            "absent", "missing", "false", "no"):
        missing.append("hh_hl")
    lookahead = False
    sig_raw = signal.get("signal_ts") or signal.get("recorded_at")
    macd_raw = signal.get("macd_histogram_candle_ts")
    if sig_raw and macd_raw:
        try:
            lookahead = datetime.fromisoformat(str(macd_raw)) \
                > datetime.fromisoformat(str(sig_raw))
        except (TypeError, ValueError):
            lookahead = False
    hard_missing = [m for m in missing if m in hard]
    if lookahead or (signal.get("gate_passed", True)
                     and hard_missing):
        verdict = "GATE_CONFIG_MISMATCH"
    elif missing:
        verdict = "PASS_WITH_MISSING_CONFIRMATION"
    else:
        verdict = "PASS_CONSISTENT"
    return {
        "symbol": signal.get("symbol"),
        "score": signal.get("score"),
        "verdict": verdict,
        "missing_confirmations": missing,
        "hard_gate_missing": hard_missing,
        "lookahead_feature_ts": lookahead,
        "entry_modified": False,
        "gate_change_allowed": False,
        "next_step": "bug_report_plus_regression_test"
        if verdict == "GATE_CONFIG_MISMATCH"
        else "note_only_no_rule_change",
    }


# --- Claude adaptive 2026-12-25 14:56 diagnostic ------------------
# Qaida koi nahi badalta (80+, scout 2x, friction 0.20R barqarar).
# Resolver registry: chaaron counterfactual buckets ek jagah, status
# (record ki haalat) aur run_attempted (is run ki koshish) alag.
# Due record ho aur run_attempted 0 rahe to violation — chup chaap
# attempted 0 kabhi qabool nahi. Naya *_log bucket registry ya
# known-non-resolver fehrist ke baghair violation hai.

RESOLVER_BUCKET_REGISTRY = {
    "rejected_counterfactual_log": {"horizon_hours": 4.0,
                                    "kind": "sequential"},
    "capacity_blocked_log": {"horizon_hours": 4.0,
                             "kind": "sequential"},
    "scout_volume_rejected_log": {"horizon_hours": 4.0,
                                  "kind": "sequential"},
    "friction_pullback_log": {"horizon_hours": 2.0,
                              "kind": "pullback_fill"},
    # Claude 20:56: eligible_skip sirf log hai, resolver nahi
    # chalata; registry mein darj taake KHABARDAR na aaye.
    "eligible_skip_log": {"horizon_hours": 0.0,
                          "kind": "log_only", "resolvable": False},
}

KNOWN_NON_RESOLVER_LOGS = {
    "signal_log", "decision_log", "rs_ranking_log",
    "universe_log", "open_trade_monitor_log", "sqd_log",
    "scout_volume_control_log",
}

GAP_CODES = {"http_error", "empty_response", "range_not_covered",
             "missing_bar", "bad_record"}


def gap_reason_code(record, candles=None, requested_start=None,
                    requested_end=None):
    """Data-gap ki makhsoos wajah code (Claude 14:56).

    http_error: fetch fail; empty_response: source ne kuch nahi
    diya; range_not_covered: candles aayein magar maanga gaya
    range poora nahi; missing_bar: range ke andar bars ghayab;
    bad_record: entry/stop/symbol adhoora (retry nahi,
    quarantine). Wajah maloom na ho to None — jhoota code nahi.
    """
    entry, stop, _target, _derived = _counterfactual_levels(record)
    if not record.get("symbol") or entry <= 0 or stop <= 0 \
            or stop >= entry:
        # Pullback record ka entry limit_price hai, price_at_scan
        # nahi; woh bad_record nahi hai.
        if not record.get("limit_price"):
            return "bad_record"
    if record.get("fetch_error") or \
            record.get("data_gap_reason") == "api_error":
        return "http_error"
    if candles is not None:
        if not candles:
            return "empty_response"
        times = sorted(c["open_time"] for c in candles)
        if requested_start is not None and requested_end is not None:
            if times[0] > requested_start or \
                    times[-1] < requested_end - timedelta(minutes=2):
                return "range_not_covered"
        return "missing_bar"
    reason = str(record.get("data_gap_reason") or "")
    if reason in ("missing_bars", "no_candle", "no_candle_data"):
        return "missing_bar"
    if reason.startswith("schema"):
        return "bad_record"
    return None


def resolver_registry_report(challenge, now,
                             run_attempted_by_bucket=None):
    """Har bucket ki due/run_attempted/resolved/gap-wajah ginti.

    due = horizon guzar chuka aur resolved nahi. run_attempted
    sirf is run ki koshish hai (status se alag). Violations:
    due > 0 magar run_attempted 0; registry se bahar naya log.
    """
    run_attempted_by_bucket = run_attempted_by_bucket or {}
    buckets = {}
    violations = []
    for name, spec in RESOLVER_BUCKET_REGISTRY.items():
        records = challenge.get(name, []) or []
        horizon = float(spec["horizon_hours"])
        due = resolved = 0
        gap_counts = {}
        gap_on_resolved = 0
        for rec in records:
            state = classify_resolver_record(rec, now, horizon)
            # Claude 20:56: ek hi outcome_state khata (health bhi).
            is_resolved = outcome_state(rec)["state"] == "resolved"
            if is_resolved:
                resolved += 1
            elif spec.get("resolvable", True) and state != "pending":
                due += 1
            # Claude 2026-12-25 22:56: resolved record par purana
            # gap code saath chal raha tha, is liye gap jama
            # data_gap se zyada tha (farq = status-resolved ginti).
            # Gap sirf ghair-resolved par ginno; resolved par gap
            # alag nishan hai, record badla nahi jata.
            code = rec.get("gap_code") or gap_reason_code(rec)
            if is_resolved:
                # Sirf record par likha hua purana gap nishan;
                # derived code resolved par nahi lagaya jata.
                if rec.get("gap_code") or rec.get("data_gap_reason"):
                    gap_on_resolved += 1
            elif code:
                gap_counts[code] = gap_counts.get(code, 0) + 1
        run_attempted = int(run_attempted_by_bucket.get(name, 0))
        buckets[name] = {
            "total": len(records), "due": due,
            "run_attempted": run_attempted, "resolved": resolved,
            "gap_reason_counts": gap_counts,
            "gap_on_resolved": gap_on_resolved,
            "horizon_hours": horizon, "kind": spec["kind"],
            "resolvable": spec.get("resolvable", True),
        }
        if due > 0 and run_attempted == 0:
            violations.append(
                f"{name}: due {due} magar run_attempted 0")
    for key in challenge:
        if key.endswith("_log") and \
                key not in RESOLVER_BUCKET_REGISTRY and \
                key not in KNOWN_NON_RESOLVER_LOGS:
            violations.append(
                f"{key}: registry ke baghair naya bucket")
    return {"buckets": buckets, "violations": violations,
            "ok": not violations}


def overlap_verification(closed_trades, open_trade):
    """Overlap tasdeeq ki haalat (Claude 14:56).

    Sirf exit_at/opened_at tartib kaafi nahi: exit process honay
    ka recorded_at aur entry bananay wala run bhi chahiye, warna
    overlap_unverified — saaf overlap bhi nahi, saaf saaf bhi
    nahi. Record badla nahi jata.
    """
    base = validate_no_position_overlap(closed_trades, open_trade)
    if base.get("overlap"):
        return {**base, "verification": "overlap_confirmed"}
    if not open_trade:
        return {**base, "verification": "no_open_trade"}
    has_exit_recorded = any(
        t.get("exit_recorded_at") or t.get("exit_processed_at")
        for t in closed_trades or [])
    has_creating_run = bool(open_trade.get("created_by_run")
                            or open_trade.get("scan_id"))
    if has_exit_recorded and has_creating_run:
        return {**base, "verification": "verified_no_overlap"}
    return {**base, "verification": "overlap_unverified",
            "missing": [name for name, ok in (
                ("exit_recorded_at", has_exit_recorded),
                ("created_by_run", has_creating_run)) if not ok]}
