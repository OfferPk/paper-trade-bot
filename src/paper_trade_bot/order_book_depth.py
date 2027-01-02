"""Entry order-book depth capture — sirf capture/report.

Chief/Gemini HAAN 2027-01-02 12:01 PKT: har signal/entry par
bid aur ask taraf ki kul depth (top levels) usi waqt log ho aur
band natijay ke kharch (fee/slippage/funding) ke baad net ke
saath jure. Patli depth par entry phislan expectancy kha sakti
hai magar ye data baad mein ledger/candles se nahi nikal sakta,
is liye abhi se capture lazmi hai.

Gemini hidayat: public read-only depth call mojooda spread
capture ke saath jor kar lein taake extra API bhaar aur 120s
latency risk na barhay; patli vs moti depth ka post-cost net
muqabla baray closed sample ke baad hi dekhein.

Is liye: depth sirf asal signal par (har coin scan par nahi),
ek call, top 20 levels, timeout <=2s, best-effort — fail ho to
entry/gate bilkul nahi rukta, sirf fail record banta hai.
Gate/qaida/size/entry/exit tabdeeli bilkul nahi. Sirf farzi
paisa, asal paisa/login/order kabhi nahi.

Core + 5 enhancements:
1. Signal-only capture + 2s timeout (raftaar/120s hadd mehfooz)
2. Dedupe key (source+symbol+direction+timeframe+candle) —
   wohi signal dobara scan ho to dohra record nahi
3. Depth coverage: min-side notional / trade notional (500)
   se patli/darmiyan/moti bucket, raw metrics mehfooz
4. Bid-ask spread bps + imbalance + latency/error record
5. Band natija join quality (embedded/exact/waqt) + sample
   warning; band 30 se kam koi dawa nahi
"""
from __future__ import annotations

import json
import os
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .sample_confidence import WARNING, confidence_label
from .six_diary_pack import REPO_ROOT, _num, _parse_time, _r, _stats

PKT = timezone(timedelta(hours=5))
LEVELS = 20
# Coverage bucket pehle se tay: top-20 min-side depth trade
# notional (500) se kam = patli, 1-10x darmiyan, 10x+ moti.
# Raw metrics record hain, baad mein dobara bucket mumkin hai.
BUCKETS = (
    ("patli", "Patli depth (coverage <1x)"),
    ("darmiyan", "Darmiyan depth (coverage 1-10x)"),
    ("moti", "Moti depth (coverage >=10x)"),
    ("maloom_nahi", "Depth maloom nahi"),
)


def events_path(root=None) -> Path:
    override = os.environ.get("PAPER_ORDER_BOOK_DEPTH_EVENTS")
    if override:
        return Path(override)
    base = Path(root) if root else REPO_ROOT
    return base / "data" / "order_book_depth_events.jsonl"


def depth_bucket(coverage):
    if coverage is None:
        return "maloom_nahi"
    if coverage < 1.0:
        return "patli"
    if coverage < 10.0:
        return "darmiyan"
    return "moti"


def _coverage(metrics, notional):
    min_side = _num((metrics or {}).get(
        "min_side_depth_notional_usdt"))
    notional = _num(notional)
    if min_side is None or not notional:
        return None
    return round(min_side / notional, 6)


def read_events(root=None):
    path = events_path(root)
    rows, kharab, seen = [], 0, set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows, kharab
    for line in lines:
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            kharab += 1
            continue
        if not isinstance(ev, dict):
            kharab += 1
            continue
        key = ev.get("dedupe_key")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        rows.append(ev)
    rows.sort(key=lambda e: str(e.get("at_pkt") or ""))
    return rows, kharab


