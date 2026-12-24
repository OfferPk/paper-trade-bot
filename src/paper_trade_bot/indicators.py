"""Technical indicators — pure standard library, no external data.

Har function sirf numbers ki list leta hai taake test karna asaan ho.
Qeematein kahan se aayi, yeh data.py ki zimmedari hai.
"""
from __future__ import annotations


def sma(values: list[float], period: int) -> float | None:
    """Simple moving average of the last `period` values."""
    if period <= 0 or len(values) < period:
        return None
    return sum(values[-period:]) / period


def ema_series(values: list[float], period: int) -> list[float]:
    """Exponential moving average series (seeded with first value)."""
    if period <= 0 or not values:
        return []
    k = 2.0 / (period + 1)
    out = [float(values[0])]
    for v in values[1:]:
        out.append(out[-1] + k * (float(v) - out[-1]))
    return out


def ema(values: list[float], period: int) -> float | None:
    series = ema_series(values, period)
    return series[-1] if series else None


def rsi(values: list[float], period: int = 14) -> float | None:
    """Wilder's RSI. Needs at least period+1 closes."""
    if period <= 0 or len(values) < period + 1:
        return None
    gains, losses = [], []
    for prev, cur in zip(values, values[1:]):
        diff = cur - prev
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def macd(values: list[float], fast: int = 12, slow: int = 26,
         signal: int = 9) -> dict | None:
    """MACD line, signal line aur histogram (aakhri value + pichli histogram)."""
    if len(values) < slow + signal:
        return None
    fast_ema = ema_series(values, fast)
    slow_ema = ema_series(values, slow)
    macd_line = [f - s for f, s in zip(fast_ema, slow_ema)]
    signal_line = ema_series(macd_line, signal)
    histogram = [m - s for m, s in zip(macd_line, signal_line)]
    return {
        "macd": macd_line[-1],
        "signal": signal_line[-1],
        "histogram": histogram[-1],
        "prev_histogram": histogram[-2] if len(histogram) > 1 else histogram[-1],
    }


def support_resistance(highs: list[float], lows: list[float],
                       lookback: int = 30) -> dict | None:
    """Recent support/resistance zone from swing lows/highs.

    Support zone = lookback ke sab se neechay walay lows ka cluster,
    resistance = sab se oopar wala high. Yeh andaza nahi, data se nikla
    hua zone hai; checklist isay entry zone ke tor par parkhti hai.
    """
    if not highs or not lows or len(highs) != len(lows):
        return None
    window_highs = highs[-lookback:]
    window_lows = lows[-lookback:]
    # Support = haaliya swing low (aakhri pullback ki teh), poori window
    # ka sab se neechay wala low nahi — uptrend mein woh bohat door hota hai.
    swing_lows = _swing_points(window_lows, "low")
    support_low = swing_lows[-1] if swing_lows else min(window_lows)
    near = [x for x in window_lows if support_low <= x <= support_low * 1.02]
    support_high = max(near) if near else support_low * 1.01
    resistance = max(window_highs)
    return {
        "support_low": support_low,
        "support_high": support_high,
        "resistance": resistance,
    }


def volume_ratio(volumes: list[float], period: int = 20) -> float | None:
    """Aakhri volume / pichlay `period` din ki ausat volume (aakhri din shamil nahi)."""
    if len(volumes) < period + 1:
        return None
    avg = sum(volumes[-period - 1:-1]) / period
    if avg <= 0:
        return None
    return volumes[-1] / avg


def _swing_points(values: list[float], kind: str) -> list[float]:
    points = []
    for i in range(1, len(values) - 1):
        if kind == "high" and values[i] > values[i - 1] and values[i] >= values[i + 1]:
            points.append(values[i])
        if kind == "low" and values[i] < values[i - 1] and values[i] <= values[i + 1]:
            points.append(values[i])
    return points


def structure_uptrend(highs: list[float], lows: list[float],
                      lookback: int = 30) -> bool:
    """Higher-high + higher-low structure, ya support qaim (aakhri low pehlay se oopar)."""
    window_highs = highs[-lookback:]
    window_lows = lows[-lookback:]
    swing_highs = _swing_points(window_highs, "high")
    swing_lows = _swing_points(window_lows, "low")
    if len(swing_highs) >= 2 and len(swing_lows) >= 2:
        return swing_highs[-1] > swing_highs[-2] and swing_lows[-1] > swing_lows[-2]
    if len(swing_lows) >= 2:
        return swing_lows[-1] > swing_lows[-2]
    return False


