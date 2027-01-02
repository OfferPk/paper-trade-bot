"""Near-miss candidate forward shadow outcome — sirf saboot.

Chief/Gemini HAAN 2027-01-02 18:01 PKT: jo candidate baqi
tamam gates pass karke sirf volume>=3 par rukay, un ke farzi
entry/stop/target par aglay cohort muddat mein target pehle
hit hota ya stop, aggregated shadow natija kharch ke baad
net ke saath log ho.

Duplicate audit: 6-diary near-miss pehle se har ek-gate
candidate ko baad walay scan ki sparse live qeemat aur flat
0.14% cost se naapti hai. Asal gap ye tha: volume-only
subset ka forward natija band candles ke high/low se, asal
strategy max-hold (24h) tak, fee+slippage+funding ke saath
aur same-candle stop-first tie-break se nahi naapa jata tha.
Ye module wohi gap bharta hai; purani diary nahi badalti.

Bot Manager shartein: 16:01 all-gates vector ka post-cost
natija; realistic round-trip fee+slippage+funding (reset
_costs wohi formula), conservative stop-first, extra
blocking API load nahi (resolution snapshot refresh par
deferred, group cap + 2s timeout, entry raastay par koi
call nahi), zero-lookahead (sirf faislay ke BAAD khulne
wali band candles; faislay wali candle ka high/low istemal
nahi kyunke us mein faislay se pehle ki harkat bhi hai),
chhotay sample par gate faisla nahi. QAIDA-TABDEELI NONE:
volume>=3, 120s, size, entry/exit qaida bilkul nahi badla.

Core + 5 enhancements:
1. Deferred grouped resolution: symbol+timeframe par ek
   public klines call, cap/timeout/attempt hadd, cache
   dedupe — wohi candidate dobara resolve nahi hota
2. Stop-first tie-break + gap-open par asal open exit
   (stop gap zyada nuqsan, target gap zyada munafa)
3. Cost breakdown fee/slippage/funding alag, holding
   minutes ke saath; net margin (100) se neechay nahi
4. Direction/timeframe/volume-ratio bucket aggregated,
   exit-reason taqseem, profit factor, expectancy
5. Data-gap/pending alag nishan (andaza kabhi nahi) +
   sample warning: band 30 se kam gate dawa nahi
"""
from __future__ import annotations
import copy, json, os, statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .reset import _costs
from .sample_confidence import WARNING, confidence_label
from .six_diary_pack import REPO_ROOT, _num, _parse_time, _r
from .six_diary_pack import events_path as _six_events_path

PKT = timezone(timedelta(hours=5))
MARGIN, NOTIONAL = 100.0, 500.0
MAX_HOLD_HOURS = 24.0
RESOLVE_TIMEOUT_SECONDS = 2
RESOLVE_MAX_GROUPS = 5
RESOLVE_MAX_ATTEMPTS = 5
CANDLE_LIMIT = 120


def resolutions_path(root=None):
    o = os.environ.get("PAPER_NEAR_MISS_FORWARD_RESOLUTIONS")
    if o: return Path(o)
    return (Path(root) if root else REPO_ROOT) / "data" / \
        "near_miss_forward_shadow_resolutions.jsonl"


def _key(ev, cand):
    if cand.get("diary_key"): return str(cand["diary_key"])
    return "|".join(str(x) for x in (
        str(ev.get("symbol") or "").upper(),
        f"{ev.get('timeframe_minutes')}m",
        cand.get("direction"),
        ev.get("signal_bar_close_at") or ev.get("at_pkt")))


