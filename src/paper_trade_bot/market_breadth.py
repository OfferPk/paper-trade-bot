"""Danger entry market breadth snapshot — sirf report, qaida nahi.

Chief hukm 2026-12-31 22:42 PKT (21:01 hourly idea): danger-skill
entry par market breadth snapshot log mein rakho, taake saboot mile
ke skill asal girti market mein kaam karti hai ya nahi.

Core: danger candidate/entry ke lamhay cohort universe (10 coins)
ki band candles se breadth ginna — kitnay coin oopar/neechaay,
median harkat, BTC harkat — aur snapshot event log + trade record
mein mehfooz karna. Baad mein band trade ka natija usi snapshot ke
regime se jor kar win/lose/net dikhaya jata hai.

Enhancements:
1. Regime label: girti_market / kamzor / mili_juli / mazboot /
   barhti_market (sirf report label, entry qaida nahi).
2. BTC harkat, median/ausat, dispersion aur sab se kamzor/mazboot
   coin — ek coin ki harkat poori market na samjhi jaye.
3. SMA50 se neechay coins ka % aur 20-candle nayi low walay coins.
4. Band trade outcome join: regime/skill wise band/win/lose/net/
   expectancy/profit factor, sample label ke saath.
5. Counter-breadth tag (2027-01-02 19:01 XRP short, breadth
   10/10 oopar): direction mazboot breadth ke khilaf ho to sirf
   tag/log, entry qaida nahi badalta.
7. Counter-breadth aggregated summary (2027-01-02 20:01 Gemini
   HAAN): mojooda band-trade ledger mein exact raw-ratio column
   (maslan "10/10 up · 0/10 down", stored counts se, extra API
   call nahi) aur counter banam breadth-ke-saath gross/costs/net
   summary, chhota sample label ke saath. Alag diary nahi.
6. Dedupe key, atomic dashboard snapshot, kharab satar skip,
   purani trade (snapshot se pehle ki) alag ginti, recording fail
   ho to scan kabhi nahi rukta.

Koi gate, volume>=3, 120-second hadd, entry, exit, sizing ya risk
qaida nahi badalta. Sirf farzi paisa; asal paisa/login/order ka
koi rasta yahan nahi. Snapshot hamesha signal wali band candle
tak ke data se banta hai — aagay ki qeemat kabhi nahi (lookahead
mana hai).
"""
from __future__ import annotations

import hashlib
import json
import os
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
RETENTION_DAYS = 90
MIN_EVIDENCE_SAMPLE = 20
REGIMES = ("girti_market", "kamzor", "mili_juli", "mazboot",
           "barhti_market", "data_nahi")


def events_path() -> Path:
    override = os.environ.get("PAPER_MARKET_BREADTH_EVENTS")
    if override:
        return Path(override)
    return REPO_ROOT / "data" / "market_breadth_events.jsonl"


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_MARKET_BREADTH_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "market-breadth.json"


def _parse(value) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value
    elif value:
        try:
            parsed = datetime.fromisoformat(
                str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=PKT)
    return parsed.astimezone(PKT)


def regime_label(down_pct, median_pct) -> str:
    """Breadth regime — sirf report label, trade qaida nahi."""
    if down_pct is None or median_pct is None:
        return "data_nahi"
    up_pct = 100.0 - down_pct
    if down_pct >= 70 and median_pct <= -0.30:
        return "girti_market"
    if down_pct >= 60 or median_pct <= -0.15:
        return "kamzor"
    if up_pct >= 70 and median_pct >= 0.30:
        return "barhti_market"
    if up_pct >= 60 or median_pct >= 0.15:
        return "mazboot"
    return "mili_juli"


