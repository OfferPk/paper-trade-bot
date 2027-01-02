"""Sympathy / related-coin tareeqa — Chief hukm 2026-12-28 00:33 PKT.

Coin tez urh jaye to us ke peechay nahi bhagna. Related coin jo
abhi nahi urha, sirf woh dekho. Related honay ka saboot asal band
candles ke returns correlation se hai, sector ka andaza nahi.
Hisaab asal entry/decision waqt se lagta hai; pehle ki harkat ka
faida kabhi nahi gina jata. Harkat poori kar chuka coin list se
bahar. Saboot kam ho to no trade.

Finder aur verifier alag hain: finder sirf candidate deta hai,
verifier maujooda cohort gates + checklist se mana kar sakta hai.
Gate hadd Chief manzoori baghair nahi badli. Alag shadow cohort,
sirf farzi paisa, asal order/login kabhi nahi.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .indicators import correlation
from .reset import (LEVERAGE, LIVE_MARGIN, LIVE_NOTIONAL, PKT, _indicators,
                    check_cohort_exit, entry_checklist, rcfg,
                    save_cohorts, signal_at, summarize_cohort)

DEFAULTS = {
    "leader_lookback_candles": 4,
    "leader_min_move_pct": 2.0,
    "correlation_lookback": 60,
    "min_correlation": 0.60,
    "candidate_max_move_pct": 1.0,
    "candidate_max_leader_fraction": 0.35,
    "exhausted_move_pct": 2.0,
}


def _cfg(config):
    out = dict(DEFAULTS)
    out.update(rcfg(config or {}).get("sympathy", {}))
    if out.get("real_orders"):
        raise ValueError("sympathy mein real_orders on hai — ruk gaya")
    return out


def _move_pct(candles, lookback):
    if len(candles) <= lookback:
        return None
    start = float(candles[-1 - lookback]["close"])
    end = float(candles[-1]["close"])
    return (end / start - 1.0) * 100.0 if start > 0 else None


def find_candidates(candles_by_symbol, timeframe_minutes, config=None):
    """Finder: leader + related lagging candidate, approve nahi karta."""
    cfg = _cfg(config)
    lookback = int(cfg["leader_lookback_candles"])
    moves = {s: _move_pct(c, lookback)
             for s, c in candles_by_symbol.items()}
    moves = {s: m for s, m in moves.items() if m is not None}
    leaders = [(s, m) for s, m in moves.items()
               if abs(m) >= float(cfg["leader_min_move_pct"])]
    leaders.sort(key=lambda x: abs(x[1]), reverse=True)
    candidates, exhausted = [], []
    for symbol, move in moves.items():
        if abs(move) >= float(cfg["exhausted_move_pct"]):
            exhausted.append(symbol)
    for leader, leader_move in leaders:
        direction = "long" if leader_move > 0 else "short"
        sign = 1.0 if leader_move > 0 else -1.0
        leader_closes = [float(c["close"])
                         for c in candles_by_symbol[leader]]
        for symbol, move in moves.items():
            if symbol == leader or symbol in exhausted:
                continue
            # Candidate abhi nahi urha: simt wali harkat chhoti ho,
            # leader ke muqablay bhi peechay ho.
            directed = sign * move
            if directed > float(cfg["candidate_max_move_pct"]):
                continue
            if directed > abs(leader_move) * float(
                    cfg["candidate_max_leader_fraction"]):
                continue
            closes = [float(c["close"])
                      for c in candles_by_symbol[symbol]]
            corr = correlation(closes, leader_closes,
                               int(cfg["correlation_lookback"]))
            if corr is None or corr < float(cfg["min_correlation"]):
                continue
            last = candles_by_symbol[symbol][-1]
            candidates.append({
                "symbol": symbol, "leader": leader,
                "direction": direction,
                "timeframe_minutes": timeframe_minutes,
                "leader_move_pct": round(leader_move, 4),
                "candidate_move_pct": round(move, 4),
                "lag_pct": round(abs(leader_move) - directed, 4),
                "correlation": round(corr, 4),
                "correlation_lookback": int(cfg["correlation_lookback"]),
                "decision_price": float(last["close"]),
                "decision_candle_open_time_ms": last.get("open_time_ms"),
                "evidence": ["leader_move", "correlation",
                             "candidate_lagging"],
                "finder": "sympathy_finder",
            })
    candidates.sort(key=lambda x: (x["correlation"], x["lag_pct"]),
                    reverse=True)
    return {"leaders": [{"symbol": s, "move_pct": round(m, 4)}
                        for s, m in leaders],
            "exhausted_excluded": sorted(exhausted),
            "candidates": candidates}


def verify_candidate(candidate, candles, closed_trades, config=None,
                     now=None, live_price=None):
    """Verifier: finder se alag, maujooda gates par mana kar sakta hai."""
    now = now or datetime.now(PKT)
    reasons = []
    if len(candidate.get("evidence", [])) < 3:
        reasons.append("saboot kam — no trade")
    indicators = _indicators(candles)
    i = len(candles) - 1
    # Chief 2026-12-29: entry live qeemat, purani close kabhi nahi.
    if not live_price or float(live_price.get("price", 0)) <= 0:
        return {"approved": False,
                "reasons": reasons + ["live qeemat nahi mili — entry purani qeemat par nahi hogi"],
                "signal": None, "verifier": "sympathy_verifier_separate"}
    signal = signal_at(candles, indicators, i,
                       int(candidate["timeframe_minutes"]), config,
                       entry_override=float(live_price["price"]))
    if signal is not None:
        signal["entry_price_basis"] = "live_ticker"
        signal["entry_price_source"] = live_price.get("source")
        signal["entry_price_at_pkt"] = live_price.get("fetched_at_pkt")
    if signal is None:
        reasons.append("maujooda cohort gates pass nahi — no trade")
    elif signal["direction"] != candidate["direction"]:
        reasons.append("signal simt leader simt se nahi milti — no trade")
    if signal is not None and not reasons:
        signal["symbol"] = candidate["symbol"]
        check = entry_checklist(signal, closed_trades, config or {},
                                now=now)
        reasons.extend(check["blocks"])
    return {"approved": not reasons, "reasons": reasons,
            "signal": signal if not reasons else None,
            "verifier": "sympathy_verifier_separate"}


def new_ledger():
    return {"paper_only": True, "shadow_only": True,
            "warning": "Sympathy cohort SHADOW: sirf farzi paisa, "
                       "asal order/login kabhi nahi.",
            "open_trade": None, "closed_trades": [], "scan_log": []}


def load_ledger(path):
    path = Path(path)
    if not path.exists():
        return new_ledger()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("shadow_only"):
        raise ValueError("sympathy ledger shadow_only nahi — ruk gaya")
    return data


def save_ledger(path, data):
    save_cohorts(path, data)


def record_scan(ledger, found, decisions, timeframe_minutes, now=None):
    now = now or datetime.now(PKT)
    row = {"at": now.isoformat(), "timeframe_minutes": timeframe_minutes,
           "leaders": found["leaders"],
           "exhausted_excluded": found["exhausted_excluded"],
           "candidates": len(found["candidates"]),
           "approved": sum(d["approved"] for d in decisions),
           "rejected": sum(not d["approved"] for d in decisions),
           "decisions": [{"symbol": d["candidate"]["symbol"],
                          "leader": d["candidate"]["leader"],
                          "approved": d["approved"],
                          "reasons": d["reasons"]} for d in decisions]}
    ledger.setdefault("scan_log", []).append(row)
    return row


def open_trade(ledger, candidate, signal, now=None):
    """Approved signal par alag shadow trade, entry decision waqt se."""
    if ledger.get("open_trade"):
        return None
    now = now or datetime.now(PKT)
    sign = 1.0 if signal["direction"] == "long" else -1.0
    entry = float(signal["entry"])
    trade = {"symbol": candidate["symbol"], "leader": candidate["leader"],
             "direction": signal["direction"],
             "strategy": "sympathy_related_coin",
             "timeframe_minutes": int(candidate["timeframe_minutes"]),
             "timeframe_label": f"{candidate['timeframe_minutes']}m",
             "leverage": LEVERAGE, "entry": entry,
             "stop": float(signal["stop"]),
             "target": float(signal["target"]),
             "liquidation_price": entry * (
                 1.0 - sign * (100.0 / LEVERAGE - 0.5) / 100.0),
             "margin": LIVE_MARGIN, "notional": LIVE_NOTIONAL,
             "size_basis": "chief_2027-01-01_margin_50_100",
             "opened_at": now.isoformat(),
             "entry_candle_open_time_ms": candidate.get(
                 "decision_candle_open_time_ms"),
             "entry_price_basis": signal.get("entry_price_basis", "live_ticker"),
             "entry_price_source": signal.get("entry_price_source"),
             "entry_price_at_pkt": signal.get("entry_price_at_pkt"),
             "order_book_depth": signal.get("order_book_depth"),
             "evidence": {k: candidate.get(k) for k in (
                 "leader_move_pct", "candidate_move_pct", "lag_pct",
                 "correlation", "correlation_lookback")},
             "shadow_only": True}
    ledger["open_trade"] = trade
    return trade


def check_exit(ledger, candles, now=None):
    trade = ledger.get("open_trade")
    if not trade:
        return None
    holder = {"cohorts": {f"{trade['timeframe_minutes']}m": ledger}}
    return check_cohort_exit(holder, trade["timeframe_minutes"],
                             candles, now=now)


def line(ledger, found=None, decisions=None):
    s = summarize_cohort(ledger["closed_trades"])
    scans = ledger.get("scan_log", [])
    cand = sum(r["candidates"] for r in scans)
    appr = sum(r["approved"] for r in scans)
    rej = sum(r["rejected"] for r in scans)
    base = (f"Sympathy cohort: scan {len(scans)} candidate {cand} "
            f"approved {appr} rejected {rej} | band {s['closed']} "
            f"win {s['win']} lose {s['lose']} gross {s['gross_pnl']:+.4f} "
            f"costs {s['costs']:.4f} net {s['net_pnl']:+.4f} khuli "
            f"{ledger['open_trade']['symbol'] if ledger.get('open_trade') else None}")
    if found is not None:
        leaders = ",".join(f"{x['symbol']}{x['move_pct']:+.2f}%"
                           for x in found["leaders"]) or "koi nahi"
        base += (f" | is scan leader {leaders} exhausted-bahar "
                 f"{len(found['exhausted_excluded'])} candidate "
                 f"{len(found['candidates'])}")
    return base
