"""Limit-vs-market entry shadow capture — sirf shadow report.

Chief/Gemini HAAN 2027-01-02 13:01 PKT: signal waqt best
bid/ask aur mid log karke 60 second mein limit fill hota ya
nahi, aur kharch ke baad net market entry ke muqablay shadow
mein naapna. Market entry par spread/phislan expectancy
khaati hai magar limit se bachat ka saboot jama nahi hota;
ye order-book haalat baad mein ledger se nahi nikal sakti.

Gemini shartein: 12:01 order-book depth capture ke saath
non-blocking chale (120s latency breach na barhay), aur
optimistic touch-fill bias pakarne ke liye unfilled/missed
signals bhi alag track hon.

Design (raftaar + sachai dono):
- Signal par KOI extra API call nahi: depth capture wali hi
  call ke best_bid/best_ask/mid se shadow intent banta hai.
  Long limit = best_bid, short limit = best_ask (passive).
- 60s fill ka faisla entry ko roke baghair BAAD mein hota
  hai: snapshot refresh par usi exact 60s window ke asal
  public aggTrades (Binance mirror, bina key/login) parh kar.
- Fill sirf TRADE-THROUGH par gina jata hai (long: koi trade
  limit se neechay, short: limit se oopar). Sirf touch =
  touch_only_unfilled, fill NAHI — queue position maloom
  nahi, touch ko fill ginna optimistic dhoka hoga (config
  note 2026-12-26: maker fill assumption par jeet dhoka hai).
- Unfilled/missed alag ginti mein hai; hypothetical limit
  strategy mein missed signal ka natija 0 (trade hi nahi),
  taake bachat ke saath mauqa khonay ka kharch bhi dikhay.
- Bachat hisaab conservative assumption ke saath: fee dono
  taraf wohi 0.05% (maker fee bachat ka dawa nahi), sirf
  qeemat farq + entry slippage 0.02% bachat gini jati hai.

Gate/qaida/size/entry/exit tabdeeli bilkul nahi. Sirf farzi
paisa, asal paisa/login/order kabhi nahi. Hadaf kharch ke
baad musbat expectancy hai, jeet sharah nahi.

Core + 5 enhancements:
1. Zero extra signal-time API call (depth call reuse) —
   120s hadd aur entry raftaar mehfooz
2. Trade-through fill qaida, touch alag — optimistic bias nahi
3. Unfilled/missed + window-end harkat (adverse selection:
   bhara hua vs chhoota hua signal baad mein kidhar gaya)
4. Band trade join (embedded depth dedupe_key se): market
   expectancy banam hypothetical limit expectancy har signal
5. Deferred resolution cap/timeout/attempt hadd ke saath;
   data na milay to data_gap saaf, andaza kabhi nahi
"""
from __future__ import annotations

import json
import os
import statistics
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .sample_confidence import WARNING, confidence_label
from .six_diary_pack import REPO_ROOT, _num, _parse_time, _r

PKT = timezone(timedelta(hours=5))
WINDOW_SECONDS = 60
# Conservative assumption: fee market/limit dono 0.05% (maker
# fee bachat ka dawa nahi), sirf entry slippage 0.02% bachat.
ENTRY_SLIPPAGE_PCT = 0.02
RESOLVE_TIMEOUT_SECONDS = 2.0
RESOLVE_MAX_PER_REFRESH = 10
RESOLVE_MAX_ATTEMPTS = 5
RESOLVE_MAX_AGE_DAYS = 7
STATUSES = ("filled_through", "touch_only_unfilled",
            "unfilled_missed", "unfilled_no_trades",
            "book_unavailable", "data_gap", "pending")


def events_path(root=None) -> Path:
    override = os.environ.get("PAPER_LIMIT_MARKET_EVENTS")
    if override:
        return Path(override)
    base = Path(root) if root else REPO_ROOT
    return base / "data" / "limit_market_shadow_events.jsonl"


def _append(root, record) -> None:
    path = events_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_intents(root=None):
    """Intent + resolution records merge karke har signal ek row."""
    path = events_path(root)
    intents, kharab = {}, 0
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return [], kharab
    for line in lines:
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            kharab += 1
            continue
        if not isinstance(rec, dict) or not rec.get("dedupe_key"):
            kharab += 1
            continue
        key = rec["dedupe_key"]
        if rec.get("kind") == "limit_intent":
            intents.setdefault(key, rec)
        elif rec.get("kind") == "limit_resolution" and key in intents:
            intents[key] = {**intents[key], **{
                k: v for k, v in rec.items()
                if k not in ("kind", "dedupe_key")}}
    rows = sorted(intents.values(),
                  key=lambda e: str(e.get("at_pkt") or ""))
    return rows, kharab