def compute_breadth(candles_by_symbol: dict, timeframe_minutes,
                    now: datetime | None = None) -> dict:
    """Band candles se breadth snapshot; andaza kabhi nahi.

    Har coin ki signal candle aakhri band candle hai (danger signal
    live mein wahi par banta hai; Claude CFO 2027-01-02 19:05 jaanch:
    pehle dusri aakhri candle li jati thi, is liye breadth ek candle
    peechay tha — sirf logging theek hui, entry qaida nahi badla),
    is liye snapshot mein entry ke baad ki harkat shamil nahi hoti.
    """
    at = (now or datetime.now(PKT)).astimezone(PKT)
    rows = []
    data_kam = 0
    for symbol, candles in sorted((candles_by_symbol or {}).items()):
        if not candles or len(candles) < 52:
            data_kam += 1
            continue
        idx = len(candles) - 1
        try:
            closes = [float(c["close"]) for c in candles[:idx + 1]]
            close = closes[-1]
            ret4 = (close / closes[-5] - 1.0) * 100.0
            ret24 = (close / closes[-25] - 1.0) * 100.0
            sma50 = sum(closes[-50:]) / 50.0
            prior_low20 = min(float(c["low"])
                              for c in candles[idx - 20:idx])
            low = float(candles[idx]["low"])
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            data_kam += 1
            continue
        if close <= 0:
            data_kam += 1
            continue
        open_ms = candles[idx].get("open_time_ms")
        rows.append({
            "symbol": symbol,
            "ret_4candle_pct": round(ret4, 4),
            "ret_24candle_pct": round(ret24, 4),
            "sma50_se_neechay": close < sma50,
            "nayi_low20": low < prior_low20,
            "signal_candle_open_ms": open_ms,
        })
    total = len(rows)
    if not total:
        return {
            "at_pkt": at.isoformat(),
            "timeframe_minutes": timeframe_minutes,
            "coins": 0, "data_kam_coins": data_kam,
            "regime": "data_nahi", "girti_market": False,
            "paper_only": True,
        }
    rets4 = [r["ret_4candle_pct"] for r in rows]
    rets24 = [r["ret_24candle_pct"] for r in rows]
    down = sum(1 for r in rets4 if r < 0)
    up = sum(1 for r in rets4 if r > 0)
    flat = total - down - up
    down_pct = round(down / total * 100, 1)
    up_pct = round(up / total * 100, 1)
    median4 = round(statistics.median(rets4), 4)
    btc = next((r for r in rows if r["symbol"] == "BTCUSDT"), None)
    weakest = min(rows, key=lambda r: r["ret_4candle_pct"])
    strongest = max(rows, key=lambda r: r["ret_4candle_pct"])
    regime = regime_label(down_pct, median4)
    signal_close_at = None
    ref_ms = (btc or rows[0]).get("signal_candle_open_ms")
    if ref_ms and timeframe_minutes:
        signal_close_at = datetime.fromtimestamp(
            (int(ref_ms) + int(timeframe_minutes) * 60_000) / 1000,
            tz=PKT).isoformat()
    return {
        "at_pkt": at.isoformat(),
        "timeframe_minutes": timeframe_minutes,
        "signal_candle_close_at_pkt": signal_close_at,
        "coins": total,
        "data_kam_coins": data_kam,
        "lookback_candles": 4,
        "neechay_coins": down,
        "oopar_coins": up,
        "barabar_coins": flat,
        "neechay_pct": down_pct,
        "oopar_pct": up_pct,
        "raw_ratio": f"{up}/{total} up · {down}/{total} down",
        "advancers_decliners_ratio": (
            round(up / down, 3) if down else None),
        "median_harkat_4candle_pct": median4,
        "ausat_harkat_4candle_pct": round(sum(rets4) / total, 4),
        "median_harkat_24candle_pct": round(
            statistics.median(rets24), 4),
        "dispersion_pct": (round(statistics.pstdev(rets4), 4)
                           if total > 1 else 0.0),
        "btc_harkat_4candle_pct": (
            btc["ret_4candle_pct"] if btc else None),
        "btc_harkat_24candle_pct": (
            btc["ret_24candle_pct"] if btc else None),
        "sma50_se_neechay_pct": round(
            sum(1 for r in rows if r["sma50_se_neechay"])
            / total * 100, 1),
        "nayi_low20_pct": round(
            sum(1 for r in rows if r["nayi_low20"]) / total * 100, 1),
        "sab_se_kamzor_coin": weakest["symbol"],
        "sab_se_kamzor_harkat_pct": weakest["ret_4candle_pct"],
        "sab_se_mazboot_coin": strongest["symbol"],
        "sab_se_mazboot_harkat_pct": strongest["ret_4candle_pct"],
        "regime": regime,
        "girti_market": regime == "girti_market",
        "paper_only": True,
    }


