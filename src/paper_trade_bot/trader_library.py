"""Trader case-study library — best traders ke public sabak.

Chief hukm 2026-12-27 13:21 PKT: deep analyze karke library hub
banao, best 50 traders ki trade history case studies (entry, exit,
profit, loss), strategies seekho, memory mein rakho, trade lene se
pehle un sabak ko analyze karke position lo (long/short, 15m/1H),
maqsad sirf profit.

Hard lines:
- Sirf PUBLIC sources. Private/stolen trade history, login data
  kabhi nahi. Har case ke saath source link lazmi; jo public na
  mile woh "not-public" saaf likha hai, andaza kabhi nahi.
- Sirf paper/shadow farzi paisa, asal order/login kabhi nahi.
- Library sabak checklist hai, jeet ka waada nahi. Backtest gate
  aur profit gate apni jagah barqarar hain.

Library data: data/trader_library.json (machine-readable),
docs/TRADER-LIBRARY.md (insaan ke parhne ke liye).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIBRARY_PATH = REPO_ROOT / "data" / "trader_library.json"

REQUIRED_FIELDS = ("name", "market", "strategy", "risk", "entry_rule",
                   "exit_rule", "case", "source", "confidence")

# Mushtarka sabak jo taqreeban har kamyab trader mein miltay hain.
# Har qaiday ke saath un traders ke naam jin ki public history se
# ye sabak sab se saaf milta hai.
LIBRARY_RULES = [
    {"rule": "trend_ke_saath",
     "label": "Trend ke saath trade, trend ke against nahi",
     "traders": ["Ed Seykota", "Richard Dennis", "Paul Tudor Jones",
                 "Mark Minervini", "Kristjan Kullamägi"]},
    {"rule": "risk_chhota",
     "label": "Har trade ka risk pehle se tay aur chhota",
     "traders": ["Larry Hite", "Marty Schwartz", "Mark Minervini",
                 "Bruce Kovner"]},
    {"rule": "stop_pehle_tay",
     "label": "Stop entry se pehle tay, sahi simt par",
     "traders": ["Jesse Livermore", "William O'Neil",
                 "Mark Minervini", "Peter Brandt"]},
    {"rule": "jeet_daudne_do",
     "label": "Jeet ko daudne do — target risk se bara (RR>=1.5)",
     "traders": ["George Soros", "Stanley Druckenmiller",
                 "David Ryan", "Dan Zanger"]},
    {"rule": "haar_kaat_do",
     "label": "Haar jald kaat do, averaging down kabhi nahi",
     "traders": ["Jesse Livermore", "Paul Tudor Jones",
                 "Marty Schwartz"]},
    {"rule": "overtrade_nahi",
     "label": "Overtrade nahi — haar ke baad revenge/flip band",
     "traders": ["Linda Raschke", "Mark Minervini",
                 "Kristjan Kullamägi"]},
    {"rule": "volume_tasdeeq",
     "label": "Volume tasdeeq ke baghair entry nahi",
     "traders": ["William O'Neil", "Dan Zanger",
                 "Kristjan Kullamägi"]},
    {"rule": "cost_hisaab",
     "label": "Fees/cost ka hisaab pehle — target cost se kaafi bara",
     "traders": ["Jim Simons", "Ken Griffin", "Paul Rotter"]},
    {"rule": "journal_lazmi",
     "label": "Har trade journal mein — wajah, entry, stop, target",
     "traders": ["Marty Schwartz", "Linda Raschke",
                 "Mark Minervini"]},
]


def load_library(path: str | Path | None = None) -> dict:
    """Library JSON parho aur jaancho. Source lazmi hai."""
    p = Path(path) if path else DEFAULT_LIBRARY_PATH
    data = json.loads(p.read_text(encoding="utf-8"))
    traders = data.get("traders")
    if not isinstance(traders, list) or not traders:
        raise ValueError("trader library khaali hai")
    for t in traders:
        missing = [f for f in REQUIRED_FIELDS
                   if not str(t.get(f, "")).strip()]
        if missing:
            raise ValueError(
                f"trader {t.get('name', '?')} mein fields ghayb: "
                + ", ".join(missing))
        if not str(t["source"]).startswith("http"):
            raise ValueError(
                f"trader {t['name']} ka source link nahi hai — "
                "source lazmi hai, andaza nahi")
    return data


def library_stats(data: dict) -> dict:
    traders = data["traders"]
    with_case = [t for t in traders
                 if not str(t["case"]).lower().startswith("not-public")]
    return {"traders": len(traders),
            "cases_with_source": len(with_case),
            "not_public": len(traders) - len(with_case)}


def _parse_time(text):
    try:
        dt = datetime.fromisoformat(str(text))
    except (TypeError, ValueError):
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=PKT)


def evaluate_trader_checklist(signal: dict,
                              closed_trades: list[dict] | None = None,
                              config: dict | None = None,
                              now: datetime | None = None) -> dict:
    """Entry se pehle library sabak checklist — pass/fail har qaida.

    Hard fail (block): stop ghayb/ghalat simt, RR < 1.5, risk hadd
    se bara, journal adhoora, trend maloom ho aur against ho.
    Baqi fail log hotay hain lekin akelay block nahi karte — woh
    kaam entry_checklist ke sakht gates pehle se karte hain.
    """
    cfg = (config or {}).get("reset", {})
    now = now or datetime.now(PKT)
    if now.tzinfo is None:
        now = now.replace(tzinfo=PKT)
    direction = str(signal.get("direction", "long")).lower()
    sign = 1.0 if direction == "long" else -1.0
    entry = signal.get("entry", signal.get("price"))
    stop = signal.get("stop")
    target = signal.get("target")
    results = []

    def add(rule, passed, detail, hard=False):
        meta = next(r for r in LIBRARY_RULES if r["rule"] == rule)
        results.append({"rule": rule, "label": meta["label"],
                        "pass": bool(passed), "detail": detail,
                        "hard": hard, "traders": meta["traders"]})

    # Trend ke saath — EMA maloom hon to jaancho, warna unknown
    ema50, ema200 = signal.get("ema50"), signal.get("ema200")
    if ema50 is not None and ema200 is not None:
        aligned = sign * (float(ema50) - float(ema200)) > 0
        add("trend_ke_saath", aligned,
            f"EMA50 {float(ema50):.6g} EMA200 {float(ema200):.6g} "
            f"{direction} ke {'saath' if aligned else 'against'}",
            hard=not aligned)
    else:
        add("trend_ke_saath", False,
            "EMA50/200 signal mein nahi — trend tasdeeq unknown")

    # Risk chhota — stop faasla x notional hadd ke andar
    notional = float(signal.get("notional", 100.0))
    max_risk = float(cfg.get("trader_max_risk_usdt", 6.0))
    if entry and stop:
        risk_usdt = abs(float(entry) - float(stop)) / float(entry) \
            * notional
        add("risk_chhota", risk_usdt <= max_risk,
            f"risk {risk_usdt:.4f} USDT (hadd {max_risk:g})",
            hard=risk_usdt > max_risk)
    else:
        add("risk_chhota", False, "entry/stop ghayb — risk unknown",
            hard=True)

    # Stop pehle tay, sahi simt
    stop_ok = bool(entry and stop
                   and sign * (float(entry) - float(stop)) > 0)
    add("stop_pehle_tay", stop_ok,
        f"stop {stop} entry {entry} {direction}" if stop_ok
        else "stop ghayb ya ghalat simt par hai", hard=not stop_ok)

    # Jeet daudne do — RR >= 1.5
    rr = None
    if entry and stop and target and float(entry) != float(stop):
        rr = abs(float(target) - float(entry)) \
            / abs(float(entry) - float(stop))
    add("jeet_daudne_do", rr is not None and rr >= 1.5,
        f"RR {rr:.2f}" if rr is not None else "target/stop ghayb",
        hard=rr is None or rr < 1.5)

    # Haar kaat do — averaging down ka koi signal nahi hona chahiye
    add("haar_kaat_do", not signal.get("averaging_down"),
        "averaging down nahi" if not signal.get("averaging_down")
        else "averaging down signal — mana hai",
        hard=bool(signal.get("averaging_down")))

    # Overtrade nahi — usi coin taaza haar ke baad entry nahi
    symbol = signal.get("symbol")
    revenge_min = float(cfg.get("revenge_cooldown_minutes", 120))
    recent = None
    for t in closed_trades or []:
        if t.get("symbol") != symbol or float(t.get("pnl", 0)) >= 0:
            continue
        exit_at = _parse_time(t.get("exit_at") or t.get("opened_at"))
        if exit_at is None:
            continue
        age = (now - exit_at).total_seconds() / 60.0
        if 0 <= age < revenge_min:
            recent = age
    add("overtrade_nahi", recent is None,
        "taaza haar nahi" if recent is None
        else f"{symbol} haar ko {recent:.0f} minute — revenge zone")

    # Volume tasdeeq
    vol = signal.get("volume_ratio_5m", signal.get("volume_ratio"))
    min_vol = float(cfg.get("min_volume_ratio", 3.0))
    add("volume_tasdeeq", vol is not None and float(vol) >= min_vol,
        f"volume ratio {vol} (hadd {min_vol:g})"
        if vol is not None else "volume ratio ghayb")

    # Cost hisaab — target round-trip cost ka kam az kam 3 guna
    target_pct = signal.get("target_distance_pct")
    if target_pct is None and entry and target:
        target_pct = sign * (float(target) - float(entry)) \
            / float(entry) * 100.0
    cost_mult = float(cfg.get("cost_cap_multiple", 3.0))
    round_trip_pct = 0.14
    add("cost_hisaab",
        target_pct is not None
        and float(target_pct) >= round_trip_pct * cost_mult,
        f"target {float(target_pct):.3f}% vs cost hadd "
        f"{round_trip_pct * cost_mult:.3f}%"
        if target_pct is not None else "target faasla ghayb")

    # Journal lazmi — tamam fields maujood
    journal_fields = ("symbol", "direction", "timeframe_minutes")
    journal_ok = all(signal.get(f) for f in journal_fields) \
        and bool(entry and stop and target)
    add("journal_lazmi", journal_ok,
        "symbol/simt/timeframe/entry/stop/target darj"
        if journal_ok else "journal fields adhooray hain",
        hard=not journal_ok)

    hard_fails = [r for r in results if r["hard"] and not r["pass"]]
    return {"rules": results,
            "passed": sum(1 for r in results if r["pass"]),
            "total": len(results),
            "hard_fails": [f"{r['label']}: {r['detail']}"
                           for r in hard_fails],
            "allowed": not hard_fails}