def candidates(root=None):
    """Sirf volume par rukay candidate, exact rejection record se."""
    # Raw six-diary log parho: purana read_events slot (ghanta)
    # par dedupe karta hai, is liye :31 wala doosra scan usi
    # ghantay mein chhup jata tha. Yahan dedupe candidate key
    # (diary_key / symbol+tf+direction+waqt) par hai.
    events, kharab = [], 0
    try:
        lines = _six_events_path(root).read_text(
            encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        if not line.strip(): continue
        try: ev = json.loads(line)
        except json.JSONDecodeError: kharab += 1; continue
        if isinstance(ev, dict) and ev.get("kind") == "cohort_check":
            events.append(ev)
    rows, seen = [], set()
    for ev in events:
        for cand in ev.get("candidates") or []:
            if not isinstance(cand, dict): continue
            if list(cand.get("failed_gates") or []) != ["volume"]:
                continue
            key = _key(ev, cand)
            if key in seen: continue
            seen.add(key)
            rows.append({
                "dedupe_key": key, "symbol": str(
                    ev.get("symbol") or "").upper(),
                "direction": cand.get("direction"),
                "timeframe_minutes": ev.get("timeframe_minutes"),
                "at_pkt": ev.get("at_pkt"),
                "signal_bar_close_at": ev.get("signal_bar_close_at"),
                "entry": _num(cand.get("entry")),
                "stop": _num(cand.get("stop")),
                "target": _num(cand.get("target")),
                "volume_ratio": _num(cand.get("volume_ratio")),
                "rsi": _num(cand.get("rsi"))})
    return rows, kharab


def read_resolutions(root=None):
    out, kharab = {}, 0
    try:
        lines = resolutions_path(root).read_text(
            encoding="utf-8").splitlines()
    except OSError:
        return out, kharab
    for line in lines:
        if not line.strip(): continue
        try: rec = json.loads(line)
        except json.JSONDecodeError: kharab += 1; continue
        if isinstance(rec, dict) and rec.get("dedupe_key"):
            out[rec["dedupe_key"]] = rec  # aakhri record jeet-ta hai
    return out, kharab


def _append(root, rec):
    path = resolutions_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _result(cand, reason, exit_price, exit_at):
    sign = 1.0 if cand["direction"] == "long" else -1.0
    start = _parse_time(cand.get("at_pkt"))
    holding = max(0.0, (exit_at - start).total_seconds() / 60.0)
    gross = sign * NOTIONAL * (exit_price / cand["entry"] - 1.0)
    fee = NOTIONAL * 0.05 / 100.0 * 2
    slippage = NOTIONAL * 0.02 / 100.0 * 2
    funding = NOTIONAL * 0.01 / 100.0 * holding / 480.0
    costs = _costs(holding, NOTIONAL)
    net = max(gross - costs, -MARGIN)
    return {"halat": "band", "exit_reason": reason,
            "exit": _r(exit_price, 10),
            "exit_at_pkt": exit_at.isoformat(),
            "holding_minutes": _r(holding, 2),
            "gross_pnl": _r(gross), "fee": _r(fee),
            "slippage": _r(slippage), "funding": _r(funding),
            "costs": _r(costs), "net_pnl": _r(net),
            "outcome": "win" if net > 0 else "lose" if net < 0
            else "breakeven",
            "basis": "band_candles_stop_first"}


def evaluate_forward(cand, candles, now=None):
    """Band candles se forward natija (pure, zero-lookahead).

    candles: [{open_time_ms, open, high, low, close}] band
    candles. Sirf faislay ke baad khulne wali candle istemal
    hoti hai. Same candle mein stop+target dono hon to stop
    pehle (conservative). Coverage adhoori ho to pending,
    deadline guzar jaye aur coverage na mile to data_gap —
    andaza kabhi nahi.
    """
    now = (now or datetime.now(PKT)).astimezone(PKT)
    start = _parse_time(cand.get("at_pkt"))
    tf = cand.get("timeframe_minutes")
    if (not start or cand.get("direction") not in ("long", "short")
            or not cand.get("entry") or cand.get("stop") is None
            or cand.get("target") is None or not tf):
        return {"halat": "data_gap", "wajah": "record_adhoora"}
    sign = 1.0 if cand["direction"] == "long" else -1.0
    deadline = start + timedelta(hours=MAX_HOLD_HOURS)
    start_ms = int(start.timestamp() * 1000)
    rows = []
    for c in candles or []:
        try:
            rows.append({"open_ms": int(c["open_time_ms"]),
                         "open": float(c["open"]),
                         "high": float(c["high"]),
                         "low": float(c["low"]),
                         "close": float(c["close"])})
        except (KeyError, TypeError, ValueError):
            continue
    rows.sort(key=lambda r: r["open_ms"])
    forward = [r for r in rows if r["open_ms"] >= start_ms]
    if not forward:
        return {"halat": "data_gap" if now >= deadline else "pending",
                "wajah": "forward_candle_nahi"}
    # Pehli forward candle faislay ke ek timeframe ke andar
    # khulni chahiye; der se shuru coverage = beech ka data
    # ghayb, natija andaza hoga.
    if forward[0]["open_ms"] > start_ms + int(tf) * 60_000:
        return {"halat": "data_gap", "wajah": "coverage_der_se_shuru"}
    last_close_at = None
    for r in forward:
        open_at = datetime.fromtimestamp(r["open_ms"] / 1000, tz=PKT)
        close_at = open_at + timedelta(minutes=int(tf))
        if open_at >= deadline: break
        last_close_at = close_at
        o, h, l = r["open"], r["high"], r["low"]
        if sign * (o - cand["stop"]) <= 0:
            return _result(cand, "stop_gap", o, open_at)
        if sign * (o - cand["target"]) >= 0:
            return _result(cand, "target_gap", o, open_at)
        stop_hit = l <= cand["stop"] if sign > 0 else h >= cand["stop"]
        target_hit = (h >= cand["target"] if sign > 0
                      else l <= cand["target"])
        if stop_hit:  # tie par bhi stop pehle
            return _result(cand, "stop", cand["stop"], close_at)
        if target_hit:
            return _result(cand, "target", cand["target"], close_at)
        if close_at >= deadline:
            return _result(cand, "time_stop", r["close"], close_at)
    if now >= deadline:
        if last_close_at and last_close_at >= deadline:
            return {"halat": "data_gap", "wajah": "coverage_adhoori"}
        return {"halat": "data_gap", "wajah": "deadline_coverage_nahi"}
    return {"halat": "pending",
            "aakhri_band_candle_close_at_pkt":
                last_close_at.isoformat() if last_close_at else None}


def _default_fetcher(symbol, tf, config):
    from .data import fetch_klines_with_fallback
    cfg = copy.deepcopy(config or {})
    cfg.setdefault("data", {})["timeout_seconds"] = \
        RESOLVE_TIMEOUT_SECONDS
    ds = fetch_klines_with_fallback(
        symbol, cfg, min_bars=1, interval=f"{int(tf)}m",
        limit=CANDLE_LIMIT)
    return [{"open_time_ms": c.open_time_ms, "open": c.open,
             "high": c.high, "low": c.low, "close": c.close}
            for c in ds.candles], ds.source


def _load_config(root):
    try:
        return json.loads(((Path(root) if root else REPO_ROOT)
                           / "config.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def resolve_pending(root=None, now=None, config=None,
                    candle_fetcher=None, max_groups=RESOLVE_MAX_GROUPS):
    """Deferred resolution: entry raastay par kabhi nahi chalta."""
    now = (now or datetime.now(PKT)).astimezone(PKT)
    rows, _ = candidates(root)
    done, _ = read_resolutions(root)
    pending = [r for r in rows
               if (done.get(r["dedupe_key"]) or {}).get("halat")
               not in ("band", "data_gap")]
    groups = defaultdict(list)
    for r in pending:
        groups[(r["symbol"], r["timeframe_minutes"])].append(r)
    resolved = 0
    for (symbol, tf), group in list(groups.items())[:max_groups]:
        try:
            if candle_fetcher is not None:
                fetched = candle_fetcher(symbol, tf)
                candles, source = (fetched if isinstance(fetched, tuple)
                                   else (fetched, "injected"))
            else:
                candles, source = _default_fetcher(
                    symbol, tf, config or _load_config(root))
            error = None
        except Exception as exc:  # deferred hai, scan nahi rukta
            candles, source, error = [], None, str(exc)[:200]
        for cand in group:
            prev = done.get(cand["dedupe_key"]) or {}
            attempts = int(prev.get("attempts") or 0) + 1
            if error:
                outcome = {"halat": "data_gap"
                           if attempts >= RESOLVE_MAX_ATTEMPTS
                           else "pending", "wajah": "fetch_fail",
                           "error": error}
            else:
                outcome = evaluate_forward(cand, candles, now=now)
            rec = {"kind": "near_miss_forward_resolution",
                   "paper_only": True, "dedupe_key": cand["dedupe_key"],
                   "symbol": symbol, "timeframe_minutes": tf,
                   "attempts": attempts, "source": source,
                   "resolved_at_pkt": now.isoformat(), **outcome}
            try: _append(root, rec)
            except OSError: pass
            resolved += 1
    return resolved


def _agg(rows):
    band = [r for r in rows if r["shadow"].get("halat") == "band"]
    win = sum(r["shadow"]["outcome"] == "win" for r in band)
    lose = sum(r["shadow"]["outcome"] == "lose" for r in band)
    gross = sum(r["shadow"]["gross_pnl"] for r in band)
    costs = sum(r["shadow"]["costs"] for r in band)
    net = sum(r["shadow"]["net_pnl"] for r in band)
    gains = sum(r["shadow"]["net_pnl"] for r in band
                if r["shadow"]["net_pnl"] > 0)
    losses = -sum(r["shadow"]["net_pnl"] for r in band
                  if r["shadow"]["net_pnl"] < 0)
    reasons = defaultdict(int)
    for r in band: reasons[r["shadow"]["exit_reason"]] += 1
    return {"candidate": len(rows), "band": len(band),
            "pending": sum(r["shadow"].get("halat") == "pending"
                           for r in rows),
            "data_gap": sum(r["shadow"].get("halat") == "data_gap"
                            for r in rows),
            "win": win, "lose": lose,
            "breakeven": len(band) - win - lose,
            "win_pct": _r(100.0 * win / len(band), 2) if band else None,
            "lose_pct": _r(100.0 * lose / len(band), 2) if band else None,
            "gross_pnl": _r(gross), "costs": _r(costs),
            "fee": _r(sum(r["shadow"]["fee"] for r in band)),
            "slippage": _r(sum(r["shadow"]["slippage"] for r in band)),
            "funding": _r(sum(r["shadow"]["funding"] for r in band)),
            "net_pnl": _r(net),
            "expectancy": _r(net / len(band)) if band else None,
            "profit_factor": _r(gains / losses, 4) if losses else None,
            "exit_reasons": dict(sorted(reasons.items())),
            "ausat_holding_minutes": _r(statistics.fmean(
                [r["shadow"]["holding_minutes"] for r in band]), 2)
                if band else None,
            "nishan": confidence_label(len(band)),
            "warning": WARNING if len(band) < 30 else None}


def _bucket(ratio):
    if ratio is None: return "maloom_nahi"
    if ratio < 1: return "vol_1_se_kam"
    if ratio < 2: return "vol_1_2"
    return "vol_2_3"


def build_report(root=None, now=None):
    now = (now or datetime.now(PKT)).astimezone(PKT)
    rows, kharab = candidates(root)
    done, kharab2 = read_resolutions(root)
    for r in rows:
        r["shadow"] = done.get(r["dedupe_key"]) or {"halat": "pending"}
    def grouped(keyfn):
        g = defaultdict(list)
        for r in rows: g[keyfn(r)].append(r)
        return {k: _agg(g[k]) for k in sorted(g, key=str)}
    kul = _agg(rows)
    report = {"paper_only": True,
        "warning": "Sirf farzi paisa, asal paisa/login/order kabhi nahi.",
        "chief_faisla": "2027-01-02 18:01 PKT Gemini HAAN: near-miss "
                        "forward shadow, sirf volume par rukay "
                        "candidate, QAIDA-TABDEELI NONE.",
        "updated_at_pkt": now.isoformat(),
        "kharab_satar": kharab + kharab2,
        "duplicate_audit": "6-diary near-miss sparse scan qeemat + flat "
                           "cost par hai; ye volume-only forward "
                           "band-candle high/low, max-hold 24h, "
                           "fee+slippage+funding, stop-first hai.",
        "kul": kul,
        "direction_wise": grouped(lambda r: r["direction"] or "maloom_nahi"),
        "timeframe_wise": grouped(
            lambda r: str(r["timeframe_minutes"])),
        "volume_bucket_wise": grouped(
            lambda r: _bucket(r["volume_ratio"])),
        "aakhri_candidate": [
            {"symbol": r["symbol"], "direction": r["direction"],
             "timeframe_minutes": r["timeframe_minutes"],
             "at_pkt": r["at_pkt"], "volume_ratio": r["volume_ratio"],
             "halat": r["shadow"].get("halat"),
             "exit_reason": r["shadow"].get("exit_reason"),
             "net_pnl": r["shadow"].get("net_pnl")}
            for r in rows[-10:]],
        "halat": "sample_chhota_saboot_nahi" if kul["band"] < 30
                 else "sample_30_plus",
        "note": "Sirf faislay ke baad khulne wali band candles; "
                "same-candle tie par stop pehle. Band 30 se kam "
                "gate par koi dawa nahi, qaida saboot + Chief "
                "hukm se hi badlega."}
    report["dashboard_lines"] = report_lines(report)
    return report


def write_snapshot(now=None, root=None, resolve=False, config=None,
                   candle_fetcher=None):
    if resolve:
        try:
            resolve_pending(root=root, now=now, config=config,
                            candle_fetcher=candle_fetcher)
        except Exception:
            pass  # snapshot/scan kabhi nahi rukta
    base = Path(root) if root else REPO_ROOT
    report = build_report(base, now=now)
    dest_dir = base / "docs" / "library"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "near-miss-forward-shadow.json"
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=1)
                   + "\n", encoding="utf-8")
    os.replace(tmp, dest)
    return report