def breadth_raw_ratio(breadth: dict | None) -> str | None:
    """Exact raw ratio column, maslan "10/10 up · 0/10 down".

    Sirf stored counts se banta hai (extra API call nahi); count
    missing/na-mumkin ho to None — andaza kabhi nahi.
    """
    breadth = breadth or {}
    try:
        coins = int(breadth["coins"])
        up = int(breadth["oopar_coins"])
        down = int(breadth["neechay_coins"])
    except (KeyError, TypeError, ValueError):
        return None
    if coins <= 0 or up < 0 or down < 0 or up + down > coins:
        return None
    return f"{up}/{coins} up · {down}/{coins} down"


def breadth_alignment(direction, breadth: dict | None) -> dict:
    """Direction breadth ke saath hai ya khilaf — sirf tag.

    Mazboot hadd 70% hai: short ke khilaf 70%+ coins oopar,
    long ke khilaf 70%+ coins neechay. Darmiyan haalat ko
    counter nahi kaha jata, andaza nahi.
    """
    breadth = breadth or {}
    direction = str(direction or "").lower()
    up = breadth.get("oopar_pct")
    down = breadth.get("neechay_pct")
    try:
        up = float(up) if up is not None else None
        down = float(down) if down is not None else None
    except (TypeError, ValueError):
        up = down = None
    counter = False
    aligned = False
    if direction == "short" and up is not None:
        counter = up >= 70.0
        aligned = down is not None and down >= 70.0
    elif direction == "long" and down is not None:
        counter = down >= 70.0
        aligned = up is not None and up >= 70.0
    alignment = ("counter_breadth" if counter else
                 "breadth_ke_saath" if aligned else
                 "mili_juli_breadth" if up is not None
                 and down is not None else "breadth_data_nahi")
    return {
        "breadth_alignment": alignment,
        "counter_breadth": counter,
        "breadth_raw_ratio": breadth_raw_ratio(breadth),
        "counter_breadth_wajah": (
            f"{direction} entry, breadth oopar {up}% neechay "
            f"{down}% regime {breadth.get('regime')}"
            if counter else None),
    }


def _dedupe_key(kind, symbol, skill, opened_at, signal_close_at,
                entry) -> str:
    raw = "|".join(str(x) for x in (
        kind, symbol, skill, opened_at, signal_close_at, entry))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def build_event(kind: str, trade_or_found: dict, breadth: dict,
                now: datetime | None = None) -> dict | None:
    """Candidate/entry snapshot event; zaroori field na ho to None."""
    if not isinstance(trade_or_found, dict) or not breadth:
        return None
    symbol = trade_or_found.get("symbol")
    skill = trade_or_found.get("skill")
    if not symbol or not skill:
        return None
    at = (now or datetime.now(PKT)).astimezone(PKT)
    opened_at = trade_or_found.get("opened_at_pkt")
    entry = trade_or_found.get("entry",
                               trade_or_found.get("decision_price"))
    return {
        "dedupe_key": _dedupe_key(
            kind, symbol, skill, opened_at,
            breadth.get("signal_candle_close_at_pkt"), entry),
        "kind": kind,
        "at_pkt": at.isoformat(),
        "symbol": symbol,
        "skill": skill,
        "direction": trade_or_found.get("direction"),
        "timeframe_minutes": trade_or_found.get("timeframe_minutes"),
        "entry": entry,
        "opened_at_pkt": opened_at,
        "regime": breadth.get("regime"),
        "girti_market": bool(breadth.get("girti_market")),
        **breadth_alignment(
            trade_or_found.get("direction"), breadth),
        "breadth": breadth,
        "paper_only": True,
    }


def record_event(kind: str, trade_or_found: dict, breadth: dict,
                 now: datetime | None = None,
                 path: Path | None = None) -> dict | None:
    """Event darj karo. Duplicate/fail par khamoshi — scan nahi rukta."""
    if os.environ.get("PAPER_MARKET_BREADTH_OFF"):
        return None
    try:
        target = Path(path) if path else events_path()
        event = build_event(kind, trade_or_found, breadth, now=now)
        if event is None:
            return None
        existing = {row.get("dedupe_key")
                    for row in read_events(target)}
        if event["dedupe_key"] in existing:
            return None
        target.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(event, ensure_ascii=False) + "\n"
        fd = os.open(target, os.O_APPEND | os.O_CREAT | os.O_WRONLY,
                     0o644)
        try:
            os.write(fd, line.encode("utf-8"))
        finally:
            os.close(fd)
        return event
    except Exception:
        return None