def capture(symbol, config, *, source, direction=None,
            timeframe_minutes=None, entry=None,
            candle_open_time_ms=None, notional=500.0,
            now=None, fetcher=None, root=None, record=True):
    """Signal/entry waqt depth capture; kabhi raise nahi karta.

    Wapsi event dict hai jo signal/trade par `order_book_depth`
    ke tor par chipkaya ja sakta hai, taake band natija seedha
    juray. Fail par status=fail aur wajah record hoti hai,
    depth ka andaza kabhi nahi banta.
    """
    now = (now or datetime.now(PKT)).astimezone(PKT)
    symbol = str(symbol).upper()
    dedupe_key = "|".join(str(x) for x in (
        source, symbol, direction or "maloom_nahi",
        timeframe_minutes or "maloom_nahi",
        candle_open_time_ms or now.strftime("%Y-%m-%dT%H:%M")))
    event = {
        "kind": "order_book_depth_capture", "paper_only": True,
        "dedupe_key": dedupe_key, "at_pkt": now.isoformat(),
        "source": source, "symbol": symbol,
        "direction": direction,
        "timeframe_minutes": timeframe_minutes,
        "entry": _num(entry),
        "candle_open_time_ms": candle_open_time_ms,
        "trade_notional_usdt": _num(notional),
        "levels": LEVELS, "status": "fail", "metrics": None,
        "depth_coverage_x": None, "bucket": "maloom_nahi",
        "error": None,
    }
    try:
        if fetcher is not None:
            metrics = fetcher(symbol, config)
        else:
            from .data import fetch_order_book_depth
            metrics = fetch_order_book_depth(
                symbol, config, levels=LEVELS)
        if not isinstance(metrics, dict) or not metrics.get("best_bid"):
            raise ValueError("depth jawab mein best_bid nahi")
        event["metrics"] = metrics
        event["status"] = "ok"
        event["depth_coverage_x"] = _coverage(metrics, notional)
        event["bucket"] = depth_bucket(event["depth_coverage_x"])
    except Exception as exc:  # capture fail = entry kabhi nahi rukti
        event["error"] = f"{type(exc).__name__}: {exc}"[:300]
    if record:
        try:
            existing, _ = read_events(root)
            if dedupe_key not in {e.get("dedupe_key")
                                  for e in existing}:
                path = events_path(root)
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(event, ensure_ascii=False)
                             + "\n")
            else:
                event["duplicate_skip"] = True
        except Exception:
            pass  # best-effort log, scan/entry par asar nahi
    return event


def _agg(vals):
    vals = [v for v in vals if v is not None]
    return {"ginti": len(vals),
            "ausat": _r(statistics.fmean(vals), 4) if vals else None,
            "median": _r(statistics.median(vals), 4) if vals else None,
            "p95": _r(sorted(vals)[min(len(vals) - 1,
                                       int(0.95 * len(vals)))], 4)
            if vals else None,
            "sab_zyada": _r(max(vals), 4) if vals else None,
            "sab_kam": _r(min(vals), 4) if vals else None}


def _trade_rows(closed):
    """Raw band trades ko _stats wali shakal mein (mirror nahi)."""
    rows = []
    for t in closed:
        pnl = _num(t.get("pnl"))
        if pnl is None:
            continue
        costs_raw = t.get("costs")
        costs = _num(costs_raw.get("total_cost")) \
            if isinstance(costs_raw, dict) else _num(costs_raw)
        gross = _num(t.get("gross_pnl"))
        if gross is None:
            gross = pnl + (costs or 0.0)
        outcome = str(t.get("outcome") or "").lower()
        if outcome not in ("win", "lose", "breakeven", "liquidation"):
            outcome = "win" if pnl > 0 else "lose" if pnl < 0 \
                else "breakeven"
        rows.append({
            "raw": t, "source": t.get("_source"),
            "symbol": str(t.get("symbol") or "maloom_nahi"),
            "direction": str(t.get("direction") or "maloom_nahi"),
            "outcome": outcome, "pnl": pnl, "gross_pnl": gross,
            "costs": costs or 0.0,
            "entry": _num(t.get("entry") or t.get("entry_fill")),
            "opened_at": t.get("opened_at") or t.get("opened_at_pkt"),
            "notional": _num(t.get("notional")
                             or t.get("position_value")),
        })
    return rows


