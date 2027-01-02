"""Market data: MEXC/Binance public klines, CSV, HTTP JSON, data jaanch.

Sakht qaida: sirf public price data, bina login/API key ke. Kharab ya
purana (stale) data ho to trade ruk jati hai. Har candle ke saath
source aur waqt record hota hai; andaza kabhi nahi.

LOOKAHEAD QAIDA (Claude rehnumai): exchange se aayi chalti hui
incomplete candle signal/scan/backtest mein kabhi istemal nahi hoti.
Fetch par woh candle gira di jati hai jis ka band honay ka waqt abhi
nahi aaya; sirf BAND (closed) candles aagay jati hain. Incomplete
candle ka high/low/close dekh kar faisla karna jhoota win ratio
dikha sakta hai, is liye yeh sakhti code mein hai, sirf docs mein nahi.
"""
from __future__ import annotations

import csv
import http.client
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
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
    open_time_ms: int | None = None
    close_time_ms: int | None = None


@dataclass
class DataSet:
    symbol: str
    candles: list[Candle] = field(default_factory=list)
    source: str = ""
    fetched_at: str = ""
    interval: str = ""
    dropped_incomplete: int = 0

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
    prev_key = None
    for c in candles:
        # Intraday (1H/15m) candles ek hi din mein kai hoti hain —
        # pehchan open_time_ms se hai, sirf tareekh se nahi.
        key = c.open_time_ms if c.open_time_ms is not None else c.day.toordinal()
        if key in seen:
            raise DataError(f"dohri candle: {c.day} ({c.symbol})")
        seen.add(key)
        if prev_key is not None and key < prev_key:
            raise DataError("candles waqt ki tartib mein nahi hain")
        prev_key = key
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


def check_fresh_hours(candles: list[Candle], max_age_hours: float,
                      now: datetime | None = None) -> None:
    """Crypto 24/7 hai: aakhri candle ghanton mein purani ho to roko."""
    if not candles:
        raise DataError("data khaali hai")
    now = now or datetime.now(timezone.utc)
    last = candles[-1]
    if last.open_time_ms is not None:
        opened = datetime.fromtimestamp(last.open_time_ms / 1000,
                                        tz=timezone.utc)
    else:
        opened = datetime(last.day.year, last.day.month, last.day.day,
                          tzinfo=timezone.utc)
    age_hours = (now - opened).total_seconds() / 3600.0
    if age_hours < -1:
        raise DataError("data ka waqt aagay ka hai — jaanch karo")
    if age_hours > max_age_hours:
        raise DataError(
            f"data purana hai: aakhri candle {opened.isoformat()}, "
            f"{age_hours:.1f} ghantay purani, hadd {max_age_hours} ghantay")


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


# --- Exchange public klines (MEXC primary, Binance fallback) ---
# Sirf public price data hai: koi login, API key ya order ka rasta nahi.
# MEXC is server se live verified hai (2026-12-24); Binance
# api.binance.com is server se HTTP 451 (geo-block) deta hai, is liye
# woh sirf configurable fallback hai.

EXCHANGE_PATHS = {
    "mexc": "/api/v3/klines",
    "binance": "/api/v3/klines",
    "okx": "/api/v5/market/candles",
}


def parse_exchange_klines(payload, symbol: str, exchange: str,
                          source: str, fetched_at: str) -> list[Candle]:
    """MEXC/Binance klines jawab ko candles mein badlo.

    Format: [openTimeMs, open, high, low, close, volume, closeTimeMs, ...]
    MEXC 8 fields deta hai, Binance 12 — pehlay 6 dono mein ek jaisay hain.
    """
    if isinstance(payload, dict):
        # Exchange error jawab, maslan {"code": ..., "msg": ...}
        raise DataError(
            f"{exchange} error jawab: {payload.get('msg') or payload}")
    if not isinstance(payload, list) or not payload:
        raise DataError(f"{exchange} klines jawab khaali ya list nahi hai")
    candles = []
    for row in payload:
        try:
            open_ms = int(row[0])
            day = datetime.fromtimestamp(open_ms / 1000,
                                         tz=timezone.utc).date()
            candles.append(Candle(
                day=day, symbol=symbol.upper(),
                open=float(row[1]), high=float(row[2]),
                low=float(row[3]), close=float(row[4]),
                volume=float(row[5]),
                source=source, fetched_at=fetched_at,
                open_time_ms=open_ms,
                close_time_ms=(int(row[6]) if len(row) > 6 and row[6]
                               else None)))
        except (IndexError, TypeError, ValueError) as exc:
            raise DataError(f"{exchange} kline kharab hai: {row}") from exc
    candles.sort(key=lambda c: c.open_time_ms or 0)
    return candles