def read_events(path: Path | None = None) -> list[dict]:
    target = Path(path) if path else events_path()
    events = []
    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except OSError:
        return events
    seen = set()
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict):
            continue
        key = row.get("dedupe_key")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        events.append(row)
    return events


def _outcome_stats(rows: list[dict]) -> dict:
    closed = len(rows)
    wins = [r for r in rows if r.get("outcome") == "win"]
    losses = [r for r in rows
              if r.get("outcome") in ("lose", "liquidation")]
    net = round(sum(float(r.get("pnl") or 0) for r in rows), 6)
    profit = sum(float(r["pnl"]) for r in rows
                 if float(r.get("pnl") or 0) > 0)
    loss = -sum(float(r["pnl"]) for r in rows
                if float(r.get("pnl") or 0) < 0)
    gross = round(sum(float(r.get("gross_pnl") or 0)
                      for r in rows), 6)
    costs = round(sum(float(r.get("costs") or 0) for r in rows), 6)
    return {
        "band": closed,
        "win": len(wins),
        "lose": len(losses),
        "win_ratio_pct": (round(len(wins) / closed * 100, 1)
                          if closed else None),
        "lose_ratio_pct": (round(len(losses) / closed * 100, 1)
                           if closed else None),
        "gross_pnl": gross,
        "costs": costs,
        "net_pnl": net,
        "expectancy": round(net / closed, 6) if closed else None,
        "profit_factor": round(profit / loss, 4) if loss else None,
        "sample_halat": ("data_nahi" if closed == 0 else
                         "kam_sample" if closed < 5 else
                         "ibtidai_sample"
                         if closed < MIN_EVIDENCE_SAMPLE
                         else "behtar_sample"),
    }


