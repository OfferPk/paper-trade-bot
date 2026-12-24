"""Market data: CSV parhna, HTTP JSON fetch, aur data ki jaanch.

Sakht qaida: kharab ya purana (stale) data ho to trade ruk jati hai.
Har candle ke saath source aur waqt record hota hai; andaza kabhi nahi.
"""
from __future__ import annotations

import csv
import json
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path


class DataError(ValueError):
    """Data kharab hai — trade nahi hogi."""


@dataclass
class Candle:
    day: date
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    source: str = ""
    fetched_at: str = ""


@dataclass
class DataSet:
    symbol: str
    candles: list[Candle] = field(default_factory=list)
    source: str = ""
    fetched_at: str = ""

    @property
    def closes(self) -> list[float]:
        return [c.close for c in self.candles]

    @property
    def highs(self) -> list[float]:
        return [c.high for c in self.candles]

    @property
    def lows(self) -> list[float]:
        return [c.low for c in self.candles]

    @property
    def volumes(self) -> list[float]:
        return [c.volume for c in self.candles]

    @property
    def last(self) -> Candle | None:
        return self.candles[-1] if self.candles else None


def _parse_day(text: str) -> date:
    text = str(text).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise DataError(f"tareekh samajh nahi aayi: {text!r}")


def validate_candles(candles: list[Candle], min_bars: int = 1) -> None:
    """Data ki bunyadi jaanch. Masla ho to DataError — trade rukegi."""
    if len(candles) < min_bars:
        raise DataError(
            f"data kam hai: {len(candles)} bars, kam az kam {min_bars} chahiye")
    seen = set()
    prev_day = None
    for c in candles:
        if c.day in seen:
            raise DataError(f"dohri tareekh: {c.day} ({c.symbol})")
        seen.add(c.day)
        if prev_day is not None and c.day < prev_day:
            raise DataError("candles tareekh ki tartib mein nahi hain")
        prev_day = c.day
        for name, value in (("open", c.open), ("high", c.high),
                            ("low", c.low), ("close", c.close)):
            if value is None or value <= 0:
                raise DataError(f"{c.day} {c.symbol}: {name} qeemat durust nahi ({value})")
        if c.high < max(c.open, c.close) or c.low > min(c.open, c.close):
            raise DataError(f"{c.day} {c.symbol}: high/low open/close se mutabiqat nahi rakhtay")
        if c.volume is None or c.volume < 0:
            raise DataError(f"{c.day} {c.symbol}: volume durust nahi ({c.volume})")


def check_fresh(candles: list[Candle], max_age_days: int,
                today: date | None = None) -> None:
    """Aakhri candle purani ho to trade roko — purani qeemat taaza nahi."""
    if not candles:
        raise DataError("data khaali hai")
    today = today or date.today()
    age = (today - candles[-1].day).days
    if age < 0:
        raise DataError("data ki tareekh aaj se aagay hai — jaanch karo")
    if age > max_age_days:
        raise DataError(
            f"data purana hai: aakhri candle {candles[-1].day}, "
            f"{age} din purani, hadd {max_age_days} din")


def load_csv(path: str | Path, symbol: str | None = None,
             min_bars: int = 1) -> DataSet:
    """OHLCV CSV parho. Columns: date,symbol,open,high,low,close,volume.

    '#' se shuru honay wali satrain note samajh kar chhod di jati hain
    (sample file mein SYNTHETIC warning isi tarah likhi hai).
    """
    path = Path(path)
    candles: list[Candle] = []
    with path.open(newline="", encoding="utf-8") as fh:
        rows = [line for line in fh if not line.lstrip().startswith("#")]
    reader = csv.DictReader(rows)
    required = {"date", "open", "high", "low", "close", "volume"}
    if reader.fieldnames is None or not required.issubset(
            {f.strip().lower() for f in reader.fieldnames}):
        raise DataError(f"CSV columns durust nahi: {reader.fieldnames}")
    fetched_at = datetime.now(timezone.utc).isoformat()
    for row in reader:
        row = {k.strip().lower(): (v.strip() if isinstance(v, str) else v)
               for k, v in row.items() if k}
        sym = (row.get("symbol") or symbol or "").upper()
        if symbol and sym != symbol.upper():
            continue
        try:
            candle = Candle(
                day=_parse_day(row["date"]), symbol=sym,
                open=float(row["open"]), high=float(row["high"]),
                low=float(row["low"]), close=float(row["close"]),
                volume=float(row["volume"]),
                source=f"csv:{path.name}", fetched_at=fetched_at)
        except (TypeError, ValueError) as exc:
            raise DataError(f"CSV satar kharab hai: {row}") from exc
        candles.append(candle)
    candles.sort(key=lambda c: c.day)
    validate_candles(candles, min_bars=min_bars)
    return DataSet(symbol=(symbol or (candles[0].symbol if candles else "")).upper(),
                   candles=candles, source=f"csv:{path.name}",
                   fetched_at=fetched_at)


def fetch_http_json(url_template: str, symbol: str, timeout: int = 20,
                    min_bars: int = 1) -> DataSet:
    """Configurable HTTP JSON endpoint se OHLCV fetch karo.

    URL template mein {symbol} likha ho, maslan
    "https://example.com/ohlcv/{symbol}.json". Jawab ya to list ho
    [{date,open,high,low,close,volume}, ...] ya {"candles": [...]}.
    Koi default endpoint nahi hai — Chief/config jo source tay karay,
    wohi istemal hoga, aur source+waqt record hoga.
    """
    if not url_template:
        raise DataError("price_url_template config mein khaali hai — source tay karo")
    url = url_template.replace("{symbol}", symbol.upper())
    request = urllib.request.Request(
        url, headers={"User-Agent": "paper-trade-bot (paper only)"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    rows = payload.get("candles") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise DataError("HTTP jawab list ya {candles: [...]} nahi hai")
    fetched_at = datetime.now(timezone.utc).isoformat()
    candles = []
    for row in rows:
        try:
            candles.append(Candle(
                day=_parse_day(row["date"]), symbol=symbol.upper(),
                open=float(row["open"]), high=float(row["high"]),
                low=float(row["low"]), close=float(row["close"]),
                volume=float(row["volume"]),
                source=url, fetched_at=fetched_at))
        except (KeyError, TypeError, ValueError) as exc:
            raise DataError(f"HTTP candle kharab hai: {row}") from exc
    candles.sort(key=lambda c: c.day)
    validate_candles(candles, min_bars=min_bars)
    return DataSet(symbol=symbol.upper(), candles=candles,
                   source=url, fetched_at=fetched_at)