def record_intent(depth_event, *, root=None, now=None):
    """Depth capture se shadow intent; kabhi raise nahi karta.

    Extra API call bilkul nahi — best_bid/ask/mid depth event
    se aata hai. Depth fail ho to book_unavailable record
    banta hai (unfilled NAHI gina jata, woh alag sach hai).
    """
    try:
        if not isinstance(depth_event, dict):
            return None
        direction = depth_event.get("direction")
        if direction not in ("long", "short"):
            return None
        now = (now or datetime.now(PKT)).astimezone(PKT)
        metrics = depth_event.get("metrics") or {}
        best_bid = _num(metrics.get("best_bid"))
        best_ask = _num(metrics.get("best_ask"))
        mid = _num(metrics.get("mid_price"))
        if mid is None and best_bid and best_ask:
            mid = (best_bid + best_ask) / 2.0
        market_entry = _num(depth_event.get("entry"))
        limit_price = best_bid if direction == "long" else best_ask
        ok = bool(depth_event.get("status") == "ok"
                  and best_bid and best_ask and limit_price
                  and market_entry)
        notional = _num(depth_event.get("trade_notional_usdt")) \
            or 500.0
        sign = 1.0 if direction == "long" else -1.0
        price_saving = (sign * (market_entry - limit_price)
                        / market_entry * notional) if ok else None
        intent = {
            "kind": "limit_intent", "paper_only": True,
            "dedupe_key": depth_event.get("dedupe_key"),
            "at_pkt": depth_event.get("at_pkt") or now.isoformat(),
            "source": depth_event.get("source"),
            "symbol": depth_event.get("symbol"),
            "direction": direction,
            "timeframe_minutes":
                depth_event.get("timeframe_minutes"),
            "market_entry": market_entry,
            "best_bid": best_bid, "best_ask": best_ask,
            "mid_price": _r(mid, 10) if mid else None,
            "limit_price": limit_price if ok else None,
            "spread_bps": _num(metrics.get("bid_ask_spread_bps")),
            "trade_notional_usdt": notional,
            "window_seconds": WINDOW_SECONDS,
            "price_saving_usdt": _r(price_saving, 6)
            if price_saving is not None else None,
            "slippage_saving_usdt":
                _r(notional * ENTRY_SLIPPAGE_PCT / 100.0, 6),
            "status": "pending" if ok else "book_unavailable",
            "attempts": 0, "error": depth_event.get("error")
            if not ok else None,
        }
        existing, _ = read_intents(root)
        if intent["dedupe_key"] in {e.get("dedupe_key")
                                     for e in existing}:
            intent["duplicate_skip"] = True
            return intent
        _append(root, intent)
        return intent
    except Exception:
        return None  # shadow capture entry kabhi nahi rokta


def evaluate_window(intent, trades):
    """60s window ke asal trades se fill faisla (pure function).

    trades: [{price, time_ms, qty}] window ke andar walay.
    Fill sirf trade-through par; touch alag; koi trade na ho
    to unfilled_no_trades (missed se alag nishan).
    """
    direction = intent.get("direction")
    limit = _num(intent.get("limit_price"))
    market_entry = _num(intent.get("market_entry"))
    start = _parse_time(intent.get("at_pkt"))
    start_ms = int(start.timestamp() * 1000) if start else None
    rows = []
    for t in trades or []:
        price, time_ms = _num(t.get("price")), _num(t.get("time_ms"))
        if price is None or time_ms is None:
            continue
        if start_ms is not None and not (
                start_ms <= time_ms
                <= start_ms + WINDOW_SECONDS * 1000):
            continue
        rows.append({"price": price, "time_ms": int(time_ms),
                     "qty": _num(t.get("qty")) or 0.0})
    rows.sort(key=lambda r: r["time_ms"])
    if not rows or limit is None:
        return {"status": "unfilled_no_trades", "trades_ginti": 0,
                "window_min_price": None, "window_max_price": None,
                "window_last_price": None,
                "window_end_move_bps": None,
                "first_through_offset_s": None,
                "qty_through": None, "saving_usdt": 0.0}
    eps = limit * 1e-12
    if direction == "long":
        through = [r for r in rows if r["price"] < limit - eps]
        touch = [r for r in rows if r["price"] <= limit + eps]
    else:
        through = [r for r in rows if r["price"] > limit + eps]
        touch = [r for r in rows if r["price"] >= limit - eps]
    if through:
        status = "filled_through"
    elif touch:
        status = "touch_only_unfilled"
    else:
        status = "unfilled_missed"
    sign = 1.0 if direction == "long" else -1.0
    last = rows[-1]["price"]
    saving = 0.0
    if status == "filled_through":
        saving = ((_num(intent.get("price_saving_usdt")) or 0.0)
                  + (_num(intent.get("slippage_saving_usdt"))
                     or 0.0))
    return {
        "status": status, "trades_ginti": len(rows),
        "window_min_price": min(r["price"] for r in rows),
        "window_max_price": max(r["price"] for r in rows),
        "window_last_price": last,
        "window_end_move_bps": _r(
            sign * (last - market_entry) / market_entry * 10000, 2)
        if market_entry else None,
        "first_through_offset_s": _r(
            (through[0]["time_ms"] - start_ms) / 1000.0, 3)
        if through and start_ms else None,
        "qty_through": _r(sum(r["qty"] for r in through), 10)
        if through else 0.0,
        "saving_usdt": _r(saving, 6),
    }