def _load_danger(root: Path | None = None) -> dict:
    base = Path(root) if root else REPO_ROOT
    try:
        data = json.loads(
            (base / "data" / "danger_skills.json").read_text(
                encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _counter_summary(candidates, entries, open_trade,
                     outcome_by_alignment) -> dict:
    """Counter banam breadth-ke-saath aggregated summary.

    Chhotay sample par gate faisla nahi — label saaf hai; expectancy
    farq tabhi jab dono taraf band trade hon, warna None.
    """
    def count_counter(items):
        return sum(1 for r in items if r.get("counter_breadth")
                   or breadth_alignment(
                       r.get("direction"), r.get("breadth") or {})
                   ["counter_breadth"])
    counter = outcome_by_alignment["counter_breadth"]
    aligned = outcome_by_alignment["breadth_ke_saath"]
    open_align = breadth_alignment(
        (open_trade or {}).get("direction"),
        (open_trade or {}).get("market_breadth") or {})
    return {
        "candidate_counter": count_counter(candidates),
        "entry_counter": count_counter(entries),
        "khuli_counter": bool(open_trade
                              and open_align["counter_breadth"]),
        "khuli_raw_ratio": (open_align["breadth_raw_ratio"]
                            if open_trade else None),
        "band_counter": counter,
        "band_breadth_ke_saath": aligned,
        "expectancy_farq_counter_minus_aligned": (
            round(counter["expectancy"] - aligned["expectancy"], 6)
            if counter["expectancy"] is not None
            and aligned["expectancy"] is not None else None),
        "sample_halat": counter["sample_halat"],
        "saboot_note": (
            "Counter-breadth band sample chhota hai; gate faisla "
            "is summary se nahi hoga jab tak band sample bara "
            f"(kam az kam {MIN_EVIDENCE_SAMPLE}) na ho."
            if counter["band"] < MIN_EVIDENCE_SAMPLE else
            "Band sample behtar hai, phir bhi qaida tabdeeli "
            "saboot + Chief hukm se hi hogi."),
    }


def build_diary(events: list[dict] | None = None,
                danger: dict | None = None,
                now: datetime | None = None,
                root: Path | None = None) -> dict:
    rows = read_events() if events is None else events
    ledger = _load_danger(root) if danger is None else danger
    at = (now or datetime.now(PKT)).astimezone(PKT)
    candidates = [r for r in rows if r.get("kind") == "candidate"]
    entries = [r for r in rows if r.get("kind") == "entry"]

    def regime_counts(items):
        return {regime: sum(1 for r in items
                            if r.get("regime") == regime)
                for regime in REGIMES}

    def skill_counts(items):
        out = {}
        for r in items:
            out[str(r.get("skill"))] = out.get(
                str(r.get("skill")), 0) + 1
        return dict(sorted(out.items()))

    # Band trade outcome join: entry event opened_at se milao.
    entry_by_open = {}
    for event in entries:
        opened = _parse(event.get("opened_at_pkt"))
        if opened:
            entry_by_open[(event.get("symbol"), event.get("skill"),
                           opened.isoformat())] = event
    joined = []
    band_ledger = []
    bina_snapshot_band = 0
    for trade in ledger.get("closed_trades") or []:
        if not isinstance(trade, dict):
            continue
        opened = _parse(trade.get("opened_at_pkt"))
        event = entry_by_open.get(
            (trade.get("symbol"), trade.get("skill"),
             opened.isoformat() if opened else None))
        breadth = (trade.get("market_breadth") or
                   (event or {}).get("breadth") or {})
        align = breadth_alignment(trade.get("direction"), breadth)
        band_ledger.append({
            "symbol": trade.get("symbol"),
            "skill": trade.get("skill"),
            "direction": trade.get("direction"),
            "opened_at_pkt": trade.get("opened_at_pkt"),
            "outcome": trade.get("outcome"),
            "breadth_alignment": align["breadth_alignment"],
            "counter_breadth": align["counter_breadth"],
            "breadth_raw_ratio": align["breadth_raw_ratio"],
            "gross_pnl": trade.get("gross_pnl"),
            "costs": trade.get("costs"),
            "net_pnl": trade.get("pnl"),
        })
        regime = breadth.get("regime")
        if not regime:
            bina_snapshot_band += 1
            continue
        joined.append({**trade, "_regime": regime,
                       "_breadth": breadth})
    outcome_by_regime = {
        regime: _outcome_stats(
            [t for t in joined if t["_regime"] == regime])
        for regime in REGIMES}
    outcome_by_skill = {}
    for skill in sorted({str(t.get("skill")) for t in joined}):
        outcome_by_skill[skill] = _outcome_stats(
            [t for t in joined if str(t.get("skill")) == skill])
    for trade in joined:
        trade["_alignment"] = breadth_alignment(
            trade.get("direction"),
            trade.get("_breadth") or {})["breadth_alignment"]
    outcome_by_alignment = {
        name: _outcome_stats(
            [t for t in joined if t["_alignment"] == name])
        for name in ("counter_breadth", "breadth_ke_saath",
                     "mili_juli_breadth", "breadth_data_nahi")}

    def alignment_counts(items):
        out = {}
        for r in items:
            name = (r.get("breadth_alignment") or breadth_alignment(
                r.get("direction"), r.get("breadth") or {})
                ["breadth_alignment"])
            out[name] = out.get(name, 0) + 1
        return dict(sorted(out.items()))
    open_trade = ledger.get("open_trade") or None
    girti = outcome_by_regime["girti_market"]
    return {
        "paper_only": True,
        "warning": "Sirf report hai, trade qaida nahi badalta. "
                   "Sirf farzi paisa.",
        "updated_at_pkt": at.isoformat(),
        "regime_tareef": (
            "girti_market: 70%+ coins neechay aur median 4-candle "
            "harkat -0.30% ya zyada neechay; kamzor: 60%+ neechay "
            "ya median -0.15% neechay; barhti/mazboot is ka ulta; "
            "warna mili_juli. Sirf label hai, qaida nahi."),
        "kul_candidate_snapshot": len(candidates),
        "kul_entry_snapshot": len(entries),
        "candidate_regime_wise": regime_counts(candidates),
        "entry_regime_wise": regime_counts(entries),
        "candidate_skill_wise": skill_counts(candidates),
        "entry_skill_wise": skill_counts(entries),
        "band_trade_outcome_regime_wise": outcome_by_regime,
        "band_trade_outcome_skill_wise": outcome_by_skill,
        "candidate_alignment_wise": alignment_counts(candidates),
        "entry_alignment_wise": alignment_counts(entries),
        "band_trade_outcome_alignment_wise": outcome_by_alignment,
        "counter_breadth_summary": _counter_summary(
            candidates, entries, open_trade, outcome_by_alignment),
        "band_trade_ledger": band_ledger,
        "snapshot_walay_band_trade": len(joined),
        "bina_snapshot_band_trade": bina_snapshot_band,
        "khuli_trade": (
            {"symbol": open_trade.get("symbol"),
             "skill": open_trade.get("skill"),
             "direction": open_trade.get("direction"),
             "opened_at_pkt": open_trade.get("opened_at_pkt"),
             "entry_snapshot_hai": bool(
                 open_trade.get("market_breadth")),
             **breadth_alignment(
                 open_trade.get("direction"),
                 open_trade.get("market_breadth") or {})}
            if open_trade else None),
        "saboot_halat": (
            "girti_market_saboot_ke_qareeb"
            if girti["band"] >= MIN_EVIDENCE_SAMPLE
            else "abhi_sample_kam_saboot_nahi"),
        "saboot_note": (
            f"Girti market mein skill kaam karti hai, ye dawa tab "
            f"jab girti_market regime mein kam az kam "
            f"{MIN_EVIDENCE_SAMPLE} band trade hon; is se pehle "
            "sirf ishara hai, qaida nahi badalna."),
        "aakhri_snapshot": rows[-10:][::-1],
        "kul_events": len(rows),
    }


def write_snapshot(now: datetime | None = None,
                   root: Path | None = None) -> dict:
    diary = build_diary(now=now, root=root)
    target = snapshot_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(diary, ensure_ascii=False, indent=1)
                       + "\n", encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass
    _prune_events(now=now)
    return diary


def _prune_events(now: datetime | None = None) -> None:
    target = events_path()
    try:
        rows = read_events(target)
        if not rows:
            return
        at = (now or datetime.now(PKT)).astimezone(PKT)
        cutoff = at - timedelta(days=RETENTION_DAYS)
        kept = [r for r in rows
                if (_parse(r.get("at_pkt")) or at) >= cutoff]
        if len(kept) == len(rows):
            return
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        tmp.write_text("".join(
            json.dumps(r, ensure_ascii=False) + "\n" for r in kept),
            encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass


def report_lines(diary: dict | None = None) -> list[str]:
    diary = diary or build_diary()
    lines = [
        "Danger market breadth diary (entry snapshot, sirf report, "
        "qaida nahi badalta):",
        f"  candidate snapshot {diary['kul_candidate_snapshot']} "
        f"entry snapshot {diary['kul_entry_snapshot']} "
        f"snapshot walay band {diary['snapshot_walay_band_trade']} "
        f"bina snapshot band {diary['bina_snapshot_band_trade']}",
    ]
    for regime in REGIMES:
        cand = diary["candidate_regime_wise"][regime]
        entry = diary["entry_regime_wise"][regime]
        outcome = diary["band_trade_outcome_regime_wise"][regime]
        if cand or entry or outcome["band"]:
            lines.append(
                f"  {regime}: candidate {cand} entry {entry} "
                f"band {outcome['band']} win {outcome['win']} "
                f"lose {outcome['lose']} net "
                f"{outcome['net_pnl']:+.4f} expectancy "
                f"{outcome['expectancy']} PF "
                f"{outcome['profit_factor']} "
                f"({outcome['sample_halat']})")
    lines.append(
        f"  alignment candidate "
        f"{diary.get('candidate_alignment_wise')} entry "
        f"{diary.get('entry_alignment_wise')} band outcome "
        f"{ {k: (v['band'], v['net_pnl']) for k, v in diary.get('band_trade_outcome_alignment_wise', {}).items()} }")
    cs = diary.get("counter_breadth_summary") or {}
    bc = cs.get("band_counter") or {}
    lines.append(
        f"  counter-breadth: candidate {cs.get('candidate_counter')} "
        f"entry {cs.get('entry_counter')} khuli "
        f"{cs.get('khuli_counter')} ({cs.get('khuli_raw_ratio')}) "
        f"band {bc.get('band')} win {bc.get('win')} "
        f"lose {bc.get('lose')} gross {bc.get('gross_pnl')} "
        f"costs {bc.get('costs')} net {bc.get('net_pnl')} "
        f"expectancy {bc.get('expectancy')} "
        f"({cs.get('sample_halat')})")
    khuli = diary.get("khuli_trade")
    if khuli:
        lines.append(
            f"  khuli {khuli['symbol']} {khuli['direction']} "
            f"{khuli['skill']} entry snapshot "
            f"{'hai' if khuli['entry_snapshot_hai'] else 'nahi'} "
            f"alignment {khuli.get('breadth_alignment')} "
            f"counter_breadth={khuli.get('counter_breadth')}")
    lines.append(f"  {diary['saboot_halat']}: {diary['saboot_note']}")
    return lines
