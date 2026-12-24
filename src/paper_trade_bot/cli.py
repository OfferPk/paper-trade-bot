"""Command line — dry-run default hai.

buy / check-exits baghair --execute ke sirf batayenge ke kya hoga,
ledger nahi badlay gi. --execute bhi sirf farzi ledger badalta hai;
asal order ka koi rasta is code mein hai hi nahi.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .backtest import run_backtest
from .checklist import evaluate
from .data import DataError, check_fresh, fetch_http_json, load_csv
from .ledger import (LedgerError, check_exits, consecutive_losses,
                     load_ledger, paper_buy, save_ledger, stats)
from .report import render_report

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_config(path: str | None) -> dict:
    cfg_path = Path(path) if path else REPO_ROOT / "config.json"
    with cfg_path.open(encoding="utf-8") as fh:
        config = json.load(fh)
    if not config.get("paper_only"):
        raise SystemExit("config mein paper_only true nahi hai — bot ruk gaya")
    return config


def _dataset(args, config: dict, symbol: str):
    min_bars = int(config["checklist"]["min_bars"])
    if args.data:
        return load_csv(args.data, symbol=symbol, min_bars=min_bars)
    return fetch_http_json(config["data"]["price_url_template"], symbol,
                           timeout=int(config["data"]["timeout_seconds"]),
                           min_bars=min_bars)


def _symbols(args, config: dict) -> list[str]:
    if args.symbol:
        return [args.symbol.upper()]
    return [s.upper() for s in config["watchlist"]]


def cmd_scan(args) -> int:
    config = _load_config(args.config)
    ledger = load_ledger(args.ledger)
    capital = float(ledger["account"]["initial_capital_pkr"])
    for symbol in _symbols(args, config):
        dataset = _dataset(args, config, symbol)
        if not args.allow_stale:
            check_fresh(dataset.candles,
                        int(config["data"]["max_data_age_days"]),
                        today=args.today)
        result = evaluate(
            dataset, config, capital_pkr=capital,
            closed_trades=len(ledger["closed_trades"]),
            major_news=args.major_news,
            consecutive_losses=consecutive_losses(ledger),
            before_holiday=args.before_holiday,
            sector_strong=args.sector_strong)
        print(result.summary())
        print(f"  Source: {dataset.source} | aakhri candle {dataset.last.day} "
              f"| fetch waqt {dataset.fetched_at}")
    return 0


def cmd_buy(args) -> int:
    config = _load_config(args.config)
    ledger = load_ledger(args.ledger)
    symbol = args.symbol.upper()
    if symbol not in [s.upper() for s in config["watchlist"]]:
        print(f"{symbol} watchlist mein nahi hai — trade nahi hogi")
        return 1
    dataset = _dataset(args, config, symbol)
    if not args.allow_stale:
        check_fresh(dataset.candles, int(config["data"]["max_data_age_days"]),
                    today=args.today)
    capital = float(ledger["account"]["initial_capital_pkr"])
    result = evaluate(
        dataset, config, capital_pkr=capital,
        closed_trades=len(ledger["closed_trades"]),
        major_news=args.major_news,
        consecutive_losses=consecutive_losses(ledger),
        before_holiday=args.before_holiday, sector_strong=args.sector_strong)
    print(result.summary())
    if not result.passed:
        print("Checklist adhoori hai — farzi trade bhi nahi hogi.")
        return 1
    if not args.execute:
        print("DRY-RUN: --execute nahi diya, ledger nahi badli. "
              "Farzi khareed hoti to entry/stop/target oopar walay hotay.")
        return 0
    position = paper_buy(
        ledger, config, symbol=symbol, entry=result.entry, stop=result.stop,
        target=result.target, risk_pkr=result.risk_pkr,
        reason=args.reason or "8-point checklist pass",
        checklist_summary=result.summary(), source=dataset.source,
        entry_date=args.today or dataset.last.day)
    save_ledger(args.ledger, ledger)
    print(f"Farzi khareed darj: {position['shares']} shares {symbol} "
          f"@ {position['entry']:.2f}, stop {position['stop']:.2f}, "
          f"target {position['target']:.2f}")
    return 0


def cmd_check_exits(args) -> int:
    config = _load_config(args.config)
    ledger = load_ledger(args.ledger)
    prices: dict[str, float] = {}
    for item in args.price or []:
        symbol, _, value = item.partition("=")
        prices[symbol.upper()] = float(value)
    if not prices:
        for position in ledger["positions"]:
            dataset = _dataset(args, config, position["symbol"])
            prices[position["symbol"]] = dataset.last.close
    today = args.today or date.today()
    if not args.execute:
        print(f"DRY-RUN: qeematein {prices} — --execute nahi diya, "
              "ledger nahi badli.")
        return 0
    closed = check_exits(ledger, config, prices, today, source="cli")
    save_ledger(args.ledger, ledger)
    if not closed:
        print("Koi position band nahi hui (stop/target/time-stop poora nahi).")
    for trade in closed:
        print(f"Band: {trade['symbol']} {trade['outcome']} "
              f"PKR {trade['pnl_pkr']:,.2f} ({trade['exit_reason']})")
        print(trade["post_mortem"])
    return 0


def cmd_report(args) -> int:
    ledger = load_ledger(args.ledger)
    text = render_report(ledger)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"Report likh di: {args.output}")
    else:
        print(text)
    return 0


def cmd_backtest(args) -> int:
    config = _load_config(args.config)
    symbol = (args.symbol or "SAMPLE").upper()
    dataset = load_csv(args.data, symbol=symbol,
                       min_bars=int(config["checklist"]["min_bars"]))
    outcome = run_backtest(dataset, config)
    s = outcome["stats"]
    print(f"Backtest {symbol} ({dataset.source}): band trades {s['closed_trades']}, "
          f"win {s['win']}, lose {s['lose']}, breakeven {s['breakeven']}, "
          f"win ratio {s['win_ratio_pct']}%, expectancy "
          f"PKR {s['expectancy_pkr_per_trade']}/trade ({s['expectancy_r']}R), "
          f"kul PKR {s['total_pnl_pkr']:,.2f}")
    print("Note: backtest asal munafay ki zamanat nahi hai.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="paper-trade-bot",
        description="PSX paper trading bot — sirf farzi paisa, asal order kabhi nahi.")
    parser.add_argument("--config", default=None, help="config.json ka rasta")
    parser.add_argument("--ledger", default=str(REPO_ROOT / "data" / "ledger.json"),
                        help="ledger.json ka rasta")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("--data", default=None, help="OHLCV CSV ka rasta")
        p.add_argument("--symbol", default=None)
        p.add_argument("--major-news", action="store_true",
                       help="aaj bari khabar/SBP policy/result hai")
        p.add_argument("--before-holiday", action="store_true",
                       help="kal chhutti/weekend hai, risk aadha")
        p.add_argument("--sector-strong", action="store_true")
        p.add_argument("--allow-stale", action="store_true",
                       help="purana data jaan boojh kar qabool karo (sirf test)")
        p.add_argument("--today", type=date.fromisoformat, default=None,
                       help="aaj ki tareekh YYYY-MM-DD (test ke liye)")

    p_scan = sub.add_parser("scan", help="watchlist ko checklist par parkho")
    common(p_scan)
    p_scan.set_defaults(func=cmd_scan)

    p_buy = sub.add_parser("buy", help="checklist pass ho to farzi khareed")
    common(p_buy)
    p_buy.add_argument("--reason", default="")
    p_buy.add_argument("--execute", action="store_true",
                       help="farzi ledger mein asal darj karo (dry-run default hai)")
    p_buy.set_defaults(func=cmd_buy)

    p_exits = sub.add_parser("check-exits", help="stop/target/time-stop jaancho")
    p_exits.add_argument("--data", default=None)
    p_exits.add_argument("--price", action="append",
                         help="SYMBOL=qeemat, maslan OGDC=280.5")
    p_exits.add_argument("--today", type=date.fromisoformat, default=None)
    p_exits.add_argument("--execute", action="store_true")
    p_exits.set_defaults(func=cmd_check_exits)

    p_report = sub.add_parser("report", help="exact ginti wali markdown report")
    p_report.add_argument("--output", default=None)
    p_report.set_defaults(func=cmd_report)

    p_bt = sub.add_parser("backtest", help="historical CSV par checklist chalao")
    p_bt.add_argument("--data", required=True)
    p_bt.add_argument("--symbol", default=None)
    p_bt.set_defaults(func=cmd_backtest)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (DataError, LedgerError, ValueError) as exc:
        print(f"Ruka: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
