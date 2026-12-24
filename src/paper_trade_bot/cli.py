"""Command line — dry-run default hai.

buy / check-exits baghair --execute ke sirf batayenge ke kya hoga,
ledger nahi badlay gi. --execute bhi sirf farzi ledger badalta hai;
asal order, exchange login ya API key ka koi rasta is code mein nahi.
Qeematein MEXC (primary) / Binance (fallback) public klines se aati
hain, bina login ke; source aur waqt har dafa likha jata hai.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .backtest import run_backtest
from .checklist import evaluate
from .data import (DataError, check_fresh, check_fresh_hours,
                   fetch_http_json, fetch_klines_with_fallback, load_csv)
from .ledger import (LedgerError, check_exits, consecutive_losses,
                     load_ledger, losses_on_day, paper_buy, save_ledger,
                     stats)
from .diagnostics import btc_regime, correlation_matrix, format_diagnostics
from .report import render_report
from .shadow import (load_tracker, record_rejection, save_tracker,
                     shadow_stats, update_outcomes)

REPO_ROOT = Path(__file__).resolve().parents[2]
PKT = timezone(timedelta(hours=5))


def _load_config(path: str | None) -> dict:
    cfg_path = Path(path) if path else REPO_ROOT / "config.json"
    with cfg_path.open(encoding="utf-8") as fh:
        config = json.load(fh)
    if not config.get("paper_only"):
        raise SystemExit("config mein paper_only true nahi hai — bot ruk gaya")
    if config.get("leverage"):
        raise SystemExit("config mein leverage on hai — bot ruk gaya (mana hai)")
    return config


def _dataset(args, config: dict, symbol: str, fetcher=None):
    min_bars = int(config["checklist"]["min_bars"])
    if getattr(args, "data", None):
        return load_csv(args.data, symbol=symbol, min_bars=min_bars)
    fetch = fetcher or fetch_klines_with_fallback
    return fetch(symbol, config, min_bars=min_bars,
                 exchange=getattr(args, "exchange", None))


def _check_data_fresh(args, config: dict, dataset) -> None:
    if getattr(args, "allow_stale", False):
        return
    if getattr(args, "data", None):
        check_fresh(dataset.candles,
                    int(config["data"]["max_data_age_days"]),
                    today=args.today)
    else:
        check_fresh_hours(dataset.candles,
                          float(config["data"]["max_data_age_hours"]))


def _evaluate(args, config: dict, ledger: dict, dataset):
    return evaluate(
        dataset, config,
        capital=float(ledger["account"]["initial_capital"]),
        closed_trades=len(ledger["closed_trades"]),
        major_news=args.major_news,
        consecutive_losses=consecutive_losses(ledger),
        losses_today=losses_on_day(ledger, args.today or date.today()),
        market_strong=args.market_strong)


def _print_scan(dataset, result) -> None:
    print(result.summary())
    fetched_pkt = ""
    if dataset.fetched_at:
        try:
            fetched_pkt = datetime.fromisoformat(
                dataset.fetched_at).astimezone(PKT).strftime(
                    "%Y-%m-%d %H:%M PKT")
        except ValueError:
            fetched_pkt = dataset.fetched_at
    print(f"  Qeemat {dataset.last.close:.4f} | Source: {dataset.source} "
          f"| aakhri candle {dataset.last.day} | fetch waqt {fetched_pkt}")


def cmd_scan(args, fetcher=None) -> int:
    config = _load_config(args.config)
    ledger = load_ledger(args.ledger)
    symbols = ([args.symbol.upper()] if args.symbol
               else [s.upper() for s in config["watchlist"]])
    for symbol in symbols:
        dataset = _dataset(args, config, symbol, fetcher=fetcher)
        _check_data_fresh(args, config, dataset)
        _print_scan(dataset, _evaluate(args, config, ledger, dataset))
    return 0


def cmd_scan_all(args, fetcher=None) -> int:
    """Daily scan: poori watchlist, har symbol ka natija + khulasa.

    Ek symbol ka data fail ho to baqi scan jaari rehta hai, lekin fail
    saaf likha jata hai — andazay se qeemat nahi banti. Saath BTC
    regime/correlation diagnostic aur shadow rejection record hota
    hai (Gemini suggestions; live qawaid nahi badaltay, account par
    asar nahi).
    """
    config = _load_config(args.config)
    ledger = load_ledger(args.ledger)
    now_pkt_dt = datetime.now(PKT)
    now_pkt = now_pkt_dt.strftime("%Y-%m-%d %H:%M PKT")
    print(f"Daily crypto scan — {now_pkt} — sirf farzi paisa, "
          f"exchange {config['exchange']['primary']} primary")
    passed, failed, errors = [], [], []
    datasets: dict = {}
    results: dict = {}
    for symbol in [s.upper() for s in config["watchlist"]]:
        try:
            dataset = _dataset(args, config, symbol, fetcher=fetcher)
            _check_data_fresh(args, config, dataset)
            result = _evaluate(args, config, ledger, dataset)
        except DataError as exc:
            errors.append(symbol)
            print(f"{symbol}: DATA FAIL — {exc}")
            continue
        datasets[symbol] = dataset
        results[symbol] = result
        _print_scan(dataset, result)
        (passed if result.passed else failed).append(symbol)
    regime = None
    if "BTCUSDT" in datasets:
        regime = btc_regime(datasets["BTCUSDT"], config)
        lookback = int(config.get("diagnostics", {})
                       .get("correlation_lookback_days", 30))
        matrix = correlation_matrix(datasets, lookback)
        print(format_diagnostics(regime, matrix))
    shadow_path = getattr(args, "shadow_file", None)
    if shadow_path and not getattr(args, "no_shadow", False):
        tracker = load_tracker(shadow_path)
        resolved = update_outcomes(tracker, datasets, config,
                                   today=args.today or date.today())
        recorded = []
        for symbol in failed:
            rec = record_rejection(
                tracker, results[symbol],
                recorded_at=now_pkt_dt.isoformat(),
                source=datasets[symbol].source,
                btc_regime=regime["btc_regime"] if regime else None)
            if rec is not None:
                recorded.append(symbol)
        save_tracker(shadow_path, tracker)
        ss = shadow_stats(tracker)
        print(f"Shadow tracker: naye FAIL record {recorded or 'koi nahi'} | "
              f"kul {ss['total']}, tracking {ss['tracking']}, "
              f"resolved {ss['resolved']} (would-win {ss['would_win']}, "
              f"would-lose {ss['would_lose']}) — sirf 30 band trades ke "
              "baad review ke liye, account par asar nahi")
        for rec in resolved:
            print(f"  Shadow resolved {rec['symbol']}: "
                  f"{rec['outcome']['result']} "
                  f"({rec['outcome']['exit_reason']}, farzi "
                  f"{rec['outcome']['hypothetical_pnl']} USDT)")
    print(f"Khulasa: PASS {passed or 'koi nahi'} | FAIL {failed or 'koi nahi'}"
          f" | DATA FAIL {errors or 'koi nahi'}")
    s = stats(ledger)
    print(f"Farzi account: {s['currency']} cash {s['cash']:,.2f}, "
          f"khuli positions {s['open_positions']}, band trades "
          f"{s['closed_trades']}, win {s['win']}, lose {s['lose']}, "
          f"ratio {s['win_ratio_pct']}, expectancy "
          f"{s['expectancy_per_trade']} {s['currency']}/trade")
    return 0


def cmd_buy(args, fetcher=None) -> int:
    config = _load_config(args.config)
    ledger = load_ledger(args.ledger)
    symbol = args.symbol.upper()
    if symbol not in [s.upper() for s in config["watchlist"]]:
        print(f"{symbol} watchlist mein nahi hai — trade nahi hogi")
        return 1
    dataset = _dataset(args, config, symbol, fetcher=fetcher)
    _check_data_fresh(args, config, dataset)
    result = _evaluate(args, config, ledger, dataset)
    _print_scan(dataset, result)
    if not result.passed:
        print("Checklist adhoori hai — farzi trade bhi nahi hogi.")
        return 1
    if not args.execute:
        print("DRY-RUN: --execute nahi diya, ledger nahi badli. "
              "Farzi khareed hoti to entry/stop/target oopar walay hotay.")
        return 0
    position = paper_buy(
        ledger, config, symbol=symbol, entry=result.entry, stop=result.stop,
        target=result.target, risk_amount=result.risk_amount,
        reason=args.reason or "8-point checklist pass",
        checklist_summary=result.summary(), source=dataset.source,
        entry_date=args.today or dataset.last.day)
    save_ledger(args.ledger, ledger)
    print(f"Farzi khareed darj: {position['quantity']} {symbol} "
          f"@ {position['entry']:.4f}, stop {position['stop']:.4f}, "
          f"target {position['target']:.4f}")
    return 0


def cmd_check_exits(args, fetcher=None) -> int:
    config = _load_config(args.config)
    ledger = load_ledger(args.ledger)
    market: dict = {}
    for item in args.price or []:
        symbol, _, value = item.partition("=")
        market[symbol.upper()] = float(value)
    sources = []
    if not market:
        for position in ledger["positions"]:
            dataset = _dataset(args, config, position["symbol"],
                               fetcher=fetcher)
            _check_data_fresh(args, config, dataset)
            # Daily candle ka high/low: 24/7 market mein stop din ke
            # andar chhu sakta hai.
            market[position["symbol"]] = dataset.last
            sources.append(dataset.source)
    today = args.today or date.today()
    if not args.execute:
        shown = {k: (v.close if hasattr(v, "close") else v)
                 for k, v in market.items()}
        print(f"DRY-RUN: qeematein {shown} — --execute nahi diya, "
              "ledger nahi badli.")
        return 0
    closed = check_exits(ledger, config, market, today,
                         source="; ".join(sources) or "cli")
    save_ledger(args.ledger, ledger)
    if not closed:
        print("Koi position band nahi hui (stop/target/time-stop poora nahi).")
    currency = str(ledger["account"].get("currency", "USDT"))
    for trade in closed:
        print(f"Band: {trade['symbol']} {trade['outcome']} "
              f"{currency} {trade['pnl']:,.2f} ({trade['exit_reason']})")
        print(trade["post_mortem"])
    return 0


def cmd_report(args) -> int:
    ledger = load_ledger(args.ledger)
    shadow_path = getattr(args, "shadow_file", None) or str(
        REPO_ROOT / "data" / "shadow_tracker.json")
    tracker = load_tracker(shadow_path)
    text = render_report(ledger, shadow=tracker if tracker["records"] else None)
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
          f"{s['currency']} {s['expectancy_per_trade']}/trade "
          f"({s['expectancy_r']}R), kul {s['currency']} {s['total_pnl']:,.2f}")
    print("Note: backtest asal munafay ki zamanat nahi hai.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="paper-trade-bot",
        description="Crypto spot paper trading bot (MEXC/Binance public "
                    "qeematein) — sirf farzi paisa, asal order kabhi nahi.")
    parser.add_argument("--config", default=None, help="config.json ka rasta")
    parser.add_argument("--ledger", default=str(REPO_ROOT / "data" / "ledger.json"),
                        help="ledger.json ka rasta")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("--data", default=None,
                       help="OHLCV CSV ka rasta (na ho to exchange se fetch)")
        p.add_argument("--symbol", default=None)
        p.add_argument("--exchange", choices=["mexc", "binance"], default=None,
                       help="sirf isi exchange se qeemat lo")
        p.add_argument("--major-news", action="store_true",
                       help="aaj bari khabar hai (Fed/CPI/hack/listing)")
        p.add_argument("--market-strong", "--sector-strong",
                       dest="market_strong", action="store_true",
                       help="poora crypto market mustahkam hai")
        p.add_argument("--allow-stale", action="store_true",
                       help="purana data jaan boojh kar qabool karo (sirf test)")
        p.add_argument("--today", type=date.fromisoformat, default=None,
                       help="aaj ki tareekh YYYY-MM-DD (test ke liye)")
        p.add_argument("--shadow-file",
                       default=str(REPO_ROOT / "data" / "shadow_tracker.json"),
                       help="shadow rejection tracker ka rasta")
        p.add_argument("--no-shadow", action="store_true",
                       help="FAIL setup shadow tracker mein darj na karo")

    p_scan = sub.add_parser("scan", help="ek ya tamam pair checklist par parkho")
    common(p_scan)
    p_scan.set_defaults(func=cmd_scan)

    p_all = sub.add_parser("scan-all", help="daily scan: poori watchlist")
    common(p_all)
    p_all.set_defaults(func=cmd_scan_all)

    p_buy = sub.add_parser("buy", help="checklist pass ho to farzi khareed")
    common(p_buy)
    p_buy.add_argument("--reason", default="")
    p_buy.add_argument("--execute", action="store_true",
                       help="farzi ledger mein asal darj karo (dry-run default hai)")
    p_buy.set_defaults(func=cmd_buy)

    p_exits = sub.add_parser("check-exits", help="stop/target/time-stop jaancho")
    p_exits.add_argument("--data", default=None)
    p_exits.add_argument("--exchange", choices=["mexc", "binance"], default=None)
    p_exits.add_argument("--price", action="append",
                         help="SYMBOL=qeemat, maslan BTCUSDT=48448")
    p_exits.add_argument("--today", type=date.fromisoformat, default=None)
    p_exits.add_argument("--allow-stale", action="store_true")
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