def _fmt(v, d=4):
    return "—" if v is None else f"{v:.{d}f}"


def report_lines(report):
    k = report["kul"]
    lines = [
        f"Near-miss forward shadow (sirf volume rukay): candidate "
        f"{k['candidate']} · band {k['band']} · pending {k['pending']} "
        f"· data_gap {k['data_gap']} · win {k['win']} "
        f"({_fmt(k['win_pct'], 2)}%) · lose {k['lose']} "
        f"({_fmt(k['lose_pct'], 2)}%) · net {_fmt(k['net_pnl'])} · "
        f"expectancy {_fmt(k['expectancy'])} · PF "
        f"{_fmt(k['profit_factor'], 3)} · kharch {_fmt(k['costs'])} "
        f"(fee {_fmt(k['fee'])}, slippage {_fmt(k['slippage'])}, "
        f"funding {_fmt(k['funding'])})",
        f"  exit {k['exit_reasons'] or '—'} · ausat holding "
        f"{_fmt(k['ausat_holding_minutes'], 1)}m · {report['halat']} "
        f"— band 30 se kam gate dawa nahi, qaida nahi badla"]
    for name, sub in report["volume_bucket_wise"].items():
        lines.append(
            f"  {name}: candidate {sub['candidate']} band {sub['band']} "
            f"net {_fmt(sub['net_pnl'])} expectancy "
            f"{_fmt(sub['expectancy'])}")
    return lines
