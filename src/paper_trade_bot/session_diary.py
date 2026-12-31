"""Session/time-of-day diary — sirf report, trade qaida nahi.

Chief hukm 2026-12-31 22:40 PKT (22:01 hourly idea): har band
trade ka waqt alag ginti mein rakho taake saboot mile ke nuqsan
kisi khaas waqt/session mein zyada hai ya nahi.

Core: tamam asal paper/shadow ledgers ke band trades entry waqt
PKT ke chaar 6-ghantay session mein ginay jatay hain:
raat 00-06, subha 06-12, din 12-18, shaam 18-24. Har session
band/win/lose, net/gross/costs, expectancy aur win ratio.

Daily-target aur $1000 portfolio mirror records hain (wahi trade
cohort/danger ledger mein pehle se hai), is liye kul ginti mein
dobara nahi ginay jatay; un ki tadaad alag data-quality satar
mein dikhayi jati hai. 50x/100x/wallet alag farzi ticket/sleeve
records hain aur purani kul ginti ki tarah alag ginay jatay hain.

Enhancements:
1. Entry session ke saath exit session bhi alag.
2. 24 ghantay aur hafta ke din wise ginti.
3. Source, timeframe aur direction wise breakdown.
4. Profit factor, ausat jeet/haar, costs aur kul nuqsan ka hissa.
5. Sample/evidence label, mirror-duplicate aur kharab record
   ginti, atomic dashboard snapshot; fail ho to scan nahi rukta.

Koi gate, volume, 120-second hadd, entry, exit, sizing ya risk
qaida nahi badalta. Sirf farzi paisa; asal paisa/login/order ka
koi rasta yahan nahi.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
SESSIONS = (
    ("raat_00-06", "Raat 00-06 PKT"),
    ("subha_06-12", "Subha 06-12 PKT"),
    ("din_12-18", "Din 12-18 PKT"),
    ("shaam_18-24", "Shaam 18-24 PKT"),
)
WEEKDAYS = ("peer", "mangal", "budh", "jumerat", "juma", "hafta", "itwar")
MIN_EVIDENCE_SAMPLE = 20


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_SESSION_DIARY_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "session-diary.json"


def _parse(value) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        seconds = float(value) / 1000.0 if float(value) > 1e11 else float(value)
        try:
            parsed = datetime.fromtimestamp(seconds, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    elif value:
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=PKT)
    return parsed.astimezone(PKT)


def session_key(value) -> str | None:
    parsed = _parse(value)
    if parsed is None:
        return None
    return SESSIONS[parsed.hour // 6][0]


def _number(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _direction(trade: dict) -> str:
    direction = trade.get("direction")
    if not direction and isinstance(trade.get("signal"), dict):
        direction = trade["signal"].get("direction")
    direction = str(direction or "long").lower()
    return direction if direction in ("long", "short") else "long"


def _timeframe(trade: dict, fallback=None):
    value = trade.get("timeframe_minutes", fallback)
    if value is None and isinstance(trade.get("signal"), dict):
        value = trade["signal"].get("timeframe_minutes")
    return value


def _costs(trade: dict) -> float:
    raw_costs = trade.get("costs")
    if isinstance(raw_costs, dict):
        costs = _number(raw_costs.get("total_cost"))
        if costs is not None:
            return costs
    costs = _number(raw_costs)
    if costs is not None:
        return costs
    entry_fee = _number(trade.get("entry_fee"), 0.0) or 0.0
    exit_fee = _number(trade.get("exit_fee"), 0.0) or 0.0
    return entry_fee + exit_fee


def normalize_trade(trade: dict, source: str, timeframe=None) -> dict | None:
    """Ledger trade ko diary record banao; waqt/pnl na ho to None."""
    if not isinstance(trade, dict):
        return None
    pnl = _number(trade.get("pnl"))
    opened = _parse(trade.get("opened_at") or trade.get("opened_at_pkt")
                    or trade.get("entry_price_at_pkt"))
    if pnl is None or opened is None:
        return None
    exited = _parse(trade.get("exit_at") or trade.get("closed_at"))
    outcome = str(trade.get("outcome") or "").lower()
    if outcome not in ("win", "lose", "breakeven", "liquidation"):
        outcome = "win" if pnl > 0 else "lose" if pnl < 0 else "breakeven"
    costs = round(_costs(trade), 6)
    gross = _number(trade.get("gross_pnl"))
    if gross is None:
        gross = _number(trade.get("gross_pnl_before_costs"))
    if gross is None:
        gross = pnl + costs
    return {
        "source": source,
        "symbol": str(trade.get("symbol") or "maloom_nahi"),
        "direction": _direction(trade),
        "timeframe_minutes": _timeframe(trade, timeframe),
        "opened_at_pkt": opened.isoformat(),
        "exit_at_pkt": exited.isoformat() if exited else None,
        "entry_session": session_key(opened),
        "exit_session": session_key(exited) if exited else None,
        "entry_hour_pkt": opened.hour,
        "entry_weekday": WEEKDAYS[opened.weekday()],
        "outcome": outcome,
        "pnl": round(pnl, 6),
        "gross_pnl": round(gross, 6),
        "costs": costs,
        "exit_reason": trade.get("exit_reason"),
        "margin": _number(trade.get("margin") or trade.get("risk_amount")),
        "margin_return_pct": (
            round(pnl / _number(trade.get("margin")
                                or trade.get("risk_amount")) * 100, 4)
            if _number(trade.get("margin")
                       or trade.get("risk_amount")) else None),
        "paper_only": True,
    }


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def collect_trades(root: Path | None = None) -> tuple[list[dict], dict]:
    """Asal ledgers se band trades; mirror duplicate kul mein nahi."""
    base = Path(root) if root else REPO_ROOT
    data = base / "data"
    rows: list[dict] = []
    quality = {"kharab_record": 0, "mirror_duplicate_chhoray": 0,
               "source_files": {}}

    def add(trades, source, timeframe=None):
        accepted = 0
        for trade in trades or []:
            row = normalize_trade(trade, source, timeframe)
            if row is None:
                quality["kharab_record"] += 1
            else:
                rows.append(row)
                accepted += 1
        quality["source_files"][source] = accepted

    challenge = _read_json(data / "challenge_10_to_100.json")
    add(challenge.get("closed_trades"), "challenge_10_to_100", 60)

    leverage = _read_json(data / "leverage_experiment.json")
    for sleeve, ledger in (leverage.get("sleeves") or {}).items():
        if isinstance(ledger, dict):
            add(ledger.get("closed_trades"), f"leverage_{sleeve}", 5)

    wallet = _read_json(data / "wallet_20.json")
    add(wallet.get("closed_trades"), "wallet_20", 5)

    cohorts = _read_json(data / "cohorts.json")
    for label, ledger in (cohorts.get("cohorts") or {}).items():
        if isinstance(ledger, dict):
            minutes = {"15m": 15, "30m": 30, "60m": 60}.get(label)
            add(ledger.get("closed_trades"), f"cohort_{label}", minutes)

    danger = _read_json(data / "danger_skills.json")
    add(danger.get("closed_trades"), "danger_skills")

    sympathy = _read_json(data / "sympathy.json")
    add(sympathy.get("closed_trades"), "sympathy")

    live = _read_json(data / "ledger.json")
    add(live.get("closed_trades"), "live_spot")

    paper = _read_json(data / "paper_1000_to_10000.json")
    add(paper.get("closed_trades"), "paper_1000_to_10000")

    daily = _read_json(data / "daily_target.json")
    for day in (daily.get("days") or {}).values():
        if isinstance(day, dict):
            quality["mirror_duplicate_chhoray"] += len(
                day.get("closed_trades") or [])
    portfolio = _read_json(base / "docs" / "library" / "portfolio.json")
    quality["mirror_duplicate_chhoray"] += len(
        portfolio.get("closed_trades") or [])

    rows.sort(key=lambda row: row["opened_at_pkt"])
    return rows, quality


def _stats(rows: list[dict], kul_band: int = 0,
           kul_nuqsan: float = 0.0) -> dict:
    closed = len(rows)
    wins = [row for row in rows if row["outcome"] == "win"]
    losses = [row for row in rows
              if row["outcome"] in ("lose", "liquidation")]
    breakeven = [row for row in rows if row["outcome"] == "breakeven"]
    liquidations = [row for row in rows if row["outcome"] == "liquidation"]
    net = round(sum(row["pnl"] for row in rows), 6)
    gross = round(sum(row["gross_pnl"] for row in rows), 6)
    costs = round(sum(row["costs"] for row in rows), 6)
    profit = sum(row["pnl"] for row in rows if row["pnl"] > 0)
    loss = -sum(row["pnl"] for row in rows if row["pnl"] < 0)
    return {
        "band": closed,
        "win": len(wins),
        "lose": len(losses),
        "breakeven": len(breakeven),
        "liquidation": len(liquidations),
        "win_ratio_pct": round(len(wins) / closed * 100, 1) if closed else None,
        "net_pnl": net,
        "gross_pnl": gross,
        "costs": costs,
        "expectancy": round(net / closed, 6) if closed else None,
        "ausat_jeet": round(profit / len(wins), 6) if wins else None,
        "ausat_haar": round(-loss / len(losses), 6) if losses else None,
        "profit_factor": round(profit / loss, 4) if loss else None,
        "kul_band_ka_hissa_pct": (round(closed / kul_band * 100, 1)
                                  if kul_band else None),
        "kul_nuqsan_ka_hissa_pct": (round(loss / kul_nuqsan * 100, 1)
                                    if kul_nuqsan else None),
        "sab_se_bari_haar": (round(min(row["pnl"] for row in rows), 6)
                             if rows else None),
        "ausat_margin_return_pct": (
            round(sum(row["margin_return_pct"] for row in rows
                      if row.get("margin_return_pct") is not None)
                  / sum(1 for row in rows
                        if row.get("margin_return_pct") is not None), 4)
            if any(row.get("margin_return_pct") is not None
                   for row in rows) else None),
        "sample_halat": ("data_nahi" if closed == 0 else
                         "kam_sample" if closed < 5 else
                         "ibtidai_sample" if closed < MIN_EVIDENCE_SAMPLE
                         else "behtar_sample"),
    }


def _group(rows: list[dict], field: str, order=None) -> dict:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[str(row.get(field) if row.get(field) is not None
                   else "maloom_nahi")].append(row)
    kul_nuqsan = -sum(row["pnl"] for row in rows if row["pnl"] < 0)
    keys = list(order) if order else sorted(groups)
    for key in sorted(groups):
        if key not in keys:
            keys.append(key)
    return {key: _stats(groups.get(key, []), len(rows), kul_nuqsan)
            for key in keys}


def build_diary(rows: list[dict] | None = None, quality: dict | None = None,
                now: datetime | None = None,
                root: Path | None = None) -> dict:
    if rows is None:
        rows, collected_quality = collect_trades(root)
        quality = quality or collected_quality
    at = (now or datetime.now(PKT)).astimezone(PKT)
    entry_sessions = _group(rows, "entry_session",
                            [key for key, _ in SESSIONS])
    labels = dict(SESSIONS)
    for key, stats in entry_sessions.items():
        stats["label"] = labels.get(key, key)
    exit_rows = [row for row in rows if row.get("exit_session")]
    kul = _stats(rows, len(rows),
                 -sum(row["pnl"] for row in rows if row["pnl"] < 0))
    ranked = sorted(
        ((key, stats) for key, stats in entry_sessions.items()
         if stats["band"]),
        key=lambda item: item[1]["expectancy"])
    worst = ranked[0] if ranked else (None, None)
    best = ranked[-1] if ranked else (None, None)
    comparison_ready = all(
        stats["band"] >= MIN_EVIDENCE_SAMPLE
        for stats in entry_sessions.values())
    evidence_ready = bool(worst[1] and comparison_ready)
    return {
        "paper_only": True,
        "warning": "Sirf report hai, trade qaida nahi badalta. "
                   "Sirf farzi paisa.",
        "updated_at_pkt": at.isoformat(),
        "session_tareef": [
            {"key": key, "label": label,
             "entry_waqt_pkt": label.split(" ", 1)[1]} for key, label in SESSIONS
        ],
        "kul": kul,
        "entry_session_wise": entry_sessions,
        "exit_session_wise": _group(
            exit_rows, "exit_session", [key for key, _ in SESSIONS]),
        "ghanta_wise_entry": _group(
            rows, "entry_hour_pkt", [str(hour) for hour in range(24)]),
        "hafta_din_wise_entry": _group(rows, "entry_weekday", WEEKDAYS),
        "source_wise": _group(rows, "source"),
        "timeframe_wise": _group(rows, "timeframe_minutes"),
        "direction_wise": _group(rows, "direction", ("long", "short")),
        "sab_se_zyada_nuqsan_session": (
            {"key": worst[0], "label": labels.get(worst[0]),
             **worst[1]} if worst[1] else None),
        "sab_se_behtar_session": (
            {"key": best[0], "label": labels.get(best[0]),
             **best[1]} if best[1] else None),
        "saboot_halat": (
            "khaas_waqt_saboot_ke_qareeb" if evidence_ready
            else "abhi_sample_kam_saboot_nahi"),
        "saboot_note": (
            f"Khaas waqt ka dawa tab jab har session mein kam az kam "
            f"{MIN_EVIDENCE_SAMPLE} band trade hon aur source/ticket "
            "size ka farq bhi parkha jaye; is se pehle sirf ishara "
            "hai, qaida nahi badalna."),
        "source_session_wise": {
            source: _group(
                [row for row in rows if row["source"] == source],
                "entry_session", [key for key, _ in SESSIONS])
            for source in sorted({row["source"] for row in rows})},
        "data_quality": quality or {
            "kharab_record": 0, "mirror_duplicate_chhoray": 0,
            "source_files": {}},
        "aakhri_band_trade": rows[-10:][::-1],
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
    return diary


def report_lines(diary: dict | None = None) -> list[str]:
    diary = diary or build_diary()
    kul = diary["kul"]
    lines = [
        "Session/time-of-day diary (entry waqt PKT, sirf report, "
        "qaida nahi badalta):",
        f"  kul band {kul['band']} win {kul['win']} lose {kul['lose']} "
        f"net {kul['net_pnl']:+.4f} expectancy {kul['expectancy']} "
        f"costs {kul['costs']:.4f}",
    ]
    for key, _label in SESSIONS:
        stats = diary["entry_session_wise"][key]
        lines.append(
            f"  {stats['label']}: band {stats['band']} win {stats['win']} "
            f"lose {stats['lose']} win% {stats['win_ratio_pct']} "
            f"net {stats['net_pnl']:+.4f} expectancy "
            f"{stats['expectancy']} PF {stats['profit_factor']} "
            f"nuqsan hissa {stats['kul_nuqsan_ka_hissa_pct']}% "
            f"({stats['sample_halat']})")
    worst = diary["sab_se_zyada_nuqsan_session"]
    if worst:
        lines.append(
            f"  sab se zyada nuqsan ishara: {worst['label']} "
            f"expectancy {worst['expectancy']} band {worst['band']}; "
            f"{diary['saboot_halat']}")
    quality = diary["data_quality"]
    lines.append(
        f"  mirror duplicate chhoray {quality['mirror_duplicate_chhoray']} "
        f"kharab record {quality['kharab_record']}")
    return lines