def fetch_window_trades(symbol, start_ms, config, opener=None):
    """Binance mirror public aggTrades, exact 60s window.

    Bina key/login. 1000 se zyada trades hon to fromId se
    aglay page (zyada se zyada 5) — adhoora window par missed
    ka jhoota faisla nahi hota.
    """
    base = str((config.get("exchange") or {}).get(
        "binance_base_url", "https://data-api.binance.vision")
    ).rstrip("/")
    end_ms = start_ms + WINDOW_SECONDS * 1000
    trades, from_id = [], None
    for _ in range(5):
        params = {"symbol": symbol, "startTime": start_ms,
                  "endTime": end_ms, "limit": 1000}
        if from_id is not None:
            params = {"symbol": symbol, "fromId": from_id,
                      "limit": 1000}
        url = f"{base}/api/v3/aggTrades?" + urllib.parse.urlencode(
            params)
        request = urllib.request.Request(
            url, headers={"User-Agent":
                          "paper-trade-bot (paper only)"})
        with (opener or urllib.request.urlopen)(
                request, timeout=RESOLVE_TIMEOUT_SECONDS) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if not isinstance(payload, list):
            raise ValueError(f"aggTrades jawab kharab: {payload!r:.200}")
        page = [{"price": float(t["p"]), "qty": float(t["q"]),
                 "time_ms": int(t["T"]), "id": int(t["a"])}
                for t in payload
                if start_ms <= int(t["T"]) <= end_ms]
        trades.extend(page)
        if len(payload) < 1000 or not payload:
            break
        from_id = int(payload[-1]["a"]) + 1
        if int(payload[-1]["T"]) > end_ms:
            break
    return trades


def resolve_pending(config=None, *, root=None, now=None,
                    fetcher=None) -> dict:
    """Pending intents ka 60s faisla, entry raastay se alag.

    Snapshot refresh par chalta hai, signal/entry par kabhi
    nahi — is liye 120s hadd par asar sifar. Cap, timeout aur
    attempt hadd ke saath; fail par pending rehta hai, hadd
    ke baad data_gap saaf likha jata hai, andaza nahi.
    """
    now = (now or datetime.now(PKT)).astimezone(PKT)
    if config is None:
        try:
            base = Path(root) if root else REPO_ROOT
            config = json.loads(
                (base / "config.json").read_text(encoding="utf-8"))
        except Exception:
            config = {}
    rows, _ = read_intents(root)
    summary = {"koshish": 0, "resolved": 0, "data_gap": 0,
               "pending_baqi": 0}
    for intent in rows:
        if intent.get("status") != "pending":
            continue
        at = _parse_time(intent.get("at_pkt"))
        if at is None or (now - at).total_seconds() \
                < WINDOW_SECONDS + 5:
            summary["pending_baqi"] += 1
            continue
        if summary["koshish"] >= RESOLVE_MAX_PER_REFRESH:
            summary["pending_baqi"] += 1
            continue
        summary["koshish"] += 1
        attempts = int(intent.get("attempts") or 0) + 1
        try:
            start_ms = int(at.timestamp() * 1000)
            if fetcher is not None:
                trades = fetcher(intent["symbol"], start_ms, config)
            else:
                trades = fetch_window_trades(
                    intent["symbol"], start_ms, config)
            verdict = evaluate_window(intent, trades)
            _append(root, {
                "kind": "limit_resolution",
                "dedupe_key": intent["dedupe_key"],
                "resolved_at_pkt": now.isoformat(),
                "attempts": attempts,
                "resolution_source": "binance_aggTrades_60s",
                **verdict})
            summary["resolved"] += 1
        except Exception as exc:
            too_old = (now - at).days >= RESOLVE_MAX_AGE_DAYS
            if attempts >= RESOLVE_MAX_ATTEMPTS or too_old:
                _append(root, {
                    "kind": "limit_resolution",
                    "dedupe_key": intent["dedupe_key"],
                    "resolved_at_pkt": now.isoformat(),
                    "attempts": attempts, "status": "data_gap",
                    "error": f"{type(exc).__name__}: {exc}"[:300],
                    "saving_usdt": 0.0})
                summary["data_gap"] += 1
            else:
                _append(root, {
                    "kind": "limit_resolution",
                    "dedupe_key": intent["dedupe_key"],
                    "attempts": attempts, "status": "pending",
                    "error": f"{type(exc).__name__}: {exc}"[:300]})
                summary["pending_baqi"] += 1
    return summary


