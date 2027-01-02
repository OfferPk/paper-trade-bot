"""Leverage shadow experiment — 1m/3m/5m scalp, 50x/100x hisaab.

Chief hukm 2026-12-24 22:53 PKT: bot ki dekhne ki salahiyat tez
karo, 5/3/1 minute chart par trade kare, 50x/100x leverage se
daily quick profit chahiye.

Sakht hadd: yeh SIRF shadow experiment hai, alag farzi ledger
(data/leverage_experiment.json) mein. Asal paisa, asal account,
asal order, exchange login ya API key ka koi rasta yahan hai hi
nahi. Live 1,000 USDT spot account aur 10 USDT dream challenge
ke qaiday apni jagah barqarar hain, unhein yeh module haath nahi
lagata. Sirf band (closed) candles signal mein jati hain —
lookahead mana hai. Quick profit ki zamanat nahi; maqsad asal
natija exact ginti mein dikhana hai: liquidation, notional par
fees, slippage aur funding samait.

Liquidation hisaab (isolated margin andaza, long):
    nuqsan = margin - maintenance margin
    liquidation tak qeemat girnay ka % = 100/leverage
                                         - maintenance_margin_pct
Masalan maintenance 0.5% assumption par 50x par takreeban 1.5%
aur 100x par takreeban 0.5% ulta move liquidation le aata hai.
Yeh assumption hai, kisi exchange ke asal liquidation formula ka
dawa nahi — asal exchange par maintenance tier, mark price aur
liquidation fee isay aur sakht kar sakti hai.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .data import Candle, DataSet
from .indicators import atr as atr_indicator
from .indicators import ema, volume_ratio, vwap

PKT = timezone(timedelta(hours=5))


def prioritize_open_symbols(symbols: list, experiment: dict,
                            max_symbols: int) -> list:
    """Khuli shadow trades ke symbols scan list mein sab se pehle.

    Safety fix (2026-12-25 00:56 PKT hourly): UCNUSDT/RIVERUSDT
    khuli trade scan list se bahar reh gayi thi, is liye scalp-scan
    ne exit nahi parkha aur band trade alag jaanch se late darj
    hua. Khula symbol hamesha pehle, phir baqi symbols asal tartib
    mein, kul max_symbols tak. Qaida nahi badalta — sirf exit
    jaanch kabhi miss nahi hogi.
    """
    open_symbols = []
    for sleeve in experiment.get("sleeves", {}).values():
        trade = sleeve.get("open_trade")
        if trade and trade.get("symbol") \
                and trade["symbol"] not in open_symbols:
            open_symbols.append(trade["symbol"])
    ordered = open_symbols + [s for s in symbols
                              if s not in open_symbols]
    return ordered[:max(1, int(max_symbols))]


class LeverageError(Exception):
    """Leverage experiment ki jaanch fail — trade nahi hogi."""


def lcfg(config: dict) -> dict:
    cfg = config.get("leverage_experiment", {})
    if not cfg.get("shadow_only", True):
        raise LeverageError(
            "leverage_experiment shadow_only nahi hai — bot ruk gaya")
    if cfg.get("real_orders"):
        raise LeverageError(
            "leverage_experiment mein real_orders on hai — bot ruk gaya "
            "(mana hai)")
    return cfg


# ------------------------------------------------------------------
# Candle aggregation: MEXC spot par 3m interval nahi milta, is liye
# 3m/5m band 1m candles se banaye jatay hain (epoch-aligned bucket,
# sirf mukammal bucket — adhoora bucket kabhi signal mein nahi).
# ------------------------------------------------------------------

def aggregate_candles(candles: list[Candle], minutes: int) -> list[Candle]:
    """Band 1m candles ko `minutes` walay band buckets mein jodo.

    Sirf woh bucket rakha jata hai jismein tamam `minutes` candles
    maujood hon — adhoora (chal raha) bucket gira diya jata hai,
    warna lookahead banega.
    """
    if minutes <= 1:
        return list(candles)
    bucket_ms = minutes * 60_000
    buckets: dict[int, list[Candle]] = {}
    for candle in candles:
        if candle.open_time_ms is None:
            continue
        start = (candle.open_time_ms // bucket_ms) * bucket_ms
        buckets.setdefault(start, []).append(candle)
    out: list[Candle] = []
    for start in sorted(buckets):
        group = sorted(buckets[start], key=lambda c: c.open_time_ms or 0)
        if len(group) < minutes:
            continue  # adhoora bucket — band nahi, signal mein nahi
        first, last = group[0], group[-1]
        out.append(Candle(
            day=first.day, symbol=first.symbol, open=first.open,
            high=max(c.high for c in group),
            low=min(c.low for c in group), close=last.close,
            volume=sum(c.volume for c in group),
            source=first.source, fetched_at=first.fetched_at,
            open_time_ms=start,
            close_time_ms=start + bucket_ms - 1))
    return out


def _dataset_from(candles: list[Candle], base: DataSet,
                  interval: str) -> DataSet:
    return DataSet(symbol=base.symbol, candles=candles,
                   source=base.source, fetched_at=base.fetched_at,
                   interval=interval,
                   dropped_incomplete=base.dropped_incomplete)


# ------------------------------------------------------------------
# Scalp signal (1m/3m/5m, long only, sirf band candles)
# ------------------------------------------------------------------

def scalp_signal(symbol: str, ds1m: DataSet, config: dict) -> dict:
    """Tez scalp signal parkho; sharaait config se aati hain.

    Sharaait (tamam lazmi): 5m EMA9 > EMA21, qeemat 5m VWAP se
    oopar, 5m momentum (aakhri chand candles ka return) hadd se
    zyada, 5m volume spike, 3m EMA9 > EMA21, 1m EMA9 > EMA21 aur
    qeemat 1m VWAP se oopar. Stop 5m ATR se, target RR se.
    """
    cfg = lcfg(config)
    scfg = cfg.get("scalp", {})
    ds3m = _dataset_from(aggregate_candles(ds1m.candles, 3), ds1m, "3m")
    ds5m = _dataset_from(aggregate_candles(ds1m.candles, 5), ds1m, "5m")
    reasons: list[str] = []
    checks: dict[str, bool] = {}

    def _ema_pair(ds: DataSet) -> tuple[float | None, float | None]:
        return (ema(ds.closes, int(scfg.get("ema_fast", 9))),
                ema(ds.closes, int(scfg.get("ema_slow", 21))))

    price = ds1m.last.close if ds1m.last else 0.0
    ema9_5, ema21_5 = _ema_pair(ds5m)
    ema9_3, ema21_3 = _ema_pair(ds3m)
    ema9_1, ema21_1 = _ema_pair(ds1m)
    vwap_5 = vwap(ds5m.highs, ds5m.lows, ds5m.closes, ds5m.volumes,
                  period=int(scfg.get("vwap_period", 48)))
    vwap_1 = vwap(ds1m.highs, ds1m.lows, ds1m.closes, ds1m.volumes,
                  period=int(scfg.get("vwap_period_1m", 60)))
    lookback = int(scfg.get("momentum_lookback_5m", 3))
    momentum_pct = None
    if len(ds5m.closes) > lookback and ds5m.closes[-lookback - 1] > 0:
        momentum_pct = ((ds5m.closes[-1] / ds5m.closes[-lookback - 1] - 1.0)
                        * 100.0)
    vol_ratio = volume_ratio(ds5m.volumes,
                             int(scfg.get("volume_period", 20)))
    atr_5 = atr_indicator(ds5m.highs, ds5m.lows, ds5m.closes, 14)

    # Chief hukm 2026-12-26: short/long dono. Simt trend se tay
    # hoti hai — 5m EMA9/21 jis taraf, wahi simt parkhi jati hai,
    # tamam sharaait usi simt mein mirror hoti hain. Dono simt ek
    # saath pass nahi ho sakti (EMA ek hi taraf hoga).
    directions = [str(d).lower() for d in scfg.get(
        "directions", ["long", "short"])]
    if ema9_5 is not None and ema21_5 is not None and ema9_5 < ema21_5:
        direction = "short"
    else:
        direction = "long"
    sign = 1.0 if direction == "long" else -1.0
    checks["direction_allowed"] = direction in directions
    if not checks["direction_allowed"]:
        reasons.append(f"simt {direction} config mein band hai")
    checks["5m_ema9_21"] = bool(
        ema9_5 is not None and ema21_5 is not None
        and sign * (ema9_5 - ema21_5) > 0)
    if not checks["5m_ema9_21"]:
        reasons.append("5m EMA9/21 simt ke saath nahi")
    checks["5m_vwap"] = bool(
        vwap_5 is not None and sign * (price - vwap_5) > 0)
    if not checks["5m_vwap"]:
        reasons.append("qeemat 5m VWAP ki simt wali taraf nahi")
    min_momentum = float(scfg.get("min_momentum_pct", 0.15))
    checks["5m_momentum"] = bool(
        momentum_pct is not None
        and sign * momentum_pct >= min_momentum)
    if not checks["5m_momentum"]:
        reasons.append(
            f"5m momentum {momentum_pct if momentum_pct is None else round(momentum_pct, 3)}% "
            f"simt {direction} ke liye {min_momentum}% se kam")
    # Anti-chase gate (Chief refine 2026-12-26): 20 distinct
    # signals mein momentum 0.85% se zyada walay 4 ke 4 haaray —
    # entry top par late hoti hai. Hadd config mein hai, shadow
    # saboot par jaiza hoga.
    max_momentum = float(scfg.get("max_momentum_abs_pct", 0.85))
    checks["momentum_not_chasing"] = bool(
        momentum_pct is not None and abs(momentum_pct) <= max_momentum)
    if not checks["momentum_not_chasing"]:
        reasons.append(
            f"5m momentum {momentum_pct if momentum_pct is None else round(momentum_pct, 3)}% "
            f"anti-chase hadd {max_momentum}% se zyada — late entry, reject")
    min_volume = float(scfg.get("min_volume_ratio", 1.5))
    checks["5m_volume"] = bool(
        vol_ratio is not None and vol_ratio >= min_volume)
    if not checks["5m_volume"]:
        reasons.append(
            f"5m volume ratio {vol_ratio if vol_ratio is None else round(vol_ratio, 2)} "
            f"< {min_volume}")
    checks["3m_ema9_21"] = bool(
        ema9_3 is not None and ema21_3 is not None
        and sign * (ema9_3 - ema21_3) > 0)
    if not checks["3m_ema9_21"]:
        reasons.append("3m EMA9/21 simt ke saath nahi")
    checks["1m_ema9_21"] = bool(
        ema9_1 is not None and ema21_1 is not None
        and sign * (ema9_1 - ema21_1) > 0)
    if not checks["1m_ema9_21"]:
        reasons.append("1m EMA9/21 simt ke saath nahi")
    checks["1m_vwap"] = bool(
        vwap_1 is not None and sign * (price - vwap_1) > 0)
    if not checks["1m_vwap"]:
        reasons.append("qeemat 1m VWAP ki simt wali taraf nahi")

    stop = target = None
    stop_distance_pct = None
    if price > 0 and atr_5:
        stop_distance = max(
            float(scfg.get("atr_stop_multiplier", 1.0)) * atr_5,
            price * float(scfg.get("min_stop_distance_pct", 0.25)) / 100.0)
        stop = price - sign * stop_distance
        target = price + sign * stop_distance * float(
            scfg.get("target_risk_reward", 1.5))
        stop_distance_pct = stop_distance / price * 100.0
    passed = all(checks.values()) and stop is not None
    return {
        "symbol": symbol.upper(), "passed": passed, "checks": checks,
        "direction": direction,
        "reasons": reasons, "price": price, "stop": stop,
        "target": target, "stop_distance_pct": (
            round(stop_distance_pct, 4)
            if stop_distance_pct is not None else None),
        "momentum_5m_pct": (round(momentum_pct, 4)
                            if momentum_pct is not None else None),
        "volume_ratio_5m": (round(vol_ratio, 3)
                            if vol_ratio is not None else None),
        "atr_5m": atr_5,
        "candles": {"1m": len(ds1m.candles), "3m": len(ds3m.candles),
                    "5m": len(ds5m.candles)},
        "candle_open_time_ms": (ds1m.last.open_time_ms if ds1m.last
                                else None),
        "source": ds1m.source, "fetched_at": ds1m.fetched_at,
    }


# ------------------------------------------------------------------
# Leverage hisaab: liquidation, fees notional par, funding
# ------------------------------------------------------------------

def liquidation_price(entry: float, leverage: float,
                      maintenance_margin_pct: float,
                      direction: str = "long") -> float:
    """Isolated liquidation qeemat (andaza, assumption label).

    Long: qeemat girnay par, short: qeemat barhnay par margin
    maintenance ke barabar reh jata hai:
    ulta move % = 100/leverage - maintenance_margin_pct.
    """
    drop_pct = 100.0 / float(leverage) - float(maintenance_margin_pct)
    sign = 1.0 if str(direction).lower() == "long" else -1.0
    return entry * (1.0 - sign * drop_pct / 100.0)


def liquidation_distance_pct(leverage: float,
                             maintenance_margin_pct: float) -> float:
    return 100.0 / float(leverage) - float(maintenance_margin_pct)


def trade_costs(notional: float, margin: float, config: dict,
                holding_minutes: float = 0.0) -> dict:
    """Fees + slippage + funding, notional par — margin ke % mein bhi.

    100x par margin 1 USDT ho to notional 100 USDT; 0.05% taker
    fees entry+exit par 0.10 USDT, yani margin ka 10% sirf fees.
    Yeh woh bojh hai jo quick profit ko kha jata hai.
    """
    cfg = lcfg(config)
    fee_pct = float(cfg.get("taker_fee_pct", 0.05))
    slippage_pct = float(cfg.get("slippage_pct", 0.02))
    funding_rate_pct = float(cfg.get("funding_rate_pct_per_8h", 0.01))
    entry_fee = notional * fee_pct / 100.0
    exit_fee = notional * fee_pct / 100.0
    slippage_cost = notional * slippage_pct / 100.0 * 2
    funding_cost = (notional * funding_rate_pct / 100.0
                    * max(0.0, holding_minutes) / 480.0)
    total = entry_fee + exit_fee + slippage_cost + funding_cost
    return {
        "entry_fee": round(entry_fee, 6), "exit_fee": round(exit_fee, 6),
        "slippage_cost": round(slippage_cost, 6),
        "funding_cost": round(funding_cost, 6),
        "total_cost": round(total, 6),
        "total_cost_margin_pct": (round(total / margin * 100.0, 3)
                                  if margin > 0 else None),
        "assumptions": (
            f"taker fees {fee_pct}% entry+exit notional par, slippage "
            f"{slippage_pct}% dono taraf, funding {funding_rate_pct}% "
            "per 8h prorated — sab farzi assumption, asal exchange "
            "fee ka dawa nahi"),
    }


def leverage_plan(signal: dict, balance: float, leverage: float,
                  config: dict) -> dict:
    """Ek signal ka ek leverage par poora hisaab + gate jaanch.

    Gates: stop liquidation se pehle aur mehfooz faaslay par ho
    (stop distance <= liquidation distance x safety factor),
    target round-trip cost ka tay guna ho, margin balance ka tay
    hissa ho (martingale mana: haar ke baad margin nahi barhta).
    """
    cfg = lcfg(config)
    entry = float(signal["price"])
    stop = float(signal["stop"])
    target = float(signal["target"])
    maintenance = float(cfg.get("maintenance_margin_pct", 0.5))
    # Seekhne wala loop aadha size keh sakta hai; scale kabhi 1 se
    # zyada nahi (risk barhana mana hai).
    size_scale = min(1.0, max(0.0, float(
        signal.get("learning_size_scale", 1.0))))
    margin = (balance * float(cfg.get("margin_pct_of_balance", 10.0))
              / 100.0 * size_scale)
    notional = margin * float(leverage)
    direction = str(signal.get("direction", "long")).lower()
    sign = 1.0 if direction == "long" else -1.0
    liq_price = liquidation_price(entry, leverage, maintenance, direction)
    liq_distance = liquidation_distance_pct(leverage, maintenance)
    stop_distance_pct = sign * (entry - stop) / entry * 100.0
    target_distance_pct = sign * (target - entry) / entry * 100.0
    costs = trade_costs(notional, margin, config,
                        holding_minutes=float(
                            cfg.get("time_stop_minutes", 60)))
    round_trip_cost_pct = (
        (float(cfg.get("taker_fee_pct", 0.05))
         + float(cfg.get("slippage_pct", 0.02))) * 2)
    reasons: list[str] = []
    safety = float(cfg.get("stop_liquidation_safety_factor", 0.7))
    if sign * (stop - liq_price) <= 0:
        reasons.append(
            f"stop {stop:.6f} liquidation {liq_price:.6f} ke paar "
            "hai — signal reject")
    elif stop_distance_pct > liq_distance * safety:
        reasons.append(
            f"stop faasla {stop_distance_pct:.3f}% liquidation faaslay "
            f"{liq_distance:.3f}% ke {safety} guna se zyada hai — "
            "signal reject")
    min_multiple = float(cfg.get("min_target_cost_multiple", 3.0))
    if target_distance_pct < round_trip_cost_pct * min_multiple:
        reasons.append(
            f"target faasla {target_distance_pct:.3f}% round-trip cost "
            f"{round_trip_cost_pct:.3f}% ke {min_multiple} guna se kam "
            "hai — fees edge kha jayengi, reject")
    if margin <= 0 or balance <= 0:
        reasons.append("balance/margin sifar hai — account khatam")
    gross_win = notional * target_distance_pct / 100.0
    gross_loss = notional * stop_distance_pct / 100.0
    return {
        "leverage": leverage, "direction": direction,
        "entry": entry, "stop": stop,
        "target": target, "margin": round(margin, 6),
        "notional": round(notional, 6),
        "liquidation_price": round(liq_price, 8),
        "liquidation_distance_pct": round(liq_distance, 4),
        "stop_distance_pct": round(stop_distance_pct, 4),
        "target_distance_pct": round(target_distance_pct, 4),
        "costs": costs,
        "net_if_target": round(gross_win - costs["total_cost"], 6),
        "net_if_stop": round(-gross_loss - costs["total_cost"], 6),
        "net_if_liquidation": round(-margin, 6),
        "eligible": not reasons, "reasons": reasons,
    }


# ------------------------------------------------------------------
# Ledger: do sleeve (50x / 100x), har ek farzi 10 USDT alag
# ------------------------------------------------------------------

def new_experiment(config: dict, created: str = "") -> dict:
    cfg = lcfg(config)
    initial = float(cfg.get("initial_capital_per_sleeve", 10.0))
    sleeves = {}
    for leverage in cfg.get("leverages", [50, 100]):
        sleeves[f"{int(leverage)}x"] = {
            "leverage": int(leverage), "initial_capital": initial,
            "balance": initial, "open_trade": None,
            "closed_trades": [], "halted": False, "halt_reason": None}
    return {
        "paper_only": True, "shadow_only": True,
        "warning": ("Leverage SHADOW experiment hai: sirf farzi paisa, "
                    "asal order/login kabhi nahi. 50x/100x par chhota "
                    "ulta move liquidation le aata hai aur fees "
                    "notional par lagti hain. Quick profit zamanat nahi."),
        "created": created or datetime.now(PKT).isoformat(),
        "sleeves": sleeves, "signal_log": []}


def load_experiment(path: str | Path, config: dict) -> dict:
    path = Path(path)
    if not path.exists():
        return new_experiment(config)
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not data.get("shadow_only"):
        raise LeverageError("leverage ledger shadow_only nahi — ruk gaya")
    return data


def save_experiment(path: str | Path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    tmp.replace(path)


def _day_loss(sleeve: dict, day: str) -> float:
    return -sum(float(t["pnl"]) for t in sleeve["closed_trades"]
                if str(t.get("exit_at", ""))[:10] == day
                and float(t["pnl"]) < 0)



def daily_loss_diagnostic(sleeve: dict, config: dict, day: str) -> dict:
    """Claude 2026-12-25 06:56 diagnostic: gross hadd barqarar
    (QAIDA-TABDEELI net par le jana hoga); gross/net/overshoot log.
    Jaiza 30 trading days par."""
    cfg = lcfg(config)
    limit = (float(sleeve["initial_capital"])
             * float(cfg.get("daily_loss_limit_pct", 20.0)) / 100.0)
    gross = net = 0.0
    hit_at = None
    for t in sleeve["closed_trades"]:
        if str(t.get("exit_at", ""))[:10] != day:
            continue
        pnl = float(t["pnl"]); net += pnl
        if pnl < 0:
            gross += -pnl
            if hit_at is None and gross >= limit:
                hit_at = t.get("exit_at")
    return {"day": day, "gross_loss": round(gross, 6),
            "net_pnl": round(net, 6), "daily_loss_limit": round(limit, 6),
            "limit_hit": gross >= limit, "limit_hit_at": hit_at,
            "overshoot": round(max(gross - limit, 0.0), 6),
            "basis": "gross_losing_pnl"}

def shadow_loss_decomposition_rows(sleeve: dict, config: dict) -> list:
    """ChatGPT 2026-12-25 07:56 diagnostic: har band shadow trade
    ki loss decomposition. Gross daily-loss hadd barqarar, overshoot
    sirf diagnostic permission nahi; record inconsistent ho to
    MODEL_UNVERIFIED/INVALID_DATA, chupke se exclude nahi.
    Giveback sirf valid post-entry MFE v2 se (mfe_price_r)."""
    cfg = lcfg(config)
    limit = (float(sleeve["initial_capital"])
             * float(cfg.get("daily_loss_limit_pct", 20.0)) / 100.0)
    rows, gross_by_day = [], {}
    for t in sleeve["closed_trades"]:
        day = str(t.get("exit_at", ""))[:10]
        pnl = float(t["pnl"])
        if pnl < 0:
            gross_by_day[day] = gross_by_day.get(day, 0.0) - pnl
    for t in sleeve["closed_trades"]:
        day = str(t.get("exit_at", ""))[:10]
        costs = t.get("costs") or {}
        gross_loss = round(gross_by_day.get(day, 0.0), 6)
        net = float(t["pnl"])
        gross = t.get("gross_pnl_before_costs")
        total_cost = costs.get("total_cost")
        consistent = (gross is not None and total_cost is not None
                      and abs((float(gross) - float(total_cost))
                              - net) < 1e-4)
        rows.append({
            "sleeve_id": f"{sleeve['leverage']}x",
            "trade_id": t.get("trade_id") or t.get("signal_id"),
            "event_id": t.get("event_id"),
            "leverage_label": f"{sleeve['leverage']}x",
            "symbol": t.get("symbol"),
            "entry_ts": t.get("opened_at"), "exit_ts": t.get("exit_at"),
            "entry_price": t.get("entry"), "exit_price": t.get("exit"),
            "gross_pnl_usdt": gross,
            "fees_usdt": (round(costs["entry_fee"]+costs["exit_fee"],6) if costs.get("entry_fee") is not None else None),
            "slippage_usdt": costs.get("slippage_cost"),
            "funding_usdt": costs.get("funding_cost"),
            "other_costs_usdt": None,
            "total_costs_usdt": total_cost,
            "net_pnl_usdt": net,
            "gross_daily_loss_usdt": gross_loss,
            "daily_loss_limit_usdt": round(limit, 6),
            "limit_overshoot_usdt": round(max(gross_loss - limit, 0.0), 6),
            "mfe_r": t.get("mfe_price_r"), "mae_r": t.get("mae_r_v2",
                                                       t.get("mae_r")),
            "giveback_r": t.get("giveback_r"),
            "exit_reason": t.get("exit_reason"),
            "liquidation_model_version": t.get(
                "liquidation_model_version"),
            "data_quality_status": ("OK" if consistent
                                    else "MODEL_UNVERIFIED")})
    return rows


def daily_loss_audit(sleeve: dict, config: dict) -> dict:
    """Rozana gross/net/overshoot audit; 95% completeness se kam ho
    to performance natija roka jayega (ChatGPT 07:56)."""
    rows = shadow_loss_decomposition_rows(sleeve, config)
    days = sorted({str(r["exit_ts"])[:10] for r in rows if r["exit_ts"]})
    ok = sum(1 for r in rows if r["data_quality_status"] == "OK")
    completeness = round(100 * ok / len(rows), 2) if rows else None
    return {"sleeve_id": f"{sleeve['leverage']}x",
            "closed_trades": len(rows),
            "stage": ("preliminary_30" if len(rows) >= 30 else
                      "descriptive_below_30"),
            "exploratory_at": 50, "strong_at": 100,
            "ledger_completeness_pct": completeness,
            "performance_conclusion_allowed": (
                completeness is not None and completeness >= 95.0),
            "days": {d: daily_loss_diagnostic(sleeve, config, d)
                     for d in days},
            "gross_limit_unchanged": True,
            "merge_into_live_account": False}


def _trades_on_day(sleeve: dict, day: str) -> int:
    return sum(1 for t in sleeve["closed_trades"]
               if str(t.get("exit_at", ""))[:10] == day)


def open_shadow_trade(experiment: dict, signal: dict, config: dict,
                      now: datetime | None = None) -> list[dict]:
    """Signal par dono sleeve mein farzi trade kholo (jo eligible ho).

    Har sleeve alag parkhi jati hai: 100x gate par ruk sakti hai
    jabke 50x khul jaye — yehi muqabla asal saboot hai.
    """
    cfg = lcfg(config)
    now = now or datetime.now(PKT)
    day = now.strftime("%Y-%m-%d")
    opened = []
    # Claude 2026-12-25 02:56 diagnostic: dono sleeves ek signal_id,
    # reentry/cooldown sirf flag — qaida (cooldown) lagu nahi.
    signal_id = f"{signal['symbol']}:{signal.get('candle_open_time_ms')}"
    prior = [t for sl in experiment["sleeves"].values()
             for t in sl["closed_trades"] if t["symbol"] == signal["symbol"]]
    exits = [datetime.fromisoformat(t["exit_at"]) for t in prior
             if t.get("exit_at")]
    minutes_since = (round((now - max(exits)).total_seconds() / 60.0, 2)
                     if exits else None)
    reentry_no = len({t.get("signal_id") or t.get("opened_at")
                      for t in prior}) + 1
    would_block = minutes_since is not None and minutes_since < 60
    for key, sleeve in experiment["sleeves"].items():
        if sleeve.get("halted") or sleeve.get("open_trade"):
            continue
        if sleeve["balance"] <= 0:
            sleeve["halted"] = True
            sleeve["halt_reason"] = "balance khatam"
            continue
        daily_limit = (float(sleeve["initial_capital"])
                       * float(cfg.get("daily_loss_limit_pct", 20.0))
                       / 100.0)
        if _day_loss(sleeve, day) >= daily_limit:
            continue
        if _trades_on_day(sleeve, day) >= int(
                cfg.get("max_trades_per_day", 10)):
            continue
        plan = leverage_plan(signal, float(sleeve["balance"]),
                             float(sleeve["leverage"]), config)
        if not plan["eligible"]:
            continue
        trade = {
            "symbol": signal["symbol"], "leverage": sleeve["leverage"],
            "direction": plan["direction"],
            "entry": plan["entry"], "stop": plan["stop"],
            "target": plan["target"],
            "liquidation_price": plan["liquidation_price"],
            "margin": plan["margin"], "notional": plan["notional"],
            "quantity": plan["notional"] / plan["entry"],
            "opened_at": now.isoformat(),
            "entry_candle_open_time_ms": signal.get(
                "candle_open_time_ms"),
            "signal": {k: signal.get(k) for k in (
                "momentum_5m_pct", "volume_ratio_5m",
                "stop_distance_pct", "checks")},
            "order_book_depth": signal.get("order_book_depth"),
            "source": signal.get("source"), "shadow_only": True,
            "signal_id": signal_id, "reentry_no": reentry_no,
            "minutes_since_last_exit": minutes_since,
            "would_block_cooldown": would_block}
        sleeve["open_trade"] = trade
        opened.append({"sleeve": key, **trade, "plan": plan})
    experiment.setdefault("signal_log", []).append({
        "at": now.isoformat(), "symbol": signal["symbol"],
        "price": signal["price"], "passed": signal["passed"],
        "direction": signal.get("direction", "long"),
        "opened_sleeves": [o["sleeve"] for o in opened],
        "candle_open_time_ms": signal.get("candle_open_time_ms")})
    return opened


def open_first_eligible_signal(experiment: dict, passed: list,
                               config: dict,
                               now: datetime | None = None):
    """Pehla signal gate par rukay to agla eligible try karo.

    Gemini Agent 1 hourly 2026-12-25 03:56: bug fix, selection
    bias nahi — tartib deterministic (scan tartib), gates bilkul
    sakht barqarar, har skipped signal wajah ke saath log hota
    hai. Account-level rukawat (sab sleeves khuli/halted/daily
    hadd) par aagay try nahi — woh signal ki khami nahi.
    Returns (opened, skipped) jahan skipped har rukay signal ki
    {symbol, reasons} fehrist hai.
    """
    cfg = lcfg(config)
    now = now or datetime.now(PKT)
    day = now.strftime("%Y-%m-%d")
    skipped = []
    for signal in passed:
        available = []
        for key, sleeve in experiment["sleeves"].items():
            if sleeve.get("halted") or sleeve.get("open_trade"):
                continue
            if sleeve["balance"] <= 0:
                continue
            daily_limit = (float(sleeve["initial_capital"])
                           * float(cfg.get("daily_loss_limit_pct", 20.0))
                           / 100.0)
            if _day_loss(sleeve, day) >= daily_limit:
                continue
            if _trades_on_day(sleeve, day) >= int(
                    cfg.get("max_trades_per_day", 10)):
                continue
            available.append(key)
        if not available:
            skipped.append({"symbol": signal["symbol"],
                            "reasons": ["account-level rukawat: "
                                        "koi sleeve dastiyab nahi"]})
            break
        opened = open_shadow_trade(experiment, signal, config, now=now)
        if opened:
            return opened, skipped
        reasons = []
        for key in available:
            sleeve = experiment["sleeves"][key]
            plan = leverage_plan(signal, float(sleeve["balance"]),
                                 float(sleeve["leverage"]), config)
            reasons.extend(f"{key}: {r}" for r in plan["reasons"])
        skipped.append({"symbol": signal["symbol"], "reasons": reasons})
        if experiment.get("signal_log"):
            experiment["signal_log"][-1]["skipped_reasons"] = reasons
    return [], skipped


def check_shadow_exit(experiment: dict, sleeve_key: str,
                      candles_1m: list[Candle], config: dict,
                      now: datetime | None = None) -> dict | None:
    """Khuli shadow trade ka exit band 1m candles par parkho.

    Entry candle ke BAAD wali candles hi dekhi jati hain
    (lookahead nahi). Tartib: candle open liquidation se neechay
    khulay (gap) to liquidation; warna low stop ko chhuay to stop;
    high target ko chhuay to target; ek candle mein stop aur
    target dono hon to mehfooz qaida stop pehle.

    MAX-HOLD PEHLE (Chief hukm 2026-12-26 15:37 PKT, doosray bot
    ka sabak): time-stop horizon unconditional hai. Stop/target/
    liquidation sirf un candles par ginay jayenge jo horizon ke
    andar band huin — horizon ke baad target lagay to woh jeet
    nahi, trade horizon par aakhri in-horizon band qeemat par
    time-stop band hogi. In-horizon candle hi na ho aur waqt
    guzar gaya ho to data_gap nishan, qeemat ka andaza nahi.
    Qismat system nahi hai.
    """
    cfg = lcfg(config)
    now = now or datetime.now(PKT)
    sleeve = experiment["sleeves"][sleeve_key]
    trade = sleeve.get("open_trade")
    if not trade:
        return None
    entry_ms = trade.get("entry_candle_open_time_ms") or 0
    # Claude 2026-12-25 04:56 audit: signal candle ke baad wali
    # candle entry walay minute mein khulti hai, us ka high/low
    # entry se pehle ki harkat rakhta hai (UCN/BMT pehli minute
    # exit). Sirf woh candle parkho jo entry ke baad khuli ho;
    # entry minute uncovered darj hai.
    opened_dt = datetime.fromisoformat(trade["opened_at"])
    first_clean_ms = int((opened_dt.replace(second=0, microsecond=0)
                          + timedelta(minutes=1)).timestamp() * 1000)
    trade["exit_uncovered_seconds"] = int(
        (first_clean_ms / 1000) - opened_dt.timestamp())
    later = sorted(
        [c for c in candles_1m
         if c.open_time_ms is not None
         and c.open_time_ms > entry_ms
         and c.open_time_ms >= first_clean_ms],
        key=lambda c: c.open_time_ms)
    # Max-hold deadline sab se pehle tay: horizon ke baad band
    # honay wali candle stop/target ke liye ginni hi nahi jayegi.
    time_stop_minutes = float(cfg.get("time_stop_minutes", 60))
    deadline = opened_dt + timedelta(minutes=time_stop_minutes)
    deadline_ms = int(deadline.timestamp() * 1000)
    in_horizon = [c for c in later
                  if c.open_time_ms + 60_000 <= deadline_ms]
    exit_price = exit_reason = None
    exit_at = now
    direction = str(trade.get("direction", "long")).lower()
    sign = 1.0 if direction == "long" else -1.0
    for candle in in_horizon:
        # Gap liquidation ke paar khulay to liquidation; ek candle
        # mein stop+target dono hon to mehfooz qaida stop pehle —
        # dono simt mein yehi tartib hai.
        if sign * (candle.open - trade["liquidation_price"]) <= 0:
            exit_price, exit_reason = trade["liquidation_price"], "liquidation"
        elif (candle.low <= trade["stop"] if sign > 0
              else candle.high >= trade["stop"]):
            exit_price, exit_reason = trade["stop"], "stop"
        elif (candle.high >= trade["target"] if sign > 0
              else candle.low <= trade["target"]):
            exit_price, exit_reason = trade["target"], "target"
        if exit_reason:
            exit_at = datetime.fromtimestamp(
                (candle.open_time_ms + 60_000) / 1000, tz=PKT)
            break
    opened_at = opened_dt
    if exit_reason is None:
        if now < deadline:
            return None
        if not in_horizon:
            # Waqt guzar gaya, horizon ke andar ki qeemat hi nahi:
            # data_gap saaf nishan, andazay se band nahi hogi.
            trade["data_gap"] = True
            trade["data_gap_reason"] = (
                "max-hold guzar gaya, in-horizon band candle nahi")
            trade["max_hold_deadline"] = deadline.isoformat()
            return None
        exit_price, exit_reason = in_horizon[-1].close, "time_stop"
        exit_at = deadline
    holding_minutes = max(
        0.0, (exit_at - opened_at).total_seconds() / 60.0)
    margin = float(trade["margin"])
    notional = float(trade["notional"])
    costs = trade_costs(notional, margin, config,
                        holding_minutes=holding_minutes)
    if exit_reason == "liquidation":
        pnl = -margin  # poora margin gaya; fees is ke andar ginni gayi
        outcome = "liquidation"
    else:
        gross = sign * notional * (exit_price / trade["entry"] - 1.0)
        pnl = gross - costs["total_cost"]
        pnl = max(pnl, -margin)
        outcome = "win" if pnl > 0 else ("lose" if pnl < 0 else "breakeven")
    closed = {**trade, "exit": exit_price, "exit_reason": exit_reason,
              "max_hold_deadline": deadline.isoformat(),
              "outcome": outcome, "pnl": round(pnl, 6),
              "gross_pnl_before_costs": round(
                  pnl + costs["total_cost"], 6),
              "costs": costs, "holding_minutes": round(holding_minutes, 2),
              "mfe_price_r": trade.get("mfe_r_v2", trade.get("mfe_r")),
              "exit_price_r": (round(sign * (exit_price - float(trade["entry"]))
                               / abs(float(trade["entry"]) - float(trade["stop"])), 4)
                               if float(trade["entry"]) != float(trade["stop"]) else None),
              "giveback_r": None, "time_to_mfe": trade.get("mfe_at"),
              "exit_at": exit_at.isoformat()}
    if closed["mfe_price_r"] is not None and closed["exit_price_r"] is not None:
        closed["giveback_r"] = round(
            float(closed["mfe_price_r"]) - closed["exit_price_r"], 4)
    sleeve["balance"] = round(float(sleeve["balance"]) + pnl, 6)
    sleeve["closed_trades"].append(closed)
    sleeve["open_trade"] = None
    if sleeve["balance"] <= 0:
        sleeve["balance"] = 0.0
        sleeve["halted"] = True
        sleeve["halt_reason"] = "balance khatam (liquidation/nuqsan)"
    return closed


def sleeve_stats(sleeve: dict, day: str | None = None,
                 config: dict | None = None) -> dict:
    closed = sleeve["closed_trades"]
    wins = [t for t in closed if t["outcome"] == "win"]
    losses = [t for t in closed if t["outcome"] == "lose"]
    liquidations = [t for t in closed if t["outcome"] == "liquidation"]
    total_pnl = round(sum(float(t["pnl"]) for t in closed), 6)
    total_costs = round(sum(float(t["costs"]["total_cost"])
                            for t in closed), 6)
    day = day or datetime.now(PKT).strftime("%Y-%m-%d")
    day_pnl = round(sum(float(t["pnl"]) for t in closed
                        if str(t.get("exit_at", ""))[:10] == day), 6)
    return {
        "leverage": sleeve["leverage"],
        "balance": round(float(sleeve["balance"]), 6),
        "initial_capital": sleeve["initial_capital"],
        "closed_trades": len(closed), "win": len(wins),
        "lose": len(losses), "liquidation": len(liquidations),
        "win_ratio_pct": (round(len(wins) / len(closed) * 100, 2)
                          if closed else None),
        "total_pnl": total_pnl, "total_costs": total_costs,
        # Claude 2026-12-25: kharch se pehle ka PnL alag
        "gross_pnl_before_costs": round(total_pnl + total_costs, 6),
        # Gemini 2026-12-25 05:56 diagnostic: cost-drag attribution,
        # qaida nahi badalta
        "cost_drag_attribution": {
            "gross_pnl": round(total_pnl + total_costs, 6),
            "total_costs": total_costs, "net_pnl": total_pnl,
            "cost_to_gross_abs_ratio": (
                round(total_costs / abs(total_pnl + total_costs), 6)
                if (total_pnl + total_costs) else None),
            "avg_cost_to_risk_ratio": (
                round(sum(float(t["costs"]["total_cost"]) /
                          float(t["margin"]) for t in closed
                          if float(t.get("margin") or 0) > 0)
                      / len(closed), 6) if closed else None),
            "signal_failure_vs_cost_drag": (
                "cost_drag" if total_pnl < 0
                and (total_pnl + total_costs) >= 0
                else ("gross_negative" if total_pnl < 0
                      else "net_positive"))},
        "expectancy_per_trade": (round(total_pnl / len(closed), 6)
                                 if closed else None),
        "biggest_loss": (round(min(float(t["pnl"]) for t in closed), 6)
                         if closed else None),
        "day": day, "day_pnl_after_fees": day_pnl,
        "daily_loss_diagnostic": (daily_loss_diagnostic(sleeve, config, day)
                                  if config else None),
        "by_direction": {
            d: {"closed": sum(1 for t in closed
                              if t.get("direction", "long") == d),
                "win": sum(1 for t in closed
                           if t.get("direction", "long") == d
                           and t["outcome"] == "win"),
                "lose": sum(1 for t in closed
                            if t.get("direction", "long") == d
                            and t["outcome"] in ("lose", "liquidation")),
                "pnl": round(sum(float(t["pnl"]) for t in closed
                                 if t.get("direction", "long") == d), 6)}
            for d in ("long", "short")},
        "open_trade": (sleeve["open_trade"]["symbol"]
                       if sleeve.get("open_trade") else None),
        "alive": not sleeve.get("halted") and sleeve["balance"] > 0,
        "halt_reason": sleeve.get("halt_reason")}


def render_leverage_report(experiment: dict, config: dict) -> str:
    cfg = lcfg(config)
    lines = [
        "# Leverage Shadow Experiment Report (50x / 100x, farzi paisa)",
        "",
        "Sirf shadow hai — asal paisa/order/login kabhi nahi. Live "
        "1,000 USDT aur 10 USDT challenge alag hain. Quick profit "
        "zamanat nahi; fees notional par lagti hain aur chhota ulta "
        "move liquidation le aata hai.",
        "",
        f"- Maintenance margin assumption: "
        f"{cfg.get('maintenance_margin_pct', 0.5)}% | taker fees "
        f"assumption: {cfg.get('taker_fee_pct', 0.05)}% entry+exit "
        f"notional par | slippage {cfg.get('slippage_pct', 0.02)}% "
        f"dono taraf | funding {cfg.get('funding_rate_pct_per_8h', 0.01)}%"
        "/8h prorated (sab farzi assumption)",
        f"- Margin per trade: balance ka "
        f"{cfg.get('margin_pct_of_balance', 10.0)}% (martingale mana) | "
        f"rozana nuqsan hadd initial ka "
        f"{cfg.get('daily_loss_limit_pct', 20.0)}% | time-stop "
        f"{cfg.get('time_stop_minutes', 60)} minute",
        "",
    ]
    for key in sorted(experiment["sleeves"]):
        s = sleeve_stats(experiment["sleeves"][key], config=config)
        lines += [
            f"## {key} sleeve",
            f"- Balance: **{s['balance']:.4f} USDT** "
            f"(shuru {s['initial_capital']:.2f}) | haalat: "
            f"{'zinda' if s['alive'] else 'KHATAM/HALT: ' + str(s['halt_reason'])}",
            f"- Band trades: {s['closed_trades']} | win {s['win']} | "
            f"lose {s['lose']} | liquidation {s['liquidation']} | "
            f"win ratio {s['win_ratio_pct']}%",
            f"- Net munafa/nuqsan fees ke baad: {s['total_pnl']:+.4f} USDT "
            f"| kul costs {s['total_costs']:.4f} USDT | expectancy "
            f"{s['expectancy_per_trade']} USDT/trade | sab se bara "
            f"nuqsan {s['biggest_loss']} USDT",
            f"- Aaj ({s['day']}) ka net fees ke baad: "
            f"{s['day_pnl_after_fees']:+.4f} USDT "
            "(daily quick profit ka asal hisaab yehi hai)",
            f"- Khuli shadow trade: {s['open_trade']}",
            "",
        ]
    lines += [
        "## Asal paisay ki shart",
        "- Wahi sakht pass shartein: kam az kam 150-200 paper trades, "
        "fees ke baad positive expectancy, profit factor 1.5+, max "
        "drawdown 12% se kam, aur Chief ka khud hukm. Is experiment "
        "ka natija akela asal leverage ki ijazat nahi hai.",
        "",
    ]
    return "\n".join(lines)


def reconcile_leverage_experiment(experiment: dict) -> dict:
    """Claude 2026-12-25 diagnostic: har sleeve ka hisaab dobara.

    initial + band PnL = darj balance hona chahiye (margin open par
    balance se kata nahi jata, PnL band honay par lagta hai).
    Farq ho to mismatch nishan, chupke se theek nahi.
    """
    out = {}
    for key, sleeve in experiment["sleeves"].items():
        expected = round(float(sleeve["initial_capital"]) + sum(
            float(t["pnl"]) for t in sleeve["closed_trades"]), 6)
        actual = round(float(sleeve["balance"]), 6)
        out[key] = {"expected_balance": expected, "actual_balance": actual,
                    "mismatch": round(actual - expected, 6),
                    "ok": abs(actual - expected) < 1e-6,
                    "distinct_signals": len({
                        t.get("signal_id") or t.get("opened_at")
                        for t in sleeve["closed_trades"]})}
    return out
