"""Khuli trade umar/target-faasa diary — sirf report.

Chief hukm 2027-01-01 17:20 PKT (17:01 hourly idea, sirf Bot wala;
ISP aur Business skip): har khuli farzi trade ki umar,
target/stop faasa aur kharch andaza har ghantay log ho.

Core: open-trade board ki khuli trades par har ghantay (PKT ghanta
bucket, dedupe) ek diary record — umar, live qeemat, stop/target
faasa % aur R, aur kharch andaza (entry+exit fee/slippage notional
par + funding umar ke hisaab prorated, config farzi assumption).

Enhancements:
1. Kharch breakdown: fee, slippage, funding alag; kul round-trip
   kharch, kharch R mein, breakeven harkat %.
2. Unrealized gross ke saath kharch baad net andaza (dawa nahi).
3. Target par band ho to net andaza, stop par band ho to net
   andaza — pehle se saaf.
4. Ghanta-war tareekh: pichlay 24 ghantay ke records, har trade
   ki harkat ka rujhan (pehle record se ab tak farq).
5. Umar label (nayi/darmiyan/purani/max-hold qareeb), data_gap par
   andaza nahi, dedupe/atomic snapshot; fail ho to scan nahi rukta.

Koi gate, entry, exit, sizing ya risk qaida nahi badalta. Sirf
farzi paisa; asal paisa/login/order ka koi rasta yahan nahi.
Kharch farzi assumption hai, asal exchange fee ka dawa nahi.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
# config farzi assumption: taker fee 0.05% + slippage 0.02% har taraf
# notional par, funding 0.01%/8h prorated (leverage_experiment config)
FEE_PCT = 0.05
SLIPPAGE_PCT = 0.02
FUNDING_PCT_PER_8H = 0.01


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_OPEN_DIARY_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "open-trade-diary.json"


def events_path() -> Path:
    override = os.environ.get("PAPER_OPEN_DIARY_EVENTS")
    if override:
        return Path(override)
    return REPO_ROOT / "data" / "open_trade_diary_events.jsonl"


def _round(value, digits=6):
    return None if value is None else round(value, digits)


def cost_estimate(margin, leverage, age_minutes) -> dict | None:
    """Round-trip kharch andaza notional par; margin na ho to None."""
    if not margin:
        return None
    notional = margin * (leverage or 1.0)
    fee = notional * FEE_PCT / 100 * 2
    slippage = notional * SLIPPAGE_PCT / 100 * 2
    funding = notional * FUNDING_PCT_PER_8H / 100 * (age_minutes / 480)
    kul = fee + slippage + funding
    return {
        "notional_farzi": _round(notional, 4),
        "fee_andaza": _round(fee),
        "slippage_andaza": _round(slippage),
        "funding_andaza": _round(funding),
        "kul_kharch_andaza": _round(kul),
        "breakeven_harkat_pct": _round(kul / notional * 100, 4),
    }


def _umar_label(row) -> str:
    bacha = row.get("bacha_minutes")
    if bacha is not None and bacha <= 60:
        return "max_hold_qareeb"
    ghantay = row.get("umar_ghantay") or 0
    if ghantay < 1:
        return "nayi"
    if ghantay < 24:
        return "darmiyan"
    return "purani"


def enrich_row(row: dict) -> dict:
    item = dict(row)
    cost = cost_estimate(row.get("margin"), row.get("leverage"),
                         row.get("umar_minutes") or 0)
    item["kharch"] = cost
    gross = row.get("unrealized_gross_pnl_farzi")
    risk_dist_pct = row.get("risk_faasla_pct")
    if cost and gross is not None:
        item["unrealized_net_andaza"] = _round(
            gross - cost["kul_kharch_andaza"])
    else:
        item["unrealized_net_andaza"] = None
    if cost and risk_dist_pct and row.get("margin"):
        risk_usdt = (row["margin"] * (row.get("leverage") or 1.0)
                     * risk_dist_pct / 100)
        item["kharch_r_mein"] = (_round(cost["kul_kharch_andaza"]
                                        / risk_usdt, 4)
                                 if risk_usdt else None)
    else:
        item["kharch_r_mein"] = None
    # target/stop par band honay ka net andaza (gross - kharch)
    for label, faasa_r in (("target", row.get("target_se_faasla_r")),
                           ("stop", row.get("stop_se_faasla_r"))):
        key = f"{label}_par_net_andaza"
        if (cost and gross is not None and faasa_r is not None
                and row.get("unrealized_r") is not None
                and row.get("margin") and risk_dist_pct):
            risk_usdt = (row["margin"] * (row.get("leverage") or 1.0)
                         * risk_dist_pct / 100)
            delta_r = faasa_r if label == "target" else -faasa_r
            item[key] = _round(gross + delta_r * risk_usdt
                               - cost["kul_kharch_andaza"])
        else:
            item[key] = None
    item["umar_label"] = _umar_label(row)
    return item


def _hour_bucket(now: datetime) -> str:
    return now.astimezone(PKT).strftime("%Y-%m-%dT%H:00+05:00")


def _load_events(path: Path) -> tuple[list[dict], int]:
    rows, kharab = [], 0
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows, kharab
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            kharab += 1
            continue
        if isinstance(row, dict) and row.get("ghanta_pkt"):
            rows.append(row)
        else:
            kharab += 1
    return rows, kharab


def build_diary(board: dict | None = None,
                now: datetime | None = None,
                root: Path | None = None, fetcher=None,
                events: Path | None = None,
                record: bool = True) -> dict:
    at = (now or datetime.now(PKT)).astimezone(PKT)
    if board is None:
        from .open_trade_board import build_board
        board = build_board(now=at, root=root, fetcher=fetcher)
    rows = [enrich_row(r) for r in board.get("khuli_trades") or []]
    bucket = _hour_bucket(at)
    event_file = Path(events) if events else events_path()
    history, kharab = _load_events(event_file)
    naya_record = 0
    if record and rows:
        seen = {(e.get("ghanta_pkt"), e.get("source"),
                 e.get("symbol"), e.get("opened_at_pkt"))
                for e in history}
        new_rows = []
        for row in rows:
            key = (bucket, row["source"], row["symbol"],
                   row["opened_at_pkt"])
            if key in seen:
                continue
            new_rows.append({
                "ghanta_pkt": bucket,
                "recorded_at_pkt": at.isoformat(),
                "source": row["source"], "symbol": row["symbol"],
                "direction": row["direction"],
                "timeframe_minutes": row.get("timeframe_minutes"),
                "opened_at_pkt": row["opened_at_pkt"],
                "umar_ghantay": row.get("umar_ghantay"),
                "live_price": row.get("live_price"),
                "harkat_pct": row.get("harkat_pct"),
                "unrealized_r": row.get("unrealized_r"),
                "stop_se_faasla_pct": row.get("stop_se_faasla_pct"),
                "target_se_faasla_pct": row.get("target_se_faasla_pct"),
                "kul_kharch_andaza": (row["kharch"] or {}).get(
                    "kul_kharch_andaza"),
                "unrealized_net_andaza": row.get(
                    "unrealized_net_andaza"),
                "khatra_label": row.get("khatra_label"),
                "paper_only": True,
            })
        if new_rows:
            try:
                event_file.parent.mkdir(parents=True, exist_ok=True)
                with event_file.open("a", encoding="utf-8") as fh:
                    for entry in new_rows:
                        fh.write(json.dumps(entry, ensure_ascii=False)
                                 + "\n")
                history.extend(new_rows)
                naya_record = len(new_rows)
            except OSError:
                pass
    cutoff = (at - timedelta(hours=24)).isoformat()
    last24 = [e for e in history if e["ghanta_pkt"] >= cutoff]
    # har khuli trade ka rujhan: pehla record vs ab
    for row in rows:
        apne = [e for e in history
                if e.get("symbol") == row["symbol"]
                and e.get("opened_at_pkt") == row["opened_at_pkt"]
                and e.get("harkat_pct") is not None]
        if apne and row.get("harkat_pct") is not None:
            row["diary_record_ginti"] = len(apne)
            row["pehle_record_se_harkat_fark_pct"] = _round(
                row["harkat_pct"] - apne[0]["harkat_pct"], 4)
        else:
            row["diary_record_ginti"] = len(apne)
            row["pehle_record_se_harkat_fark_pct"] = None
    live = [r for r in rows if r.get("live_halat") == "live"]
    return {
        "paper_only": True,
        "warning": ("Sirf report hai, qaida nahi badalta. Sirf farzi "
                    "paisa. Kharch andaza farzi assumption hai "
                    "(fee 0.05% + slippage 0.02% har taraf notional "
                    "par, funding 0.01%/8h prorated), asal exchange "
                    "fee ka dawa nahi; net andaza hai, pakka nahi."),
        "updated_at_pkt": at.isoformat(),
        "ghanta_pkt": bucket,
        "kul_khuli": len(rows),
        "live_qeemat_wali": len(live),
        "data_gap_wali": len(rows) - len(live),
        "is_ghantay_naya_record": naya_record,
        "pichlay_24_ghantay_record": len(last24),
        "kul_record": len(history),
        "kharab_record": kharab,
        "kul_kharch_andaza": _round(sum(
            (r["kharch"] or {}).get("kul_kharch_andaza") or 0
            for r in rows)),
        "kul_unrealized_net_andaza": _round(sum(
            r["unrealized_net_andaza"] or 0 for r in live)),
        "khuli_trades": rows,
        "ghanta_war_tareekh_24h": last24[-48:],
        "data_quality": board.get("data_quality"),
    }


def write_snapshot(now: datetime | None = None,
                   root: Path | None = None, fetcher=None,
                   target: Path | None = None,
                   events: Path | None = None) -> dict:
    diary = build_diary(now=now, root=root, fetcher=fetcher,
                        events=events)
    dest = Path(target) if target else snapshot_path()
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(diary, ensure_ascii=False, indent=1)
                       + "\n", encoding="utf-8")
        os.replace(tmp, dest)
    except OSError:
        pass
    return diary


def _fmt(value, suffix=""):
    return "—" if value is None else f"{value}{suffix}"


def trade_line(row: dict) -> str:
    umar = (f"{row['umar_ghantay']} ghantay"
            if (row.get("umar_ghantay") or 0) >= 1
            else f"{row.get('umar_minutes')} minute")
    cost = row.get("kharch") or {}
    kharch = (f"kharch andaza {cost['kul_kharch_andaza']:.4f} "
              f"(fee {cost['fee_andaza']:.4f} slippage "
              f"{cost['slippage_andaza']:.4f} funding "
              f"{cost['funding_andaza']:.4f}, breakeven harkat "
              f"{cost['breakeven_harkat_pct']}%)"
              if cost else "kharch andaza — (margin record nahi)")
    if row.get("live_halat") != "live":
        return (f"{row['symbol']} {row['direction']} "
                f"{_fmt(row.get('timeframe_minutes'))}m "
                f"({row['source']}) umar {umar} ({row['umar_label']}), "
                f"entry {row['entry']}, live data_gap (andaza nahi), "
                f"stop {_fmt(row.get('stop'))} target "
                f"{_fmt(row.get('target'))}, {kharch}")
    net = row.get("unrealized_net_andaza")
    return (f"{row['symbol']} {row['direction']} "
            f"{_fmt(row.get('timeframe_minutes'))}m ({row['source']}) "
            f"umar {umar} ({row['umar_label']}), entry {row['entry']} "
            f"live {row['live_price']} harkat "
            f"{row['harkat_pct']:+.4f}% unrealized "
            f"{_fmt(row.get('unrealized_r'))}R, stop se "
            f"{_fmt(row.get('stop_se_faasla_pct'))}% "
            f"({_fmt(row.get('stop_se_faasla_r'))}R) door, target se "
            f"{_fmt(row.get('target_se_faasla_pct'))}% "
            f"({_fmt(row.get('target_se_faasla_r'))}R) door, "
            f"{kharch}, net andaza "
            f"{'—' if net is None else format(net, '+.4f')}, "
            f"target par net andaza "
            f"{_fmt(row.get('target_par_net_andaza'))}, stop par net "
            f"andaza {_fmt(row.get('stop_par_net_andaza'))}, "
            f"{row.get('khatra_label')}")


def report_lines(diary: dict) -> list[str]:
    lines = [
        "Khuli trade umar/target-faasa diary (sirf report, "
        "qaida nahi badalta):",
        f"  ghanta {diary['ghanta_pkt']} kul khuli "
        f"{diary['kul_khuli']} live {diary['live_qeemat_wali']} "
        f"data_gap {diary['data_gap_wali']} is ghantay naya record "
        f"{diary['is_ghantay_naya_record']} pichlay 24 ghantay "
        f"record {diary['pichlay_24_ghantay_record']} kul kharch "
        f"andaza {diary['kul_kharch_andaza']:.4f} kul net andaza "
        f"{diary['kul_unrealized_net_andaza']:+.4f}",
    ]
    if not diary["khuli_trades"]:
        lines.append("  khuli trade koi nahi")
    lines.extend(f"  {trade_line(r)}" for r in diary["khuli_trades"])
    lines.append("  " + diary["warning"])
    return lines
