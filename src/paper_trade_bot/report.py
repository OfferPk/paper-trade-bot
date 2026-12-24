"""Markdown report — exact ginti ke saath, koi jhoota dawa nahi."""
from __future__ import annotations

from .ledger import stats
from .shadow import shadow_stats


def _fmt(value, suffix: str = "") -> str:
    if value is None:
        return "— (abhi ginti ke qabil nahi)"
    if isinstance(value, float):
        return f"{value:,.2f}{suffix}"
    return f"{value:,}{suffix}"


def render_report(ledger: dict, title: str = "Paper Trade Report",
                  shadow: dict | None = None) -> str:
    s = stats(ledger)
    lines = [
        f"# {title}",
        "",
        "Sirf farzi paisa (paper trade). Asal paisa, asal account ya asal order nahi.",
        "",
        "## Account",
        "",
        f"- Ibtadai farzi sarmaya: {s['currency']} {_fmt(float(ledger['account']['initial_capital']))}",
        f"- Cash: {s['currency']} {_fmt(s['cash'])}",
        f"- Khuli positions: {s['open_positions']}",
        f"- Kul farzi munafa/nuqsan (band trades): {s['currency']} {_fmt(s['total_pnl'])}",
        "",
        "## Win Ratio 80/20 — exact ginti",
        "",
        "| Kul band trades | Win | Lose | Breakeven | Win ratio | Ausat munafa | Ausat nuqsan | Expectancy |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
        f"| {s['closed_trades']} | {s['win']} | {s['lose']} | {s['breakeven']} | "
        f"{_fmt(s['win_ratio_pct'], '%')} | {_fmt(s['avg_win'])} | "
        f"{_fmt(s['avg_loss'])} | {_fmt(s['expectancy_per_trade'])} {s['currency']}/trade "
        f"({_fmt(s['expectancy_r'])}R) |",
        "",
        "Ratio ki pehli parakh 30 band trades par hogi; us se pehle chhoti ginti "
        "par 80% ka dawa nahi hoga.",
        "",
        "## Khuli positions",
        "",
    ]
    if ledger["positions"]:
        lines.append("| Symbol | Quantity | Entry | Stop | Target | Entry tareekh |")
        lines.append("|---|---:|---:|---:|---:|---|")
        for p in ledger["positions"]:
            lines.append(f"| {p['symbol']} | {p['quantity']} | {p['entry']:.4f} | "
                         f"{p['stop']:.4f} | {p['target']:.4f} | {p['entry_date']} |")
    else:
        lines.append("Abhi koi position nahi.")
    lines += ["", "## Band trades", ""]
    if ledger["closed_trades"]:
        lines.append(f"| Symbol | Entry | Exit | Natija | Munafa/Nuqsan ({s['currency']}) | R | Wajah-e-bandish |")
        lines.append("|---|---:|---:|---|---:|---:|---|")
        for t in ledger["closed_trades"]:
            lines.append(f"| {t['symbol']} | {t['entry']:.4f} | {t['exit']:.4f} | "
                         f"{t['outcome']} | {t['pnl']:,.2f} | {t['r_multiple']:.2f} | "
                         f"{t['exit_reason']} |")
    else:
        lines.append("Abhi koi trade band nahi hui.")
    if shadow:
        ss = shadow_stats(shadow)
        lines += ["", "## Shadow Rejection Tracker (diagnostic, trade nahi)", "",
                  f"FAIL setups kul {ss['total']}, tracking {ss['tracking']}, "
                  f"resolved {ss['resolved']} (would-win {ss['would_win']}, "
                  f"would-lose {ss['would_lose']}, "
                  f"would-breakeven {ss['would_breakeven']}).",
                  "Hindsight bias warning: yeh data sirf 30 band trades ke "
                  "baad review ke liye hai, qaida dheela karne ke liye nahi. "
                  "Account par is ka koi asar nahi.", ""]
        for rec in shadow.get("records", []):
            outcome = rec.get("outcome") or {}
            lines.append(
                f"- {rec['recorded_at'][:16]} {rec['symbol']} "
                f"@ {rec['price']} FAIL {','.join(rec['failed_points'])}"
                + (f" distance {rec['distance_in_atr']} ATR"
                   if rec.get("distance_in_atr") is not None else "")
                + f" — {rec['status']}"
                + (f": {outcome.get('result')} "
                   f"({outcome.get('exit_reason')})" if outcome else ""))
    lines += ["", "## Faislay jo trade nahi banay", ""]
    if ledger.get("decision_log"):
        for d in ledger["decision_log"]:
            lines.append(f"- **{d.get('date', '')}** — {d.get('decision', '')}: "
                         f"{d.get('reason', '')}")
    else:
        lines.append("Abhi koi faisla darj nahi.")
    lines += ["", "## Seekhay huay sabak", ""]
    if ledger.get("lessons"):
        for i, lesson in enumerate(ledger["lessons"], 1):
            lines.append(f"{i}. {lesson}")
    else:
        lines.append("Abhi koi sabak darj nahi.")
    lines.append("")
    return "\n".join(lines)
