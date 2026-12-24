"""8-point checklist (design v4, crypto spot) — tamam 8 lazmi, ek adhoora = trade nahi.

Har point ka pass/fail aur wajah wapas aati hai taake ledger aur report
mein exact likha ja sakay ke trade kyun hui ya kyun nahi hui.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import indicators
from .data import DataSet
from .risk import risk_amount, risk_reward


@dataclass
class Point:
    key: str
    name: str
    passed: bool
    reason: str


@dataclass
class ChecklistResult:
    symbol: str
    entry: float
    stop: float
    target: float
    risk_reward: float
    risk_amount: float
    currency: str = "USDT"
    atr: float | None = None
    support_low: float | None = None
    support_high: float | None = None
    distance_above_support_pct: float | None = None
    distance_in_atr: float | None = None
    points: list[Point] = field(default_factory=list)
    confirmations: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(p.passed for p in self.points)

    @property
    def failed_keys(self) -> list[str]:
        return [p.key for p in self.points if not p.passed]

    def summary(self) -> str:
        lines = [f"{self.symbol}: {'PASS — trade jaiz' if self.passed else 'FAIL — trade nahi'}"
                 f" | entry {self.entry:.4f} stop {self.stop:.4f} "
                 f"target {self.target:.4f} RR 1:{self.risk_reward:.2f} "
                 f"risk {self.currency} {self.risk_amount:,.2f}"]
        for p in self.points:
            lines.append(f"  ({p.key}) {p.name}: {'PASS' if p.passed else 'FAIL'} — {p.reason}")
        if self.support_low is not None:
            dist = (f"{self.distance_above_support_pct:.1f}% oopar"
                    if self.distance_above_support_pct is not None else "?")
            atr_txt = (f", distance {self.distance_in_atr:.2f} ATR"
                       if self.distance_in_atr is not None else "")
            lines.append(f"  Support zone {self.support_low:.4f}-"
                         f"{self.support_high:.4f} | qeemat {dist}{atr_txt}"
                         " (sirf metric, live filter nahi)")
        lines.append(f"  Tasdeeq ({len(self.confirmations)}): "
                     + (", ".join(self.confirmations) or "koi nahi"))
        return "\n".join(lines)


def evaluate(dataset: DataSet, config: dict, *, capital: float,
             closed_trades: int = 0, major_news: bool = False,
             consecutive_losses: int = 0, losses_today: int = 0,
             market_strong: bool = False,
             entry_zone: tuple[float, float] | None = None) -> ChecklistResult:
    """Watchlist pair ko 8-point checklist par parkho.

    major_news / losses jaisi maloomat bahir se aati hain (khabar code
    andazay se nahi parh sakta) — agent/Chief inhein tay karke deta hai.
    """
    cfg = config["checklist"]
    closes, highs, lows, volumes = (dataset.closes, dataset.highs,
                                    dataset.lows, dataset.volumes)
    if not closes:
        raise ValueError("data khaali hai")
    entry = closes[-1]
    points: list[Point] = []
    confirmations: list[str] = []

    # Support zone pehle tay karo — (b), (d), (h) isi par khaday hain.
    zone = entry_zone or _config_zone(config, dataset.symbol)
    sr = indicators.support_resistance(highs, lows, int(cfg["support_lookback_bars"]))
    if zone is None and sr is not None:
        zone = (sr["support_low"], sr["support_high"])
    resistance = sr["resistance"] if sr else None

    # Stop: support ke neechay ya ATR volatility ke mutabiq, jo zyada
    # mehfooz (neechay) ho — crypto ki aam harkat stop ko na chhu le.
    atr_now = indicators.atr(highs, lows, closes, int(cfg["atr_period"]))
    candidates = []
    if zone is not None:
        candidates.append(zone[0] * (1 - float(cfg["stop_buffer_pct"]) / 100.0))
    if atr_now:
        candidates.append(entry - float(cfg["atr_stop_multiplier"]) * atr_now)
    stop = min(candidates) if candidates else entry * 0.97
    if stop >= entry:
        stop = entry * (1 - float(cfg["min_stop_distance_pct"]) / 100.0)
    # Stop bohat qareeb ho to kam az kam hadd tak door karo.
    min_stop = entry * (1 - float(cfg["min_stop_distance_pct"]) / 100.0)
    if stop > min_stop:
        stop = min_stop
    stop_distance_pct = (entry - stop) / entry * 100.0
    target = entry + float(cfg["target_risk_reward"]) * (entry - stop)
    rr = risk_reward(entry, stop, target)
    risk_amt = risk_amount(capital, closed_trades, config)

    # (a) Trend: 20-din ausat se oopar aur ausat oopar ja rahi ho.
    sma_now = indicators.sma(closes, int(cfg["sma_period"]))
    slope = int(cfg["sma_slope_lookback"])
    sma_prev = (indicators.sma(closes[:-slope], int(cfg["sma_period"]))
                if len(closes) > slope else None)
    if sma_now is None:
        points.append(Point("a", "Trend", False,
                            f"data kam hai, {cfg['sma_period']}-din ausat nahi ban sakti"))
    elif entry <= sma_now:
        points.append(Point("a", "Trend", False,
                            f"qeemat {entry:.4f} {cfg['sma_period']}-din ausat "
                            f"{sma_now:.4f} se neechay hai"))
    elif sma_prev is not None and sma_now <= sma_prev:
        points.append(Point("a", "Trend", False,
                            f"{cfg['sma_period']}-din ausat neechay ja rahi hai"))
    else:
        points.append(Point("a", "Trend", True,
                            f"qeemat {entry:.4f} ausat {sma_now:.4f} se oopar, ausat barh rahi hai"))

    # (b) Jagah: support/demand zone ke qareeb.
    if zone is None:
        points.append(Point("b", "Support zone", False,
                            "support/entry zone tay nahi hai"))
    else:
        above_pct = (entry - zone[1]) / zone[1] * 100.0
        if entry < zone[0]:
            points.append(Point("b", "Support zone", False,
                                f"qeemat {entry:.4f} support zone {zone[0]:.4f}-{zone[1]:.4f} se neechay toot gayi hai"))
        elif above_pct <= float(cfg["support_tolerance_pct"]):
            points.append(Point("b", "Support zone", True,
                                f"qeemat zone {zone[0]:.4f}-{zone[1]:.4f} ke qareeb hai ({above_pct:.1f}% oopar)"))
        else:
            points.append(Point("b", "Support zone", False,
                                f"qeemat zone se {above_pct:.1f}% oopar hai, darmiyan mein latki hai"))

    # (c) Teen tasdeeq: structure, momentum, volume (+ market izafi).
    if indicators.structure_uptrend(highs, lows, int(cfg["support_lookback_bars"])):
        confirmations.append("structure HH/HL ya support qaim")
    rsi_now = indicators.rsi(closes, int(cfg["rsi_period"]))
    macd_now = indicators.macd(closes, int(cfg["macd_fast"]),
                               int(cfg["macd_slow"]), int(cfg["macd_signal"]))
    momentum = False
    rsi_prev = indicators.rsi(closes[:-1], int(cfg["rsi_period"])) if len(closes) > 1 else None
    if indicators.bullish_rsi_divergence(closes, int(cfg["rsi_period"])):
        momentum = True
    elif (rsi_now is not None and float(cfg["rsi_min"]) <= rsi_now <= float(cfg["rsi_max"])
          and macd_now is not None and macd_now["histogram"] > 0
          and macd_now["histogram"] >= macd_now["prev_histogram"]):
        momentum = True
    elif (rsi_now is not None and rsi_prev is not None
          and rsi_now > rsi_prev and rsi_now >= 45
          and macd_now is not None
          and macd_now["histogram"] > macd_now["prev_histogram"]):
        # Reversal nishani: RSI aur MACD histogram dono palat rahay hain.
        momentum = True
    if momentum:
        confirmations.append(
            f"momentum (RSI {rsi_now:.1f})" if rsi_now is not None else "momentum")
    # Volume tasdeeq: haaliya 3 din mein kisi green candle par aam se zyada volume.
    vol_ratio = None
    for back in range(min(3, len(dataset.candles))):
        candle = dataset.candles[-1 - back]
        ratio = indicators.volume_ratio(
            volumes[:len(volumes) - back], int(cfg["volume_average_period"]))
        if (candle.close > candle.open and ratio is not None
                and ratio >= float(cfg["volume_ratio_min"])):
            vol_ratio = ratio
            break
    if vol_ratio is not None:
        confirmations.append(f"volume green candle par (ausat ka {vol_ratio:.2f} guna)")
    if market_strong:
        confirmations.append("poora crypto market mustahkam")
    need = int(cfg["min_confirmations"])
    points.append(Point(
        "c", "Teen tasdeeq", len(confirmations) >= need,
        f"{len(confirmations)}/{need} tasdeeq: " + (", ".join(confirmations) or "koi nahi")))

    # (d) Stop/Target: RR hadd aur stop ka faasla munasib.
    d_problems = []
    if rr < float(cfg["min_risk_reward"]) - 1e-9:  # float rounding par jhoota fail na ho
        d_problems.append(f"RR 1:{rr:.2f} hadd 1:{cfg['min_risk_reward']} se kam hai")
    if stop_distance_pct < float(cfg["min_stop_distance_pct"]):
        d_problems.append(f"stop bohat qareeb hai ({stop_distance_pct:.1f}%)")
    if stop_distance_pct > float(cfg["max_stop_distance_pct"]):
        d_problems.append(f"stop bohat door hai ({stop_distance_pct:.1f}%)")
    if resistance is not None and entry < resistance < target:
        room_pct = (resistance - entry) / entry * 100.0
        if room_pct < stop_distance_pct:
            # Rukawat entry ke bohat qareeb hai — target se pehle hi deewar hai.
            d_problems.append(
                f"resistance {resistance:.4f} entry se sirf {room_pct:.1f}% oopar hai")
    points.append(Point("d", "Stop/Target", not d_problems,
                        "; ".join(d_problems) if d_problems else
                        f"stop {stop:.4f} ({stop_distance_pct:.1f}% neechay"
                        + (f", ATR {atr_now:.4f}" if atr_now else "")
                        + f"), target {target:.4f}, RR 1:{rr:.2f}"))

    # (e) Risk hadd ke andar.
    risk_pct = risk_amt / capital * 100.0 if capital else 0.0
    risk_cap = float(config["risk"]["risk_pct_max_after_review"])
    currency = str(config.get("currency", "USDT"))
    points.append(Point("e", "Risk", risk_pct <= risk_cap,
                        f"risk {currency} {risk_amt:,.2f} ({risk_pct:.2f}% sarmaya)"))

    # (f) Khabar.
    points.append(Point("f", "Khabar nahi", not major_news,
                        "bari khabar hai (Fed/CPI/exchange hack/listing-delisting)" if major_news
                        else "bari khabar nahi hai"))

    # (g) Haar ki hadd.
    max_losses = int(config["risk"]["max_consecutive_losses"])
    g_ok = consecutive_losses < max_losses and losses_today < max_losses
    points.append(Point("g", "Haar ki hadd", g_ok,
                        f"lagataar haar {consecutive_losses}, aaj haar {losses_today}, hadd {max_losses}"))

    # (h) FOMO nahi: qeemat entry zone mein.
    if zone is None:
        points.append(Point("h", "FOMO nahi", False, "entry zone tay nahi hai"))
    else:
        above_pct = (entry - zone[1]) / zone[1] * 100.0
        fomo_limit = float(cfg["fomo_max_above_zone_pct"])
        points.append(Point(
            "h", "FOMO nahi", above_pct <= fomo_limit,
            f"qeemat zone se {above_pct:.1f}% oopar hai, hadd {fomo_limit}%"))

    support_low = zone[0] if zone else None
    support_high = zone[1] if zone else None
    dist_pct = ((entry - support_high) / support_high * 100.0
                if support_high else None)
    return ChecklistResult(
        symbol=dataset.symbol, entry=entry, stop=stop, target=target,
        risk_reward=rr, risk_amount=risk_amt, currency=currency,
        atr=atr_now, support_low=support_low, support_high=support_high,
        distance_above_support_pct=dist_pct,
        distance_in_atr=indicators.distance_in_atr(entry, support_high, atr_now)
        if support_high else None,
        points=points, confirmations=confirmations)


def _config_zone(config: dict, symbol: str) -> tuple[float, float] | None:
    zones = config.get("entry_zones") or {}
    raw = zones.get(symbol.upper())
    if raw and len(raw) == 2:
        return float(raw[0]), float(raw[1])
    return None
