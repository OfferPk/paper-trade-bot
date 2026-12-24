"""Diagnostics — Gemini suggestions 2026-12-24 (sirf logging, qaida nahi).

BTC regime aur correlation sirf record hotay hain taake 30 band
trades ke baad review mein pata chalay ke positions ek hi market
move par kitna correlated risk rakhti theen. Yeh kisi trade ko
block nahi karta — live qawaid pehli 30 band trades tak band hain.
"""
from __future__ import annotations

from . import indicators
from .data import DataSet


def btc_regime(dataset: DataSet, config: dict) -> dict:
    """BTC 20-din SMA ke oopar hai ya neechay + volatility (ATR%)."""
    cfg = config["checklist"]
    closes = dataset.closes
    price = closes[-1] if closes else None
    sma_now = indicators.sma(closes, int(cfg["sma_period"]))
    slope = int(cfg["sma_slope_lookback"])
    sma_prev = (indicators.sma(closes[:-slope], int(cfg["sma_period"]))
                if len(closes) > slope else None)
    atr_now = indicators.atr(dataset.highs, dataset.lows, closes,
                             int(cfg["atr_period"]))
    above = bool(price is not None and sma_now is not None and price > sma_now)
    rising = bool(sma_now is not None and sma_prev is not None
                  and sma_now > sma_prev)
    if above and rising:
        flag = "uptrend"
    elif not above and not rising:
        flag = "downtrend"
    else:
        flag = "mixed"
    return {
        "symbol": dataset.symbol,
        "btc_regime": flag,
        "price": price,
        "sma20": sma_now,
        "above_sma20": above,
        "sma20_rising": rising,
        "atr": atr_now,
        "atr_pct": (atr_now / price * 100.0) if atr_now and price else None,
    }


def correlation_matrix(datasets: dict[str, DataSet],
                       lookback: int = 30) -> dict[str, dict[str, float | None]]:
    """Watchlist ke daily returns ka correlation matrix (diagnostic)."""
    symbols = sorted(datasets)
    matrix: dict[str, dict[str, float | None]] = {}
    for a in symbols:
        matrix[a] = {}
        for b in symbols:
            if a == b:
                matrix[a][b] = 1.0
            else:
                corr = indicators.correlation(
                    datasets[a].closes, datasets[b].closes, lookback)
                matrix[a][b] = round(corr, 3) if corr is not None else None
    return matrix


def format_diagnostics(regime: dict, matrix: dict) -> str:
    """Scan output ke liye mukhtasar diagnostic satrein."""
    atr_txt = (f"{regime['atr_pct']:.2f}%"
               if regime.get("atr_pct") is not None else "—")
    sma_txt = (f"{regime['sma20']:,.2f}"
               if regime.get("sma20") is not None else "—")
    lines = [
        f"BTC regime: {regime['btc_regime']} "
        f"(qeemat {regime['price']:,.2f}, 20-din SMA {sma_txt}, "
        f"SMA se {'oopar' if regime['above_sma20'] else 'neechay'}, "
        f"ATR {atr_txt}) — sirf diagnostic log, trade block nahi karta",
    ]
    btc_row = matrix.get("BTCUSDT") or {}
    pairs = [f"{sym.replace('USDT', '')} {corr:+.2f}"
             for sym, corr in sorted(btc_row.items())
             if sym != "BTCUSDT" and corr is not None]
    if pairs:
        lines.append("Correlation BTC ke saath (30 din returns): "
                     + ", ".join(pairs)
                     + " — zyada correlation matlab ek hi move par dohra risk")
    return "\n".join(lines)