def atr(highs: list[float], lows: list[float], closes: list[float],
        period: int = 14) -> float | None:
    """Average True Range (Wilder) — crypto volatility naapnay ke liye.

    Stop ka faasla ATR ke mutabiq rakha jata hai taake aam rozana
    harkat hi stop ko na chhu le. Kam az kam period+1 candles chahiye.
    """
    if period <= 0 or len(closes) < period + 1:
        return None
    if not (len(highs) == len(lows) == len(closes)):
        return None
    true_ranges = []
    for i in range(1, len(closes)):
        true_ranges.append(max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        ))
    value = sum(true_ranges[:period]) / period
    for tr in true_ranges[period:]:
        value = (value * (period - 1) + tr) / period
    return value


def bullish_rsi_divergence(closes: list[float], period: int = 14,
                           lookback: int = 20) -> bool:
    """Qeemat neechay ka naya low banaye lekin RSI oopar rahe to divergence."""
    if len(closes) < lookback + period:
        return False
    window = closes[-lookback:]
    half = lookback // 2
    first_low = min(window[:half])
    second_low = min(window[half:])
    if second_low >= first_low:
        return False
    rsi_first = rsi(closes[:-half], period)
    rsi_now = rsi(closes, period)
    if rsi_first is None or rsi_now is None:
        return False
    return rsi_now > rsi_first


def daily_returns(closes: list[float]) -> list[float]:
    """Rozana % tabdeeli (correlation ke liye)."""
    return [(cur - prev) / prev for prev, cur in zip(closes, closes[1:])
            if prev > 0]


def correlation(closes_a: list[float], closes_b: list[float],
                lookback: int = 30) -> float | None:
    """Do coins ke daily returns ka Pearson correlation (-1 se +1).

    Gemini suggestion 2026-12-24: BTC girnay par baqi coins aam tor
    par saath girtay hain — yeh sirf diagnostic logging hai, live
    trade rokne ka qaida nahi (qawaid 30 band trades tak band hain).
    """
    ra = daily_returns(closes_a)[-lookback:]
    rb = daily_returns(closes_b)[-lookback:]
    n = min(len(ra), len(rb))
    if n < 5:
        return None
    ra, rb = ra[-n:], rb[-n:]
    mean_a, mean_b = sum(ra) / n, sum(rb) / n
    cov = sum((x - mean_a) * (y - mean_b) for x, y in zip(ra, rb))
    var_a = sum((x - mean_a) ** 2 for x in ra)
    var_b = sum((y - mean_b) ** 2 for y in rb)
    if var_a <= 0 or var_b <= 0:
        return None
    return cov / (var_a * var_b) ** 0.5


def distance_in_atr(price: float, support: float,
                    atr_value: float | None) -> float | None:
    """Support se doori ATR ki ikaiyon mein (Gemini suggestion).

    4.7% doori BTC ke liye bohat zyada aur SOL ke liye mamooli ho
    sakti hai — har coin ki volatility alag hai. Sirf display/log
    hai, live filter nahi.
    """
    if atr_value is None or atr_value <= 0:
        return None
    return (price - support) / atr_value

def adx(highs: list[float], lows: list[float], closes: list[float],
        period: int = 14) -> dict | None:
    """ADX (Wilder) + +DI/-DI — trend ki taqat naapna (simt nahi).

    Dream engine regime pehchan ke liye istemal karta hai:
    ADX zyada = trending, kam = ranging/choppy. Kam az kam
    2*period+1 candles chahiye taake smoothing mustahkam ho.
    """
    n = len(closes)
    if period <= 0 or n < 2 * period + 1:
        return None
    if not (len(highs) == len(lows) == n):
        return None
    trs, plus_dm, minus_dm = [], [], []
    for i in range(1, n):
        up = highs[i] - highs[i - 1]
        down = lows[i - 1] - lows[i]
        plus_dm.append(up if (up > down and up > 0) else 0.0)
        minus_dm.append(down if (down > up and down > 0) else 0.0)
        trs.append(max(highs[i] - lows[i],
                       abs(highs[i] - closes[i - 1]),
                       abs(lows[i] - closes[i - 1])))

    def _wilder_sum(values: list[float]) -> list[float]:
        out = [sum(values[:period])]
        for v in values[period:]:
            out.append(out[-1] - out[-1] / period + v)
        return out

    tr_s = _wilder_sum(trs)
    plus_s = _wilder_sum(plus_dm)
    minus_s = _wilder_sum(minus_dm)
    dx_values = []
    plus_di = minus_di = 0.0
    for tr, pdm, mdm in zip(tr_s, plus_s, minus_s):
        if tr <= 0:
            plus_di = minus_di = 0.0
            dx_values.append(0.0)
            continue
        plus_di = 100.0 * pdm / tr
        minus_di = 100.0 * mdm / tr
        denom = plus_di + minus_di
        # Bilkul flat market mein dono DI sifar ke qareeb hotay hain;
        # wahan DX ka hisaab jhoota 100 de sakta hai — woh trend nahi.
        dx_values.append(100.0 * abs(plus_di - minus_di) / denom
                         if denom > 0.01 else 0.0)
    if len(dx_values) < period:
        return None
    value = sum(dx_values[:period]) / period
    for dx in dx_values[period:]:
        value = (value * (period - 1) + dx) / period
    return {"adx": value, "plus_di": plus_di, "minus_di": minus_di}


