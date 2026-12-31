"""Exit-reason audit pack — sirf report, trade qaida nahi.

Chief hukm 2027-01-01 00:31 PKT (00:01 hourly idea): band trade
natija stop/target/time-exit hisaab se alag net dikhao.

Core: tamam asal paper/shadow ledgers ke band trades exit wajah
category (stop, target, time_exit, liquidation, partial/trailing,
data_gap, deegar) wise band/win/lose aur net/gross/costs.
Daily-target aur $1000 portfolio mirror duplicate kul mein nahi.

Enhancements:
1. Asal raw exit_reason satrein bhi alag, taake naam ka farq
   (stop vs stop-loss, time_stop vs time-stop) chhupa na rahe.
2. Har category source/timeframe/direction/session wise breakdown.
3. Hold duration ausat/median/kam/zyada minute har category.
4. Expectancy, profit factor, win %, ausat jeet/haar, kul band
   aur kul nuqsan ka hissa.
5. Sample/evidence label, mirror/kharab record ginti, atomic
   dashboard snapshot; fail ho to scan kabhi nahi rukta.

Koi gate, volume, 120-second hadd, entry, exit, sizing ya risk
qaida nahi badalta. Sirf farzi paisa; asal paisa/login/order ka
koi rasta yahan nahi.
"""
from __future__ import annotations

import json
import os
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .session_diary import _group, _stats, collect_trades

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
CATEGORIES = (
    ("stop", "Stop"),
    ("target", "Target"),
    ("time_exit", "Time exit"),
    ("liquidation", "Liquidation"),
    ("partial_trailing", "Partial/trailing"),
    ("data_gap", "Data gap"),
    ("deegar", "Deegar/maloom nahi"),
)
MIN_EVIDENCE_SAMPLE = 20


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_EXIT_REASON_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "exit-reason-audit.json"


def exit_category(reason, outcome=None) -> str:
    text = str(reason or "").strip().lower().replace("_", "-")
    if "liquidat" in text or str(outcome or "").lower() == "liquidation":
        return "liquidation"
    if "data-gap" in text or "data gap" in text:
        return "data_gap"
    if "partial" in text or "trailing" in text or "runner" in text:
        return "partial_trailing"
    if "time" in text and ("stop" in text or "exit" in text
                           or "horizon" in text or "max-hold" in text):
        return "time_exit"
    if "target" in text or "take-profit" in text or text == "tp":
        return "target"
    if "stop" in text:
        return "stop"
    return "deegar"


def _parse(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=PKT)
    return parsed


def _hold_minutes(row: dict):
    opened, exited = _parse(row.get("opened_at_pkt")), _parse(
        row.get("exit_at_pkt"))
    if opened is None or exited is None or exited < opened:
        return None
    return round((exited - opened).total_seconds() / 60, 2)


def _enrich(rows: list[dict]) -> list[dict]:
    enriched = []
    for row in rows:
        item = dict(row)
        item["exit_category"] = exit_category(
            row.get("exit_reason"), row.get("outcome"))
        item["exit_reason_raw"] = str(row.get("exit_reason")
                                      or "maloom_nahi")
        item["hold_minutes"] = _hold_minutes(row)
        enriched.append(item)
    return enriched


def _category_stats(rows: list[dict], kul_band: int,
                    kul_nuqsan: float) -> dict:
    stats = _stats(rows, kul_band, kul_nuqsan)
    holds = [row["hold_minutes"] for row in rows
             if row.get("hold_minutes") is not None]
    stats.update({
        "raw_wajah_wise": dict(Counter(
            row["exit_reason_raw"] for row in rows).most_common()),
        "source_wise": dict(Counter(
            row["source"] for row in rows).most_common()),
        "timeframe_wise": dict(Counter(
            str(row["timeframe_minutes"]) for row in rows).most_common()),
        "direction_wise": dict(Counter(
            row["direction"] for row in rows).most_common()),
        "entry_session_wise": dict(Counter(
            row["entry_session"] for row in rows).most_common()),
        "coin_top": [{"symbol": symbol, "band": count}
                     for symbol, count in Counter(
                         row["symbol"] for row in rows).most_common(5)],
        "hold_record": len(holds),
        "ausat_hold_minutes": (round(sum(holds) / len(holds), 2)
                               if holds else None),
        "median_hold_minutes": (round(statistics.median(holds), 2)
                                if holds else None),
        "kam_hold_minutes": min(holds) if holds else None,
        "zyada_hold_minutes": max(holds) if holds else None,
    })
    return stats