def parse_okx_candles(payload, symbol: str, source: str,
                      fetched_at: str) -> list[Candle]:
    """OKX public candles: {"code":"0","data":[[ts,o,h,l,c,vol,...],...]}

    OKX sab se nayi candle pehle deta hai; yahan waqt ki tartib mein
    kar di jati hai. Aakhri field confirm flag hai (1=band, 0=chalti);
    chalti candle bhi closed_candles se gir jayegi.
    """
    if not isinstance(payload, dict) or str(payload.get("code")) != "0":
        raise DataError(f"okx error jawab: {payload}")
    rows = payload.get("data") or []
    if not rows:
        raise DataError("okx candles jawab khaali hai")
    candles = []
    for row in rows:
        try:
            open_ms = int(row[0])
            day = datetime.fromtimestamp(open_ms / 1000,
                                         tz=timezone.utc).date()
            candles.append(Candle(
                day=day, symbol=symbol.upper(),
                open=float(row[1]), high=float(row[2]),
                low=float(row[3]), close=float(row[4]),
                volume=float(row[5]),
                source=source, fetched_at=fetched_at,
                open_time_ms=open_ms, close_time_ms=None))
        except (IndexError, TypeError, ValueError) as exc:
            raise DataError(f"okx candle kharab hai: {row}") from exc
    candles.sort(key=lambda c: c.open_time_ms or 0)
    return candles


def _default_opener(request, timeout):
    return urllib.request.urlopen(request, timeout=timeout)


# Interval naam dono exchanges par alag hain: MEXC 60m kehta hai,
# Binance 1h. Dream engine 1H/15m maangta hai, yahan tarjuma hota hai.
INTERVAL_MAP = {
    "mexc": {"1h": "60m", "15m": "15m", "4h": "4h", "1d": "1d",
             "5m": "5m", "1m": "1m"},
    "binance": {"1h": "1h", "15m": "15m", "4h": "4h", "1d": "1d",
                "5m": "5m", "1m": "1m", "3m": "3m"},
    "okx": {"1h": "1H", "15m": "15m", "4h": "4H", "1d": "1D",
            "5m": "5m", "1m": "1m", "3m": "3m"},
}


INTERVAL_SECONDS = {"1m": 60, "3m": 180, "5m": 300, "15m": 900,
                    "1h": 3600, "60m": 3600, "4h": 14400, "1d": 86400}


def candle_is_closed(candle: Candle, interval: str,
                     now: datetime | None = None) -> bool:
    """Candle band ho chuki hai ya abhi chal rahi hai?

    Band honay ka waqt close_time_ms se, warna open_time + interval
    se naapa jata hai. Jis candle ka waqt maloom hi nahi (CSV
    historical data), woh band samjhi jati hai — CSV mein sirf
    mukammal tareekhi candles dena data dene walay ki zimmedari hai.
    """
    now = now or datetime.now(timezone.utc)
    now_ms = int(now.timestamp() * 1000)
    if candle.close_time_ms:
        return candle.close_time_ms <= now_ms
    if candle.open_time_ms is not None:
        seconds = INTERVAL_SECONDS.get(str(interval).lower())
        if seconds is None:
            return False
        return candle.open_time_ms + seconds * 1000 <= now_ms
    return True


def closed_candles(candles: list[Candle], interval: str,
                   now: datetime | None = None) -> tuple[list[Candle], int]:
    """Sirf band candles rakho; incomplete gira do (lookahead mana).

    Wapsi: (band candles, kitni incomplete girayi gayin).
    """
    kept = [c for c in candles if candle_is_closed(c, interval, now)]
    return kept, len(candles) - len(kept)