def vwap(highs: list[float], lows: list[float], closes: list[float],
         volumes: list[float], period: int = 24) -> float | None:
    """Volume Weighted Average Price — aakhri `period` candles par.

    Typical price (H+L+C)/3 ko volume se wazan diya jata hai.
    Qeemat VWAP se oopar ho to khareednay walay haavi samjhay
    jatay hain (dream engine momentum layer).
    """
    n = len(closes)
    if period <= 0 or n == 0:
        return None
    if not (len(highs) == len(lows) == len(volumes) == n):
        return None
    window = range(max(0, n - period), n)
    total_volume = sum(volumes[i] for i in window)
    if total_volume <= 0:
        return None
    return sum(((highs[i] + lows[i] + closes[i]) / 3.0) * volumes[i]
               for i in window) / total_volume


def obv_series(closes: list[float], volumes: list[float]) -> list[float]:
    """On-Balance Volume series.

    Qeemat oopar band ho to us candle ka volume jama, neechay band
    ho to manfi, barabar ho to koi tabdeeli nahi. Pehli candle ka
    OBV sifar se shuru hota hai (us se pehle simt maloom nahi).
    """
    if len(closes) != len(volumes):
        return []
    out: list[float] = []
    total = 0.0
    for i, (close, volume) in enumerate(zip(closes, volumes)):
        if i > 0:
            if close > closes[i - 1]:
                total += float(volume)
            elif close < closes[i - 1]:
                total -= float(volume)
        out.append(total)
    return out


def obv(closes: list[float], volumes: list[float]) -> float | None:
    """Aakhri OBV value; khaali/mismatch data par None."""
    series = obv_series(closes, volumes)
    return series[-1] if series else None


def volume_profile(highs: list[float], lows: list[float],
                   closes: list[float], volumes: list[float],
                   period: int = 72, bins: int = 12) -> dict | None:
    """Volume Profile ka saada ANDAZA (asal tick profile nahi).

    Tareeqa: aakhri `period` candles ki typical price (H+L+C)/3 ko
    qeemat ki range ke `bins` khano mein rakha jata hai, har khane
    mein us candle ka poora volume jama hota hai. Sab se zyada
    volume wala khana POC (point of control) andaza hai; value area
    woh sab se chhota lagataar khano ka hissa hai jismein kul volume
    ka kam az kam 70% aa jaye (POC se dono taraf barh kar).
    Yeh candle data se bana andaza hai — exchange ka asal volume
    profile nahi, is liye natijay mein "estimate" saaf likha hai.
    """
    n = len(closes)
    if period <= 0 or bins <= 0 or n == 0:
        return None
    if not (len(highs) == len(lows) == len(volumes) == n):
        return None
    start = max(0, n - period)
    window = range(start, n)
    price_low = min(lows[i] for i in window)
    price_high = max(highs[i] for i in window)
    if price_high <= price_low:
        return None
    width = (price_high - price_low) / bins
    bucket_volume = [0.0] * bins
    for i in window:
        typical = (highs[i] + lows[i] + closes[i]) / 3.0
        idx = int((typical - price_low) / width)
        idx = min(max(idx, 0), bins - 1)
        bucket_volume[idx] += float(volumes[i])
    total_volume = sum(bucket_volume)
    if total_volume <= 0:
        return None
    poc_idx = max(range(bins), key=lambda i: bucket_volume[i])
    # Value area: POC se shuru karke zyada volume wali taraf barho
    lo = hi = poc_idx
    covered = bucket_volume[poc_idx]
    while covered < 0.70 * total_volume and (lo > 0 or hi < bins - 1):
        next_lo = bucket_volume[lo - 1] if lo > 0 else -1.0
        next_hi = bucket_volume[hi + 1] if hi < bins - 1 else -1.0
        if next_hi >= next_lo:
            hi += 1
            covered += bucket_volume[hi]
        else:
            lo -= 1
            covered += bucket_volume[lo]
    poc_price = price_low + (poc_idx + 0.5) * width
    return {
        "estimate": True,
        "method": "typical-price bins, candle volume (andaza)",
        "poc": poc_price,
        "poc_volume_pct": bucket_volume[poc_idx] / total_volume * 100.0,
        "value_area_low": price_low + lo * width,
        "value_area_high": price_low + (hi + 1) * width,
        "value_area_volume_pct": covered / total_volume * 100.0,
        "bins": bins,
        "period": n - start,
    }