def _agg(vals):
    vals = [v for v in vals if v is not None]
    return {"ginti": len(vals),
            "ausat": _r(statistics.fmean(vals), 4) if vals else None,
            "median": _r(statistics.median(vals), 4)
            if vals else None,
            "kul": _r(sum(vals), 4) if vals else None}


def _closed_join(rows, root):
    """Band trade ko intent se joro embedded depth key se."""
    from .ten_diary_pack import _raw_ledgers
    closed, opened = _raw_ledgers(root)
    by_key = {r.get("dedupe_key"): r for r in rows}
    joined = []
    for t in closed:
        depth = t.get("order_book_depth")
        key = depth.get("dedupe_key") \
            if isinstance(depth, dict) else None
        intent = by_key.get(key)
        pnl = _num(t.get("pnl"))
        if intent is None or pnl is None:
            continue
        joined.append({"intent": intent, "net_pnl": pnl,
                       "symbol": t.get("symbol"),
                       "source": t.get("_source")})
    return joined, len(opened)


def build_report(root=None, now=None) -> dict:
    now = (now or datetime.now(PKT)).astimezone(PKT)
    rows, kharab = read_intents(root)
    by_status = {s: [r for r in rows if r.get("status") == s]
                 for s in STATUSES}
    resolved = [r for s in ("filled_through",
                            "touch_only_unfilled",
                            "unfilled_missed", "unfilled_no_trades")
                for r in by_status[s]]
    filled = by_status["filled_through"]
    missed = (by_status["touch_only_unfilled"]
              + by_status["unfilled_missed"]
              + by_status["unfilled_no_trades"])
    joined, khuli = _closed_join(rows, root)
    joined_resolved = [j for j in joined
                       if j["intent"].get("status") in (
                           "filled_through", "touch_only_unfilled",
                           "unfilled_missed",
                           "unfilled_no_trades")]
    market_net = sum(j["net_pnl"] for j in joined_resolved)
    limit_net = sum(
        j["net_pnl"] + (_num(j["intent"].get("saving_usdt")) or 0.0)
        if j["intent"].get("status") == "filled_through" else 0.0
        for j in joined_resolved)
    n_join = len(joined_resolved)
    by_source = defaultdict(int)
    for r in rows:
        by_source[str(r.get("source"))] += 1
    report = {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order "
                    "kabhi nahi. Munafa zamanat nahi."),
        "chief_faisla": ("2027-01-02 13:01 PKT Gemini HAAN: "
                         "limit-vs-market entry shadow capture, "
                         "sirf shadow, qaida tabdeeli nahi."),
        "updated_at_pkt": now.isoformat(),
        "assumption": (
            "Long limit=best_bid, short limit=best_ask; fill "
            "sirf trade-through par (touch=unfilled); fee dono "
            "0.05% wohi, bachat = qeemat farq + entry slippage "
            "0.02% notional. Maker fee bachat ka dawa nahi."),
        "capture": {
            "kul": len(rows), "kharab_satar": kharab,
            "source_wise": dict(sorted(by_source.items())),
            "status_wise": {s: len(by_status[s]) for s in STATUSES},
            "resolved": len(resolved),
            "fill_rate_pct": _r(100.0 * len(filled)
                                / len(resolved), 2)
            if resolved else None,
            "spread_bps": _agg([_num(r.get("spread_bps"))
                                for r in rows]),
            "price_saving_usdt_filled": _agg([
                _num(r.get("price_saving_usdt")) for r in filled]),
            "saving_usdt_filled": _agg([
                _num(r.get("saving_usdt")) for r in filled]),
            "first_through_offset_s": _agg([
                _num(r.get("first_through_offset_s"))
                for r in filled]),
            "window_end_move_bps_filled": _agg([
                _num(r.get("window_end_move_bps")) for r in filled]),
            "window_end_move_bps_missed": _agg([
                _num(r.get("window_end_move_bps")) for r in missed]),
            "aakhri_signal": [
                {"at_pkt": r.get("at_pkt"),
                 "source": r.get("source"),
                 "symbol": r.get("symbol"),
                 "direction": r.get("direction"),
                 "status": r.get("status"),
                 "market_entry": r.get("market_entry"),
                 "best_bid": r.get("best_bid"),
                 "best_ask": r.get("best_ask"),
                 "mid_price": r.get("mid_price"),
                 "limit_price": r.get("limit_price"),
                 "saving_usdt": r.get("saving_usdt")}
                for r in rows[-10:]],
        },
        "band_natija": {
            "joined_band": len(joined),
            "joined_resolved": n_join,
            "market_net": _r(market_net) if n_join else None,
            "market_expectancy_har_signal":
                _r(market_net / n_join) if n_join else None,
            "hypothetical_limit_net":
                _r(limit_net) if n_join else None,
            "hypothetical_limit_expectancy_har_signal":
                _r(limit_net / n_join) if n_join else None,
            "farq_har_signal":
                _r((limit_net - market_net) / n_join)
                if n_join else None,
            "halat": ("sample_chhota_saboot_nahi"
                      if len(resolved) < 30 else "sample_30_plus"),
            "nishan": confidence_label(len(resolved)),
            "warning": WARNING if len(resolved) < 30 else None,
        },
        "khuli_trade": khuli,
        "note": ("Signal par extra API call nahi (depth call "
                 "reuse), 60s faisla baad mein asal aggTrades "
                 "se hota hai is liye entry dair nahi hoti. "
                 "Missed signal hypothetical limit mein 0 gina "
                 "jata hai. Resolved 30 se kam koi dawa nahi; "
                 "qaida is shadow se nahi badalta."),
    }
    report["dashboard_lines"] = report_lines(report)
    return report