def _join(rows, events):
    """Har band trade ko entry depth se joro; quality saaf rakho.

    1) Trade par embedded order_book_depth (sab se pakka)
    2) Event: wohi symbol+direction, entry farq <=0.05% aur
       capture waqt opened_at se 15 minute ke andar
    Na milay to maloom_nahi — purani trade par andaza nahi.
    """
    ok_events = [e for e in events if e.get("status") == "ok"]
    used = set()
    for row in rows:
        embedded = row["raw"].get("order_book_depth")
        if isinstance(embedded, dict) and embedded.get("status") == "ok":
            row["depth"] = embedded
            row["join_quality"] = "embedded"
            continue
        opened = _parse_time(row["opened_at"])
        best, best_gap = None, None
        for idx, ev in enumerate(ok_events):
            if idx in used:
                continue
            if ev.get("symbol") != row["symbol"]:
                continue
            if ev.get("direction") not in (None, row["direction"]):
                continue
            ev_entry, entry = _num(ev.get("entry")), row["entry"]
            if ev_entry and entry and abs(ev_entry - entry) / entry \
                    > 0.0005:
                continue
            at = _parse_time(ev.get("at_pkt"))
            if opened and at:
                gap = abs((opened - at).total_seconds())
                if gap > 900:
                    continue
            else:
                gap = 900.0
            if best_gap is None or gap < best_gap:
                best, best_gap = idx, gap
        if best is not None:
            used.add(best)
            row["depth"] = ok_events[best]
            row["join_quality"] = "waqt_entry_match"
        else:
            row["depth"] = None
            row["join_quality"] = "maloom_nahi"
    return rows