def build_audit(rows: list[dict] | None = None,
                quality: dict | None = None,
                now: datetime | None = None,
                root: Path | None = None) -> dict:
    if rows is None:
        rows, collected_quality = collect_trades(root)
        quality = quality or collected_quality
    rows = _enrich(rows)
    at = (now or datetime.now(PKT)).astimezone(PKT)
    kul_nuqsan = -sum(row["pnl"] for row in rows if row["pnl"] < 0)
    by_category: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_category[row["exit_category"]].append(row)
    labels = dict(CATEGORIES)
    category_wise = {}
    for key, label in CATEGORIES:
        stats = _category_stats(by_category.get(key, []), len(rows),
                                kul_nuqsan)
        stats["label"] = label
        category_wise[key] = stats
    raw_wise = _group(rows, "exit_reason_raw")
    ranked = sorted(
        ((key, stats) for key, stats in category_wise.items()
         if stats["band"]),
        key=lambda item: item[1]["net_pnl"])
    worst = ranked[0] if ranked else (None, None)
    best = ranked[-1] if ranked else (None, None)
    main_ready = all(category_wise[key]["band"] >= MIN_EVIDENCE_SAMPLE
                     for key in ("stop", "target", "time_exit"))
    return {
        "paper_only": True,
        "warning": "Sirf report hai, exit/trade qaida nahi badalta. "
                   "Sirf farzi paisa.",
        "updated_at_pkt": at.isoformat(),
        "category_tareef": [{"key": key, "label": label}
                            for key, label in CATEGORIES],
        "kul": _stats(rows, len(rows), kul_nuqsan),
        "exit_category_wise": category_wise,
        "raw_exit_reason_wise": raw_wise,
        "source_category_wise": {
            source: _group([row for row in rows
                            if row["source"] == source],
                           "exit_category", [k for k, _ in CATEGORIES])
            for source in sorted({row["source"] for row in rows})},
        "timeframe_category_wise": {
            str(minutes): _group(
                [row for row in rows
                 if str(row["timeframe_minutes"]) == str(minutes)],
                "exit_category", [k for k, _ in CATEGORIES])
            for minutes in sorted({row["timeframe_minutes"]
                                   for row in rows},
                                  key=lambda value: str(value))},
        "sab_se_zyada_nuqsan_category": (
            {"key": worst[0], "label": labels.get(worst[0]), **worst[1]}
            if worst[1] else None),
        "sab_se_behtar_category": (
            {"key": best[0], "label": labels.get(best[0]), **best[1]}
            if best[1] else None),
        "saboot_halat": ("exit_wajah_saboot_ke_qareeb" if main_ready
                         else "abhi_sample_kam_saboot_nahi"),
        "saboot_note": (
            f"Exit wajah par dawa tab jab stop, target aur time_exit "
            f"har ek mein kam az kam {MIN_EVIDENCE_SAMPLE} band trade "
            "hon aur source/ticket size ka farq parkha jaye; is se "
            "pehle sirf ishara hai, qaida nahi badalna."),
        "data_quality": quality or {
            "kharab_record": 0, "mirror_duplicate_chhoray": 0,
            "source_files": {}},
        "aakhri_band_trade": rows[-10:][::-1],
    }


def write_snapshot(now: datetime | None = None,
                   root: Path | None = None) -> dict:
    audit = build_audit(now=now, root=root)
    target = snapshot_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(audit, ensure_ascii=False, indent=1)
                       + "\n", encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass
    return audit


def report_lines(audit: dict | None = None) -> list[str]:
    audit = audit or build_audit()
    kul = audit["kul"]
    lines = [
        "Exit-reason audit pack (sirf report, qaida nahi badalta):",
        f"  kul band {kul['band']} win {kul['win']} lose {kul['lose']} "
        f"net {kul['net_pnl']:+.4f} expectancy {kul['expectancy']} "
        f"costs {kul['costs']:.4f}",
    ]
    for key, _label in CATEGORIES:
        stats = audit["exit_category_wise"][key]
        if not stats["band"] and key not in ("stop", "target",
                                             "time_exit"):
            continue
        lines.append(
            f"  {stats['label']}: band {stats['band']} win {stats['win']} "
            f"lose {stats['lose']} win% {stats['win_ratio_pct']} "
            f"net {stats['net_pnl']:+.4f} gross {stats['gross_pnl']:+.4f} "
            f"costs {stats['costs']:.4f} expectancy "
            f"{stats['expectancy']} PF {stats['profit_factor']} "
            f"ausat hold {stats['ausat_hold_minutes']}m "
            f"({stats['sample_halat']}) raw {stats['raw_wajah_wise']}")
    worst = audit["sab_se_zyada_nuqsan_category"]
    if worst:
        lines.append(
            f"  sab se zyada nuqsan ishara: {worst['label']} "
            f"net {worst['net_pnl']:+.4f} band {worst['band']}; "
            f"{audit['saboot_halat']}")
    quality = audit["data_quality"]
    lines.append(
        f"  mirror duplicate chhoray {quality['mirror_duplicate_chhoray']} "
        f"kharab record {quality['kharab_record']}")
    return lines