def write_snapshot(now=None, root=None, resolve=False,
                   config=None, fetcher=None) -> dict:
    base = Path(root) if root else REPO_ROOT
    if resolve:
        try:
            resolve_pending(config, root=base, now=now,
                            fetcher=fetcher)
        except Exception:
            pass  # resolution fail = snapshot/scan nahi rukta
    report = build_report(base, now=now)
    dest_dir = base / "docs" / "library"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "limit-market-shadow.json"
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=1)
                   + "\n", encoding="utf-8")
    os.replace(tmp, dest)
    return report


def _fmt(v, d=4, sign=False):
    if v is None:
        return "—"
    return f"{v:+.{d}f}" if sign else f"{v:.{d}f}"


def report_lines(report) -> list[str]:
    c = report["capture"]
    b = report["band_natija"]
    s = c["status_wise"]
    lines = [
        f"Limit-vs-market shadow: kul signal {c['kul']} · "
        f"resolved {c['resolved']} · filled-through "
        f"{s['filled_through']} · touch-unfilled "
        f"{s['touch_only_unfilled']} · missed "
        f"{s['unfilled_missed'] + s['unfilled_no_trades']} · "
        f"pending {s['pending']} · book nahi "
        f"{s['book_unavailable']} · data-gap {s['data_gap']} · "
        f"fill rate {_fmt(c['fill_rate_pct'], 2)}%",
        f"Bachat filled par: kul "
        f"{_fmt(c['saving_usdt_filled']['kul'], sign=True)} · "
        f"ausat {_fmt(c['saving_usdt_filled']['ausat'], sign=True)}"
        f" · pehla through ausat "
        f"{_fmt(c['first_through_offset_s']['ausat'], 1)}s · "
        f"window-end harkat filled "
        f"{_fmt(c['window_end_move_bps_filled']['ausat'], 1, True)}"
        f"bps · missed "
        f"{_fmt(c['window_end_move_bps_missed']['ausat'], 1, True)}"
        "bps",
        f"Band natija join {b['joined_resolved']} ({b['nishan']})"
        f" · market expectancy/signal "
        f"{_fmt(b['market_expectancy_har_signal'], sign=True)} · "
        f"hypothetical limit expectancy/signal "
        f"{_fmt(b['hypothetical_limit_expectancy_har_signal'], sign=True)}"
        f" · farq {_fmt(b['farq_har_signal'], sign=True)} · "
        f"{b['halat']}"
        + (f" · ⚠ {b['warning']}" if b["warning"] else ""),
    ]
    return lines