def fetch_exchange_klines(exchange: str, symbol: str, config: dict,
                          min_bars: int = 1, opener=None,
                          interval: str | None = None,
                          limit: int | None = None) -> DataSet:
    """Ek exchange se public klines fetch karo (bina key/login)."""
    exchange = exchange.lower()
    if exchange not in EXCHANGE_PATHS:
        raise DataError(f"exchange maloom nahi: {exchange} (mexc/binance/okx)")
    ex_cfg = config.get("exchange", {})
    base = str(ex_cfg.get(f"{exchange}_base_url", "")).rstrip("/")
    if not base:
        raise DataError(f"config mein {exchange}_base_url nahi hai")
    requested_interval = str(interval or ex_cfg.get("interval", "1d")).lower()
    interval = INTERVAL_MAP[exchange].get(requested_interval,
                                          requested_interval)
    # Ek extra candle maango: aakhri chalti incomplete candle girayi
    # jayegi, taake band candles ki ginti limit ke barabar rahe.
    limit = int(limit or ex_cfg.get("klines_limit", 120)) + 1
    if exchange == "okx":
        inst = symbol.upper()
        if inst.endswith("USDT"):
            inst = inst[:-4] + "-USDT"
        url = (f"{base}{EXCHANGE_PATHS[exchange]}"
               f"?instId={inst}&bar={interval}&limit={limit}")
    else:
        url = (f"{base}{EXCHANGE_PATHS[exchange]}"
               f"?symbol={symbol.upper()}&interval={interval}&limit={limit}")
    request = urllib.request.Request(
        url, headers={"User-Agent": "paper-trade-bot (paper only)"})
    timeout = int(config.get("data", {}).get("timeout_seconds", 20))
    from . import exchange_health as _eh
    _t = _eh.timer()
    try:
        with (opener or _default_opener)(request, timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if opener is None:
            _eh.record(exchange, "klines", "http_error", _t.ms(),
                       f"HTTP {exc.code} {symbol}")
        raise DataError(
            f"{exchange} HTTP {exc.code} — qeemat nahi mili ({url})") from exc
    except (urllib.error.URLError, TimeoutError, OSError,
            http.client.HTTPException) as exc:
        if opener is None:
            _eh.record(exchange, "klines", _eh.classify_error(exc),
                       _t.ms(), f"{symbol} {exc}")
        raise DataError(f"{exchange} se rabta nahi hua: {exc}") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        if opener is None:
            _eh.record(exchange, "klines", "data_fail", _t.ms(),
                       f"{symbol} jawab JSON nahi")
        raise DataError(f"{exchange} jawab JSON nahi hai") from exc
    fetched_at = datetime.now(timezone.utc).isoformat()
    source = f"{exchange}:{url}"
    try:
        if exchange == "okx":
            candles = parse_okx_candles(payload, symbol, source, fetched_at)
        else:
            candles = parse_exchange_klines(payload, symbol, exchange,
                                            source, fetched_at)
        candles, dropped = closed_candles(candles, requested_interval)
        validate_candles(candles, min_bars=min_bars)
    except DataError as exc:
        if opener is None:
            _eh.record(exchange, "klines", "data_fail", _t.ms(),
                       f"{symbol} {exc}")
        raise
    if opener is None:
        _eh.record(exchange, "klines", "ok", _t.ms(), symbol)
    return DataSet(symbol=symbol.upper(), candles=candles,
                   source=source, fetched_at=fetched_at,
                   interval=requested_interval,
                   dropped_incomplete=dropped)


def fetch_klines_with_fallback(symbol: str, config: dict,
                               min_bars: int = 1, opener=None,
                               exchange: str | None = None,
                               interval: str | None = None,
                               limit: int | None = None) -> DataSet:
    """Primary exchange (MEXC) pehle; fail ho to fallback (Binance).

    Dono fail hon to saaf DataError — andazay se qeemat kabhi nahi.
    """
    ex_cfg = config.get("exchange", {})
    order = []
    if exchange:
        order.append(exchange.lower())
    for name in ([ex_cfg.get("primary", "mexc"), ex_cfg.get("fallback")]
                 + list(ex_cfg.get("sources", []))):
        if name and str(name).lower() not in order:
            order.append(str(name).lower())
    errors = []
    for name in order:
        try:
            return fetch_exchange_klines(name, symbol, config,
                                         min_bars=min_bars, opener=opener,
                                         interval=interval, limit=limit)
        except DataError as exc:
            errors.append(str(exc))
            if exchange:
                break
    raise DataError("qeemat kisi source se nahi mili: " + " | ".join(errors))


# --- Live entry price (Chief faisla 2026-12-29 10:26 PKT) ---
# Signal band candles se hi banta hai (lookahead mana), lekin ENTRY
# qeemat live ticker se li jati hai, purani band candle close se
# kabhi nahi. Live qeemat na mile to entry rukti hai, andaza nahi.
PKT_TZ = timezone(timedelta(hours=5))

def parse_live_price(payload, exchange: str) -> float:
    """MEXC/Binance {price}, OKX {data:[{last}]} jawab se qeemat."""
    try:
        if exchange == "okx":
            if not isinstance(payload, dict) or str(payload.get("code")) != "0":
                raise DataError(f"okx live ticker error: {payload}")
            price = float(payload["data"][0]["last"])
        else:
            if not isinstance(payload, dict) or "price" not in payload:
                raise DataError(f"{exchange} live ticker error: {payload}")
            price = float(payload["price"])
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise DataError(f"{exchange} live qeemat kharab hai: {payload}") from exc
    if price <= 0:
        raise DataError(f"{exchange} live qeemat sifar/manfi hai: {price}")
    return price

def fetch_live_price(symbol: str, config: dict, opener=None) -> dict:
    """Live ticker qeemat, source+waqt ke saath. Bina key/login.

    Wapsi: {symbol, price, source, fetched_at_pkt}. Koi source na
    mile to DataError — purani candle qeemat par entry kabhi nahi.
    """
    symbol = symbol.upper()
    ex_cfg = config.get("exchange", {})
    order = []
    for name in ([ex_cfg.get("primary", "mexc"), ex_cfg.get("fallback")]
                 + list(ex_cfg.get("sources", [])) + ["okx"]):
        if name and str(name).lower() not in order:
            order.append(str(name).lower())
    timeout = int(config.get("data", {}).get("timeout_seconds", 20))
    errors = []
    for exchange in order:
        base = str(ex_cfg.get(f"{exchange}_base_url", "")).rstrip("/")
        if not base:
            continue
        if exchange == "okx":
            inst = symbol[:-4] + "-USDT" if symbol.endswith("USDT") else symbol
            url = f"{base}/api/v5/market/ticker?instId={inst}"
        else:
            url = f"{base}/api/v3/ticker/price?symbol={symbol}"
        request = urllib.request.Request(
            url, headers={"User-Agent": "paper-trade-bot (paper only)"})
        from . import exchange_health as _eh
        _t = _eh.timer()
        try:
            with (opener or _default_opener)(request, timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            price = parse_live_price(payload, exchange)
        except Exception as exc:  # agla source, warna saaf error
            if opener is None:
                _eh.record(exchange, "live_price",
                           _eh.classify_error(exc), _t.ms(),
                           f"{symbol} {exc}")
            errors.append(f"{exchange}: {exc}")
            continue
        if opener is None:
            _eh.record(exchange, "live_price", "ok", _t.ms(), symbol)
        return {"symbol": symbol, "price": price,
                "source": f"{exchange}:{url}",
                "fetched_at_pkt": datetime.now(PKT_TZ).isoformat()}
    raise DataError("live qeemat kisi source se nahi mili, entry "
                    "purani qeemat par nahi hogi: " + " | ".join(errors))

def parse_order_book_depth(payload, symbol: str, exchange: str = "mexc",
                           levels: int = 20) -> dict:
    """Public depth jawab se top-level bid/ask depth hisaab.

    Sirf capture hai: qeemat/quantity record se, andaza nahi.
    Kharab/crossed book par DataError — caller entry nahi rokega,
    sirf capture fail record karega.
    """
    try:
        if exchange == "okx":
            if not isinstance(payload, dict) or str(payload.get("code")) != "0":
                raise DataError(f"okx depth error: {payload}")
            book = payload["data"][0]
            raw_bids, raw_asks = book.get("bids") or [], book.get("asks") or []
        else:
            if not isinstance(payload, dict):
                raise DataError(f"{exchange} depth jawab kharab hai")
            raw_bids, raw_asks = payload.get("bids") or [], payload.get("asks") or []

        def side(rows):
            out = []
            for row in rows[:max(1, int(levels))]:
                price, qty = float(row[0]), float(row[1])
                if price <= 0 or qty < 0:
                    raise DataError("depth qeemat/quantity durust nahi")
                if qty > 0:
                    out.append((price, qty))
            return out

        bids, asks = side(raw_bids), side(raw_asks)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        if isinstance(exc, DataError):
            raise
        raise DataError(f"{exchange} depth kharab hai: {payload!r:.200}") from exc
    if not bids or not asks:
        raise DataError(f"{exchange} depth khaali hai ({symbol})")
    best_bid, best_ask = bids[0][0], asks[0][0]
    if best_ask <= best_bid:
        raise DataError(f"{exchange} depth crossed hai ({symbol})")
    bid_qty = sum(q for _, q in bids)
    ask_qty = sum(q for _, q in asks)
    bid_notional = sum(p * q for p, q in bids)
    ask_notional = sum(p * q for p, q in asks)
    mid = (best_bid + best_ask) / 2.0
    spread_pct = (best_ask - best_bid) / mid * 100.0
    total_notional = bid_notional + ask_notional
    return {
        "symbol": symbol.upper(), "exchange": exchange,
        "levels_requested": int(levels),
        "bid_levels": len(bids), "ask_levels": len(asks),
        "best_bid": best_bid, "best_ask": best_ask,
        "mid_price": round(mid, 10),
        "bid_ask_spread_pct": round(spread_pct, 6),
        "bid_ask_spread_bps": round(spread_pct * 100.0, 4),
        "bid_depth_qty": round(bid_qty, 10),
        "ask_depth_qty": round(ask_qty, 10),
        "bid_depth_notional_usdt": round(bid_notional, 6),
        "ask_depth_notional_usdt": round(ask_notional, 6),
        "total_depth_notional_usdt": round(total_notional, 6),
        "min_side_depth_notional_usdt": round(
            min(bid_notional, ask_notional), 6),
        "depth_imbalance": round(
            (bid_notional - ask_notional) / total_notional, 6)
        if total_notional else None,
    }


def fetch_order_book_depth(symbol: str, config: dict, opener=None,
                           levels: int = 20) -> dict:
    """Signal/entry waqt public order-book depth, bina key/login.

    Gemini hidayat 2027-01-02: mojooda spread capture ke saath
    jor kar, extra bhaar kam — is liye sirf asal signal par ek
    call, top 20 levels, timeout zyada se zyada 2 second. Ye
    capture hai, gate nahi; fail ho to caller entry nahi rokega.
    MEXC primary hai; woh na mile to Binance mirror ek koshish.
    """
    import time as _time
    symbol = symbol.upper()
    ex_cfg = config.get("exchange", {})
    timeout = min(float(config.get("data", {}).get(
        "timeout_seconds", 20)), 2.0)
    errors = []
    for exchange in ("mexc", "binance"):
        base = str(ex_cfg.get(f"{exchange}_base_url", "")).rstrip("/")
        if not base:
            continue
        url = f"{base}/api/v3/depth?symbol={symbol}&limit={int(levels)}"
        request = urllib.request.Request(
            url, headers={"User-Agent": "paper-trade-bot (paper only)"})
        from . import exchange_health as _eh
        _t = _eh.timer()
        started = _time.monotonic()
        try:
            with (opener or _default_opener)(request, timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            result = parse_order_book_depth(payload, symbol, exchange, levels)
        except Exception as exc:
            if opener is None:
                _eh.record(exchange, "order_book_depth",
                           _eh.classify_error(exc), _t.ms(),
                           f"{symbol} {exc}")
            errors.append(f"{exchange}: {exc}")
            continue
        if opener is None:
            _eh.record(exchange, "order_book_depth", "ok", _t.ms(), symbol)
        result.update({
            "source": f"{exchange}:{url}",
            "fetched_at_pkt": datetime.now(PKT_TZ).isoformat(),
            "latency_ms": round((_time.monotonic() - started) * 1000, 1),
            "timeout_seconds": timeout,
        })
        return result
    raise DataError("order-book depth nahi mili: " + " | ".join(errors))


def fetch_public_extras(symbol: str, config: dict, opener=None) -> dict:
    """Funding rate / open interest / order-book imbalance — sirf log.

    Gemini Agent 2 (RAMS) ki shart: yeh data sirf tab istemal ho jab
    public, bina key ke milay; warna "data nahi" saaf log ho, andaza
    kabhi nahi. Yeh score ya trade ka faisla nahi badalta — sirf
    hourly report ka market context hai.
    """
    symbol = symbol.upper()
    timeout = int(config.get("data", {}).get("timeout_seconds", 20))
    result: dict = {"symbol": symbol, "funding_rate": None,
                    "open_interest": None, "order_book_imbalance": None,
                    "notes": []}

    def _get_json(url: str):
        request = urllib.request.Request(
            url, headers={"User-Agent": "paper-trade-bot (paper only)"})
        with (opener or _default_opener)(request, timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    # Order-book depth (MEXC spot public)
    try:
        payload = _get_json(
            f"https://api.mexc.com/api/v3/depth?symbol={symbol}&limit=20")
        bids = payload.get("bids") or []
        asks = payload.get("asks") or []
        bid_qty = sum(float(q) for _, q in bids)
        ask_qty = sum(float(q) for _, q in asks)
        if bid_qty + ask_qty > 0:
            result["order_book_imbalance"] = round(
                (bid_qty - ask_qty) / (bid_qty + ask_qty), 4)
        else:
            result["notes"].append("order-book data nahi (khaali depth)")
    except Exception as exc:  # public data na milay to skip, trade nahi rukti
        result["notes"].append(f"order-book data nahi ({type(exc).__name__})")

    # Funding rate (MEXC contract public, symbol BTC_USDT format)
    contract_symbol = symbol[:-4] + "_USDT" if symbol.endswith("USDT") else symbol
    try:
        payload = _get_json(
            "https://contract.mexc.com/api/v1/contract/funding_rate/"
            + contract_symbol)
        data = payload.get("data") or {}
        rate = data.get("fundingRate")
        if rate is not None:
            result["funding_rate"] = float(rate)
        else:
            result["notes"].append("funding rate data nahi")
    except Exception as exc:
        result["notes"].append(f"funding rate data nahi ({type(exc).__name__})")

    # Open interest ke liye koi tasdeeq-shuda public spot endpoint
    # nahi rakha — andaza lagane ke bajaye saaf "data nahi" log hota hai.
    result["notes"].append("open interest data nahi (public source tay nahi)")
    return result


STABLE_BASES = {"USDC", "FDUSD", "TUSD", "DAI", "USDE", "USD1", "PYUSD",
                "USDP", "BUSD", "EUR", "GBP", "TRY"}


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def light_rank_universe(universe, config: dict) -> list:
    """150+ universe ki halki jaanch ranking (pehla marhala).

    Usool saaf aur config se hai: 24h change -2% se +20% ke andar
    walay ghair-pool coin candidate bantay hain (+20% se zyada garam
    coin chase nahi hota). Light score 100 mein se: momentum 40
    (change -2..+15 par), liquidity 35 (quoteVolume percentile),
    BTC se relative strength 25 (RS -2..+10 par). Yeh sirf doosray
    marhalay ke liye chunaav hai — trade ka faisla mukammal dream
    score aur tamam gates par hota hai, light score par kabhi nahi.
    """
    ucfg = config.get("dream", {}).get("universe", {})
    min_change = float(ucfg.get("min_change_24h_pct", -2.0))
    max_change = float(ucfg.get("max_change_24h_pct", 20.0))
    btc = next((r for r in universe if r["symbol"] == "BTCUSDT"), None)
    btc_change = float(btc["change_24h_pct"]) if btc else 0.0
    volumes = sorted(float(r["quote_volume"]) for r in universe)
    ranked = []
    for row in universe:
        if row.get("in_pool"):
            continue
        change = float(row["change_24h_pct"])
        if not (min_change <= change <= max_change):
            continue
        volume = float(row["quote_volume"])
        percentile = (sum(1 for v in volumes if v <= volume)
                      / len(volumes)) if volumes else 0.0
        rs = change - btc_change
        light = (40.0 * _clamp01((change + 2.0) / 17.0)
                 + 35.0 * percentile
                 + 25.0 * _clamp01((rs + 2.0) / 12.0))
        ranked.append({**row, "rs_24h_vs_btc_pct": round(rs, 3),
                       "light_score": round(light, 2),
                       "tier": "candidate"})
    ranked.sort(key=lambda r: (r["light_score"], r["quote_volume"]),
                reverse=True)
    for index, row in enumerate(ranked, start=1):
        row["light_rank"] = index
    return ranked


def select_universe(tickers, config: dict) -> dict:
    """MEXC 24hr tickers se 150+ coin universe + deep candidate.

    Chief hukm 2026-12-24 20:22 PKT: coins double karke 150+ karo.
    Universe quoteVolume (USDT volume) se banta hai, liquidity ki
    kam az kam hadd config mein hai taake ghair-mayaari coin na
    aaye. Stablecoin, leveraged token (UP/DOWN/BULL/BEAR) aur
    blacklist bahar hain. Nayi listing ki tareekh public ticker
    mein nahi milti, is liye liquidity hadd hi hifazat hai.
    Doosra marhala: halki jaanch ke behtreen candidate mukammal
    dream score ke liye jatay hain; qaiday dheelay nahi huay.
    """
    dcfg = config.get("dream", {})
    ucfg = dcfg.get("universe", {})
    size = int(ucfg.get("size", 160))
    n_candidates = int(ucfg.get(
        "deep_scan_candidates", ucfg.get("candidates", 30)))
    min_volume = float(ucfg.get("min_quote_volume_usdt", 250000))
    blacklist = {str(s).upper() for s in dcfg.get("blacklist", [])}
    pool = {str(s).upper() for s in (
        dcfg.get("macro_filter", []) + dcfg.get("core_coins", [])
        + dcfg.get("scout_coins", []))}
    rows = []
    rejected = {"stablecoin": 0, "blacklist": 0, "leveraged": 0,
                "low_liquidity": 0, "not_usdt": 0,
                "tokenized_equity": 0}
    exclude_suffixes = tuple(str(s).upper() for s in ucfg.get(
        "exclude_base_suffixes", []))
    for row in tickers or []:
        try:
            symbol = str(row.get("symbol", "")).upper()
            quote_volume = float(row.get("quoteVolume") or 0)
            change_pct = float(row.get("priceChangePercent") or 0) * 100.0
            last_price = float(row.get("lastPrice") or 0)
        except (AttributeError, TypeError, ValueError):
            continue
        if not symbol.endswith("USDT"):
            rejected["not_usdt"] += 1
            continue
        base = symbol[:-4]
        if base in STABLE_BASES:
            rejected["stablecoin"] += 1
            continue
        if symbol in blacklist:
            rejected["blacklist"] += 1
            continue
        if base.endswith(("UP", "DOWN", "BULL", "BEAR")):
            rejected["leveraged"] += 1
            continue
        if exclude_suffixes and len(base) >= 5 and base.endswith(
                exclude_suffixes):
            # MEXC tokenized-equity pattern (IRENON/MSTRON waghera):
            # crypto coin nahi, dream pool se bahar.
            rejected["tokenized_equity"] += 1
            continue
        if quote_volume < min_volume or last_price <= 0:
            rejected["low_liquidity"] += 1
            continue
        rows.append({"symbol": symbol, "quote_volume": quote_volume,
                     "change_24h_pct": round(change_pct, 3),
                     "last_price": last_price,
                     "in_pool": symbol in pool})
    rows.sort(key=lambda r: r["quote_volume"], reverse=True)
    universe = rows[:size]
    ranked = light_rank_universe(universe, config)
    candidates = ranked[:n_candidates]
    return {"universe": universe, "candidates": candidates,
            "light_ranking": ranked,
            "universe_size": len(universe),
            "liquidity_eligible": len(rows),
            "min_quote_volume_usdt": min_volume,
            "rejected": rejected}


def fetch_mexc_universe(config: dict, opener=None) -> dict:
    """MEXC public 24hr tickers se universe fehrist (bina key/login).

    Fail ho to DataError — caller saaf log karay, andaza kabhi nahi.
    """
    base = str(config.get("exchange", {}).get(
        "mexc_base_url", "https://api.mexc.com")).rstrip("/")
    url = f"{base}/api/v3/ticker/24hr"
    request = urllib.request.Request(
        url, headers={"User-Agent": "paper-trade-bot (paper only)"})
    timeout = int(config.get("data", {}).get("timeout_seconds", 20))
    from . import exchange_health as _eh
    _t = _eh.timer()
    try:
        with (opener or _default_opener)(request, timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if opener is None:
            _eh.record("mexc", "universe", "http_error", _t.ms(),
                       f"HTTP {exc.code}")
        raise DataError(f"mexc universe HTTP {exc.code} ({url})") from exc
    except (urllib.error.URLError, TimeoutError, OSError,
            http.client.HTTPException) as exc:
        if opener is None:
            _eh.record("mexc", "universe", _eh.classify_error(exc),
                       _t.ms(), str(exc))
        raise DataError(f"mexc universe se rabta nahi hua: {exc}") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        if opener is None:
            _eh.record("mexc", "universe", "data_fail", _t.ms(),
                       "jawab JSON nahi")
        raise DataError("mexc universe jawab JSON nahi hai") from exc
    if not isinstance(payload, list):
        if opener is None:
            _eh.record("mexc", "universe", "data_fail", _t.ms(),
                       "jawab list nahi")
        raise DataError("mexc universe jawab list nahi hai")
    if opener is None:
        _eh.record("mexc", "universe", "ok", _t.ms(), "")
    result = select_universe(payload, config)
    result["source"] = f"mexc:{url}"
    result["fetched_at"] = datetime.now(timezone.utc).isoformat()
    return result


def cross_exchange_spread_pct(primary_price: float,
                              confirm_price: float) -> float:
    """Do exchanges ki qeemat ka farq % mein (primary ki nisbat)."""
    if primary_price <= 0 or confirm_price <= 0:
        raise DataError("cross-exchange qeemat durust nahi")
    return abs(confirm_price - primary_price) / primary_price * 100.0


def cross_exchange_check(symbol: str, primary_price: float,
                         config: dict, opener=None,
                         fetcher=None) -> dict:
    """Signal ki doosri exchange se tasdeeq (quality gate).

    Chief hukm 2026-12-25: tries double, bot-allowed exchanges par.
    Confirm source config se hai (default Binance data mirror, bina
    key). Farq hadd se zyada ho to signal reject — qaida naram nahi.
    Confirm data na milay to bhi reject (tasdeeq baghair trade nahi),
    wajah saaf record hoti hai.
    """
    cfg = config.get("exchange", {}).get("cross_exchange", {})
    source = str(cfg.get("confirm_source", "binance")).lower()
    max_spread = float(cfg.get("max_spread_pct", 0.5))
    result = {"symbol": symbol.upper(), "confirm_source": source,
              "primary_price": primary_price, "confirm_price": None,
              "spread_pct": None, "max_spread_pct": max_spread,
              "passed": False, "reason": "", "reason_code": "api_timeout",
              "attempts": []}
    fetch = fetcher or fetch_exchange_klines
    chain = [source] + [s for s in ("binance", "okx") if s != source]
    errors = []
    confirm_price = None
    for name in chain:
        try:
            ds = fetch(name, symbol, config, min_bars=1, opener=opener,
                       interval="1m", limit=5)
            confirm_price = ds.candles[-1].close
            result["confirm_source"] = name
            spread_try = cross_exchange_spread_pct(
                primary_price, confirm_price)
            result["attempts"].append({
                "exchange": name,
                "passed": spread_try <= max_spread,
                "price": confirm_price,
                "spread_pct": round(spread_try, 4),
                "reason_code": ("confirmed" if spread_try <= max_spread
                                else "price_signal_disagreed"),
                "reason": (f"farq {spread_try:.3f}% hadd "
                           f"{max_spread}%")})
            break
        except Exception as exc:
            errors.append(f"{name}: {exc}")
            low_exc = str(exc).lower()
            if any(k in low_exc for k in (
                    "400", "404", "not exist", "instrument",
                    "invalid symbol", "unknown symbol")):
                code = "not_listed_external"
            elif "timeout" in low_exc or "timed out" in low_exc:
                code = "api_timeout"
            else:
                code = "api_error"
            result["attempts"].append({
                "exchange": name, "passed": False, "price": None,
                "spread_pct": None, "reason_code": code,
                "reason": str(exc)[:240]})
    if confirm_price is None:
        joined = " | ".join(errors)
        low = joined.lower()
        # Diagnostic tag (Gemini Agent 1, 2026-12-25 21:56): reject
        # wajah alag ginno taake MEXC-only bucket ka saboot banay.
        # Gate sakht barqarar — sirf label hai, qaida nahi badla.
        if any(k in low for k in ("400", "404", "not exist",
                                  "instrument", "invalid symbol",
                                  "unknown symbol")):
            result["reason_code"] = "not_listed_external"
        elif "timeout" in low or "timed out" in low:
            result["reason_code"] = "api_timeout"
        else:
            result["reason_code"] = "api_error"
        result["reason"] = ("cross-exchange tasdeeq nahi mili: " + joined)
        return result
    spread = cross_exchange_spread_pct(primary_price, confirm_price)
    result["confirm_price"] = confirm_price
    result["spread_pct"] = round(spread, 4)
    if spread > max_spread:
        result["reason_code"] = "price_signal_disagreed"
        result["reason"] = (f"cross-exchange farq {spread:.3f}% hadd "
                            f"{max_spread}% se zyada — signal reject")
        return result
    result["passed"] = True
    result["reason_code"] = "confirmed"
    result["reason"] = f"cross-exchange farq {spread:.3f}% hadd ke andar"
    return result


def count_scan_tries(coins_scanned: int, sources: int) -> int:
    """Total try ginti: har coin har exchange par ek try.

    Chief hukm: khulasay mein total try lazmi. Do exchanges par
    scan ho to tries double ginni jati hain, exact hisaab ke saath.
    """
    return int(coins_scanned) * int(sources)