def build_report(root=None, now=None) -> dict:
    now = (now or datetime.now(PKT)).astimezone(PKT)
    events, kharab = read_events(root)
    from .ten_diary_pack import _raw_ledgers
    closed, opened = _raw_ledgers(root)
    rows = _join(_trade_rows(closed), events)
    for row in rows:
        ev = row.get("depth") or {}
        coverage = _num(ev.get("depth_coverage_x"))
        if coverage is None and ev.get("metrics"):
            coverage = _coverage(ev["metrics"], row["notional"] or 500.0)
        row["depth_coverage_x"] = coverage
        row["bucket"] = depth_bucket(coverage) if ev else "maloom_nahi"
    buckets = {}
    for key, label in BUCKETS:
        sub = [r for r in rows if r["bucket"] == key]
        buckets[key] = {
            "label": label, **_stats(sub),
            "coverage_x": _agg([r["depth_coverage_x"] for r in sub]),
            "bid_ask_spread_bps": _agg([
                _num(((r.get("depth") or {}).get("metrics") or {})
                     .get("bid_ask_spread_bps")) for r in sub]),
        }
    ok = [e for e in events if e.get("status") == "ok"]
    fail = [e for e in events if e.get("status") != "ok"]
    by_source = defaultdict(int)
    for e in events:
        by_source[str(e.get("source"))] += 1
    joined = [r for r in rows if r["join_quality"] != "maloom_nahi"]
    report = {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order "
                    "kabhi nahi. Munafa zamanat nahi."),
        "chief_faisla": ("2027-01-02 12:01 PKT Gemini HAAN: entry "
                         "order-book depth capture, sirf capture, "
                         "qaida tabdeeli nahi."),
        "updated_at_pkt": now.isoformat(),
        "capture": {
            "kul": len(events), "ok": len(ok), "fail": len(fail),
            "kharab_satar": kharab,
            "source_wise": dict(sorted(by_source.items())),
            "coverage_x": _agg([_num(e.get("depth_coverage_x"))
                                for e in ok]),
            "bid_ask_spread_bps": _agg([
                _num((e.get("metrics") or {})
                     .get("bid_ask_spread_bps")) for e in ok]),
            "total_depth_notional_usdt": _agg([
                _num((e.get("metrics") or {})
                     .get("total_depth_notional_usdt")) for e in ok]),
            "latency_ms": _agg([
                _num((e.get("metrics") or {}).get("latency_ms"))
                for e in ok]),
            "aakhri_capture": [
                {"at_pkt": e.get("at_pkt"), "source": e.get("source"),
                 "symbol": e.get("symbol"),
                 "direction": e.get("direction"),
                 "timeframe_minutes": e.get("timeframe_minutes"),
                 "status": e.get("status"),
                 "bucket": e.get("bucket"),
                 "depth_coverage_x": e.get("depth_coverage_x"),
                 "bid_ask_spread_bps": (e.get("metrics") or {})
                 .get("bid_ask_spread_bps"),
                 "error": e.get("error")}
                for e in events[-10:]],
        },
        "band_natija": {
            "kul_band": len(rows),
            "depth_juri_band": len(joined),
            "join_quality": {
                q: sum(r["join_quality"] == q for r in rows)
                for q in ("embedded", "waqt_entry_match",
                          "maloom_nahi")},
            "buckets": buckets,
            "patli_vs_moti_expectancy_farq": (
                _r(buckets["patli"]["expectancy"]
                   - buckets["moti"]["expectancy"])
                if buckets["patli"]["expectancy"] is not None
                and buckets["moti"]["expectancy"] is not None
                else None),
            "halat": ("sample_chhota_saboot_nahi"
                      if len(joined) < 30 else "sample_30_plus"),
            "nishan": confidence_label(len(joined)),
            "warning": WARNING if len(joined) < 30 else None,
        },
        "khuli_trade": len(opened),
        "note": ("Depth sirf asal signal par top-20 public book se "
                 "capture hoti hai (timeout <=2s, fail par entry "
                 "nahi rukti). Bucket coverage = min-side depth "
                 "notional / trade notional. Patli vs moti "
                 "post-cost net muqabla band 30+ ke baad hi pakka; "
                 "purani trade par depth andaza nahi. Qaida is "
                 "capture se nahi badalta."),
    }
    report["dashboard_lines"] = report_lines(report)
    return report


def write_snapshot(now=None, root=None) -> dict:
    base = Path(root) if root else REPO_ROOT
    report = build_report(base, now=now)
    dest_dir = base / "docs" / "library"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "order-book-depth.json"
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
    lines = [
        f"Order-book depth capture: kul {c['kul']} · ok {c['ok']} "
        f"· fail {c['fail']} · coverage ausat "
        f"{_fmt(c['coverage_x']['ausat'], 2)}x · bid-ask spread "
        f"ausat {_fmt(c['bid_ask_spread_bps']['ausat'], 2)}bps · "
        f"latency ausat {_fmt(c['latency_ms']['ausat'], 1)}ms",
        f"Band natija depth ke saath: kul band {b['kul_band']} · "
        f"depth juri {b['depth_juri_band']} ({b['nishan']}) · "
        f"{b['halat']}",
    ]
    for bucket in b["buckets"].values():
        lines.append(
            f"  {bucket['label']}: band {bucket['band_trade']} · "
            f"win {_fmt(bucket['win_pct'], 2)}% · lose "
            f"{_fmt(bucket['lose_pct'], 2)}% · net "
            f"{_fmt(bucket['net_pnl'], sign=True)} · expectancy "
            f"{_fmt(bucket['expectancy'], sign=True)} "
            f"({bucket['nishan']})")
    lines.append(
        "Patli minus moti expectancy farq "
        f"{_fmt(b['patli_vs_moti_expectancy_farq'], sign=True)}"
        + (f" · ⚠ {b['warning']}" if b["warning"] else ""))
    return lines
