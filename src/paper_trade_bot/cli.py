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
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .backtest import run_backtest
from .checklist import evaluate
from .data import (DataError, check_fresh, check_fresh_hours,
                   fetch_http_json, fetch_klines_with_fallback, fetch_live_price,
                   load_csv)
from .ledger import (LedgerError, check_exits, consecutive_losses,
                     load_ledger, losses_on_day, paper_buy, save_ledger,
                     stats)
from .diagnostics import (btc_regime, correlation_matrix,
                          format_diagnostics, gate_funnel)
from .report import render_report
from .shadow import (load_tracker, record_rejection, save_tracker,
                     shadow_stats, update_outcomes)
from .dream import (DreamError, already_logged,
                    balance as dream_balance, challenge_stats,
                    build_pullback_shadow_record,
                    build_capacity_blocked_counterfactual,
                    build_rejected_counterfactual, build_sqd_record,
                    build_scout_volume_rejected_record,
                    build_scout_volume_control_record,
                    rank_capacity_candidates, score_bucket,
                    universe_audit,
                    evaluate_counterfactual, evaluate_pullback_shadow,
                    mark_same_coin_resignal,
                    safe_evaluate_counterfactual,
                    validate_no_position_overlap,
                    check_challenge_exit,
                    check_challenge_exit_sequential,
                    diagnostic_snapshot_record, resolver_health,
                    flag_legacy_mfe_mae, load_challenge, load_weights,
                    macro_direction, open_challenge_trade,
                    post_entry_mfe_mae,
                    resolve_pending_counterfactuals,
                    resolver_registry_report,
                    open_first_eligible,
                    rank_relative_strength, save_json_atomic,
                    score_coin, update_weights_after_trade)
from .data import (count_scan_tries, cross_exchange_check,
                   fetch_mexc_universe, fetch_public_extras)
from .indicators import atr as atr_indicator
from .inverse import analyze_inverse, render_inverse_report
from .learning import (build_learning, learning_gate,
                       render_learning_report)
from .wallet import (check_wallet_exit, load_wallet, open_wallet_trade,
                     save_wallet, wallet_hourly_line, wallet_stats, wcfg)
from .reset import (ROTATION, _indicators, check_cohort_exit,
                    check_daily_exit, cohort_line, daily_line,
                    candidate_diagnostics, entry_checklist,
                    gate_rejection_counts,
                    gate_rejection_line, load_cohorts, load_daily_target,
                    merge_gate_counts, open_cohort_trade,
                    open_daily_trade, profit_gate,
                    rcfg, rotation_schedule, save_cohorts,
                    save_daily_target, scalp_entries_enabled, signal_at,
                    timeframe_for_time)
from .danger_skills import line as danger_line, load_shadow as load_danger, save_shadow as save_danger, scan_shadow as danger_scan
from .portfolio import load_portfolio, sync_portfolio, save_portfolio, line as portfolio_line
from .sympathy import (check_exit as sympathy_check_exit,
                       find_candidates as sympathy_find,
                       line as sympathy_line,
                       load_ledger as load_sympathy,
                       open_trade as sympathy_open,
                       record_scan as sympathy_record,
                       save_ledger as save_sympathy,
                       verify_candidate as sympathy_verify)
from .leverage import (LeverageError, check_shadow_exit, lcfg,
                       leverage_plan, load_experiment, open_first_eligible_signal,
                       open_shadow_trade,
                       prioritize_open_symbols, render_leverage_report,
                       save_experiment, scalp_signal, sleeve_stats)
from .scan_guard import ScanGuardError, execute_guard

REPO_ROOT = Path(__file__).resolve().parents[2]
PKT = timezone(timedelta(hours=5))


def _diary_record(source, symbol, direction, timeframe_minutes,
                  candle_close, live_price, candle_open_time_ms=None,
                  live_at=None, live_source=None, stop=None,
                  entry=None, detail="", candle_close_at=None):
    """Slippage diary: sirf log, qaida/entry kabhi nahi badalta."""
    try:
        from .slippage_diary import record as _record
        close_at = candle_close_at
        if close_at is None and candle_open_time_ms and timeframe_minutes:
            close_at = datetime.fromtimestamp(
                (int(candle_open_time_ms)
                 + int(timeframe_minutes) * 60_000) / 1000, tz=PKT)
        stop_distance = None
        if stop is not None and entry is not None:
            stop_distance = abs(float(entry) - float(stop))
        return _record(
            source, symbol, direction, timeframe_minutes,
            candle_close, live_price, candle_close_at=close_at,
            live_at=live_at, live_source=live_source,
            stop_distance=stop_distance, detail=detail)
    except Exception:
        return None


def _exit_diary_record(source, closed, live=None):
    """Exit phislan: usi scan ki live qeemat, extra API call nahi."""
    try:
        from .slippage_diary import record_exit as _record_exit
        return _record_exit(source, closed, live=live)
    except Exception:
        return None



def _depth_capture(symbol, config, *, source, direction=None,
                   timeframe_minutes=None, entry=None,
                   candle_open_time_ms=None, notional=500.0,
                   depth_fetcher=None, execute=False):
    """Entry depth capture: sirf asal signal + execute par.

    Best-effort hai — fail ho to entry/gate kabhi nahi rukta.
    Dry-run par API call/record nahi (ledger nahi badalti).
    """
    if not execute:
        return None
    try:
        from .order_book_depth import capture
        event = capture(symbol, config, source=source,
                        direction=direction,
                        timeframe_minutes=timeframe_minutes,
                        entry=entry,
                        candle_open_time_ms=candle_open_time_ms,
                        notional=notional, fetcher=depth_fetcher)
        # Limit-vs-market shadow (Gemini HAAN 2027-01-02 13:01):
        # wohi depth call reuse, extra API call/dair bilkul nahi;
        # 60s fill faisla baad mein snapshot refresh par hota hai.
        try:
            from .limit_market_shadow import record_intent
            record_intent(event)
        except Exception:
            pass
        return event
    except Exception:
        return None

def _latency_record(event, execute=False):
    """Latency capture log: sirf execute, best-effort, API nahi."""
    if not execute or not event:
        return None
    try:
        from .latency_capture import record_event
        record_event(event)
    except Exception:
        pass
    return event


def _volume_baseline_record(event, execute=False):
    if not execute or not event: return None
    try:
        from .volume_baseline_audit import record_event
        record_event(event)
    except Exception: pass
    return event

def _gate_vector_record(event, execute=False):
    if not execute or not event: return None
    try:
        from .gate_vector_capture import record_event
        record_event(event)
    except Exception: pass
    return event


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
          f"| aakhri BAND candle {dataset.last.day} "
          f"(incomplete girayi: {dataset.dropped_incomplete}) "
          f"| fetch waqt {fetched_pkt}")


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



def _dream_datasets(args, config, fetcher=None, extra_symbols=None):
    """Dream pool + universe candidate coins 1H/15m/4h/5m.

    Sirf band (closed) candles aati hain — fetch par chalti
    incomplete candle gira di jati hai (lookahead mana hai).
    4h data Claude ke Healthy Dip market filter ke liye hai,
    5m/15m DeepSeek GHOST-LADDER ke liye. Universe candidate scout
    kind se aatay hain taake volume/funding gates laagu hon.
    """
    dcfg = config["dream"]
    fetch = fetcher or fetch_klines_with_fallback
    pool = ([(s, "macro") for s in dcfg["macro_filter"]]
            + [(s, "core") for s in dcfg["core_coins"]]
            + [(s, "scout") for s in dcfg["scout_coins"]])
    known = {s for s, _ in pool}
    for symbol in extra_symbols or []:
        symbol = str(symbol).upper()
        if symbol not in known:
            pool.append((symbol, "scout"))
            known.add(symbol)
    delay = float(dcfg.get("universe", {}).get(
        "request_delay_seconds", 0.05))

    def _fetch_symbol(symbol):
        if delay > 0 and fetcher is None:
            time.sleep(delay)  # API rate ka khayal (config)
        return (
            fetch(symbol, config, min_bars=60,
                  exchange=getattr(args, "exchange", None),
                  interval="1h", limit=int(dcfg["klines_limit_1h"])),
            fetch(symbol, config, min_bars=60,
                  exchange=getattr(args, "exchange", None),
                  interval="15m", limit=int(dcfg["klines_limit_15m"])),
            fetch(symbol, config, min_bars=60,
                  exchange=getattr(args, "exchange", None),
                  interval="4h",
                  limit=int(dcfg.get("klines_limit_4h", 260))),
            fetch(symbol, config, min_bars=60,
                  exchange=getattr(args, "exchange", None),
                  interval="5m",
                  limit=int(dcfg.get("klines_limit_5m", 160))))

    data_1h, data_15m, data_4h, data_5m, errors = {}, {}, {}, {}, []
    symbols = [s for s, _ in pool]
    if fetcher is None and len(symbols) > 1:
        # 150+ scan mein 43 coins x 4 intervals ek ek karke sust hai;
        # mehdood workers (config) se API bojh qaboo mein rehta hai.
        workers = max(1, min(12, int(dcfg.get("universe", {}).get(
            "fetch_workers", 6))))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {s: executor.submit(_fetch_symbol, s)
                       for s in symbols}
            for symbol in symbols:  # natija pool ki tartib mein
                try:
                    (data_1h[symbol], data_15m[symbol],
                     data_4h[symbol], data_5m[symbol]) = \
                        futures[symbol].result()
                except DataError as exc:
                    errors.append(f"{symbol}: {exc}")
    else:
        for symbol in symbols:
            try:
                (data_1h[symbol], data_15m[symbol],
                 data_4h[symbol], data_5m[symbol]) = _fetch_symbol(symbol)
            except DataError as exc:
                errors.append(f"{symbol}: {exc}")
    return pool, data_1h, data_15m, data_4h, data_5m, errors


def cmd_dream_scan(args, fetcher=None, universe_fetcher=None,
                   extras_fetcher=None, live_fetcher=None,
                   depth_fetcher=None) -> int:
    """Har ghantay dream scan: score, regime, shadow signals.

    Dry-run default hai — challenge ledger nahi badalti. --execute
    sirf farzi 10 USDT challenge ledger badalta hai, live 1,000
    USDT account ko haath nahi lagta.
    """
    config = _load_config(args.config)
    dcfg = config["dream"]
    challenge_path = getattr(args, "challenge_file", None) or str(
        REPO_ROOT / dcfg["challenge_file"])
    weights_path = getattr(args, "weights_file", None) or str(
        REPO_ROOT / dcfg["weights_file"])
    challenge = load_challenge(challenge_path, config)
    weights_data = load_weights(weights_path, config)
    now = datetime.now(PKT)
    scan_started = time.monotonic()
    print(f"Dream scan (shadow) — {now.strftime('%Y-%m-%d %H:%M PKT')} — "
          f"challenge {dream_balance(challenge):.2f} USDT, "
          f"hadaf 100 USDT, zamanat nahi")
    # Pehla marhala (Chief 20:22 PKT): 150+ universe ki halki
    # jaanch, behtreen candidate doosray marhalay ke mukammal score
    # ke liye. Universe fail ho to watchlist scan jaari rahega.
    universe_info = None
    candidate_symbols: list[str] = []
    try:
        universe_info = (universe_fetcher or fetch_mexc_universe)(config)
        candidate_symbols = [c["symbol"]
                             for c in universe_info["candidates"]]
        cand_text = ", ".join(
            f"{c['symbol']} light {c.get('light_score')} "
            f"({c['change_24h_pct']:+.2f}%)"
            for c in universe_info["candidates"][:5]) or "koi nahi"
        print(f"Universe scan pehla marhala: "
              f"{universe_info['universe_size']} coins "
              f"(MEXC quoteVolume, liquidity hadd "
              f"{universe_info.get('min_quote_volume_usdt', 0):,.0f} USDT, "
              f"liquidity-eligible "
              f"{universe_info.get('liquidity_eligible', '?')}) | "
              f"halki jaanch se deep candidate "
              f"{len(candidate_symbols)} | top: {cand_text}")
    except DataError as exc:
        print(f"Universe DATA FAIL — {exc} (andaza nahi lagaya; "
              "maujooda watchlist scan jaari hai)")
    _open_sym = (challenge.get("open_trade") or {}).get("symbol")
    pool, data_1h, data_15m, data_4h, data_5m, errors = _dream_datasets(
        args, config, fetcher,
        extra_symbols=candidate_symbols
        + ([_open_sym] if _open_sym else []))
    dropped_by = {
        "1h": sum(ds.dropped_incomplete for ds in data_1h.values()),
        "15m": sum(ds.dropped_incomplete for ds in data_15m.values()),
        "4h": sum(ds.dropped_incomplete for ds in data_4h.values()),
        "5m": sum(ds.dropped_incomplete for ds in data_5m.values())}
    dropped = sum(dropped_by.values())
    # Agent 2/3 (18:56 hourly): 30 dropped ka root-cause breakdown.
    # Har coin x har interval aam tor par 1 forming candle girti hai.
    print(f"Band candles hi istemal hongi — incomplete candles girayi: "
          f"{dropped} (lookahead mana hai) | breakdown "
          + ", ".join(f"{k} {v}" for k, v in dropped_by.items())
          + f" | pool {len(pool)} coins x 4 intervals; har coin/interval "
            "1 forming candle aam hai, is se zyada ho to feed jaanch")
    for err in errors:
        print(f"DATA FAIL — {err}")
    macro = macro_direction(data_1h, config)
    print(f"Macro compass BTC/ETH: bullish {macro['bullish_count']}/"
          f"{macro['total']} (macro_ok {macro['macro_ok']}) — "
          f"{macro.get('label', '')}")
    btc_1h = data_1h.get("BTCUSDT")
    # Khuli shadow trade ka exit pehle jaancho (hourly candle)
    closed = None
    ds1m_open = None
    open_trade = challenge.get("open_trade")
    if open_trade and open_trade["symbol"] in data_1h:
        ds = data_1h[open_trade["symbol"]]
        atr_value = atr_indicator(ds.highs, ds.lows, ds.closes, 14)
        if args.execute:
            # Gemini Agent 1 23:56 hourly: sequential exit check —
            # sirf band 1H candle dekhna NEAR stop-hit miss kar gaya tha.
            # Claude 2026-12-25 04:56: 1m bridge taake entry ke baad
            # andha waqt sirf entry minute rahe, pre-entry candle
            # kabhi exit na parkhay.
            try:
                ds1m_open = (fetcher or fetch_klines_with_fallback)(
                    open_trade["symbol"], config, min_bars=1,
                    exchange=getattr(args, "exchange", None),
                    interval="1m", limit=300)
            except Exception:
                ds1m_open = None
            ds5 = data_5m.get(open_trade["symbol"])
            if ds1m_open is not None and ds1m_open.candles:
                closed = check_challenge_exit_sequential(
                    challenge, config, ds1m_open.candles,
                    atr_value=atr_value, now=now, interval_minutes=1)
            elif ds5 is not None and ds5.candles:
                closed = check_challenge_exit_sequential(
                    challenge, config, ds5.candles,
                    atr_value=atr_value, now=now)
            else:
                closed = check_challenge_exit(
                    challenge, config, price=ds.last.close,
                    high=ds.last.high, low=ds.last.low,
                    atr_value=atr_value, now=now)
            if closed and closed.get("partial"):
                print(f"Shadow partial exit: {closed['symbol']} "
                      f"realized {closed['realized_pnl']:+.4f} USDT "
                      f"({closed['exit_reason']}), baqi quantity "
                      f"{closed['remaining_quantity']} khuli hai")
                closed = None
            elif closed:
                print(f"Shadow band: {closed['symbol']} {closed['outcome']} "
                      f"{closed['pnl']:+.4f} USDT ({closed['exit_reason']})")
                update_weights_after_trade(weights_data, closed, config)
        else:
            print(f"Khuli shadow trade {open_trade['symbol']} "
                  f"entry {open_trade['entry']:.4f} stop "
                  f"{open_trade['stop']:.4f} target "
                  f"{open_trade['target']:.4f} (dry-run, exit nahi likha)")

    scores = []
    for symbol, kind in pool:
        if symbol not in data_1h:
            continue
        extras = None

        def _score(funding_rate=None):
            return score_coin(symbol, kind, data_1h[symbol],
                              data_15m.get(symbol), config, macro, btc_1h,
                              weights=weights_data["weights"],
                              ds4h=data_4h.get(symbol),
                              btc_4h=data_4h.get("BTCUSDT"),
                              ds5m=data_5m.get(symbol),
                              funding_rate=funding_rate)

        score = _score()
        if kind == "scout" and score.total >= float(dcfg["min_score"]):
            # DeepSeek: high-funding scout se bacho. 150+ scan mein
            # har scout par extras fetch API bojh hai, is liye funding
            # sirf 80+ scout par jaancha jata hai (gate waisa hi
            # sakht hai; 80 se kam waisay hi eligible nahi).
            extras = (extras_fetcher or fetch_public_extras)(symbol, config)
            if extras["funding_rate"] is not None:
                score = _score(funding_rate=extras["funding_rate"])
        scores.append(score)
        print(score.summary())
        print(f"  Source: {score.source} | fetch {score.fetched_at}")
        if getattr(args, "extras", False) or extras is not None:
            if extras is None:
                extras = (extras_fetcher or fetch_public_extras)(
                    symbol, config)
            print(f"  Extras (sirf log): funding {extras['funding_rate']} "
                  f"OI {extras['open_interest']} book imbalance "
                  f"{extras['order_book_imbalance']} | "
                  + "; ".join(extras["notes"]))
    # Cross-Coin Relative Strength Rotation ranking (Blueprint):
    # sirf observation hai, akeli buy signal nahi.
    rs_ranking = rank_relative_strength(scores)
    if rs_ranking:
        top = ", ".join(
            f"#{r['rank']} {r['symbol']} RS {r['relative_strength']}% "
            f"score {r['score']:.2f}" for r in rs_ranking[:3])
        candidate = next((r for r in rs_ranking
                          if r["rotation_candidate"]), None)
        print(f"RS rotation ranking (BTC ke muqablay 24h): {top}")
        if candidate:
            print(f"Rotation umeedwar: {candidate['symbol']} "
                  f"(RS {candidate['relative_strength']}%, score "
                  f"{candidate['score']:.2f}) — observation hai, "
                  "trade sirf 80+ aur tamam gates par")
    scores.sort(key=lambda s: s.total, reverse=True)
    best = scores[0] if scores else None
    if best is not None:
        print(f"Sab se ooncha score: {best.symbol} {best.total:.2f}/100 "
              f"regime {best.regime}")
    # Doosra marhala khulasa: mukammal score kitnay, 80+ kitnay,
    # gates par kitnay rukay aur kyun (exact ginti, andaza nahi).
    over_80 = [s for s in scores
               if s.total >= float(dcfg["min_score"])]
    gate_counts: dict[str, int] = {}
    for score in over_80:
        if score.eligible:
            continue
        joined = " ".join(score.reasons)
        for label, needle in (
                ("friction", "friction"), ("choppy regime", "choppy"),
                ("macro", "macro filter"), ("scout volume", "scout shart"),
                ("funding", "funding"), ("blacklist", "blacklist"),
                ("stop-cap", "stop-cap"),
                ("profit/cost", "expected profit")):
            if needle in joined:
                gate_counts[label] = gate_counts.get(label, 0) + 1
    # Gemini 2026-12-25 20:56: asal 80+ ginti capped/effective score
    # par, raw alag — shadow-cap 79 wala raw 80+ mein saboot na banay.
    effective_80 = [s for s in scores if (
        s.shadow_capped_score if s.shadow_capped_score is not None
        else s.total) >= float(dcfg["min_score"])]
    print(f"Doosra marhala: mukammal score {len(scores)} coins "
          f"(watchlist + deep candidate) | 80+ effective {len(effective_80)} "
          f"| 80+ raw {len(over_80)} "
          f"({len(over_80) - len(effective_80)} shadow-capped) | "
          f"tamam gates pass {sum(1 for s in scores if s.eligible)} | "
          f"80+ gates par rukay {len(over_80) - sum(1 for s in over_80 if s.eligible)}"
          + (f" ({', '.join(f'{k} {v}' for k, v in sorted(gate_counts.items()))})"
             if gate_counts else ""))
    buckets: dict[str, int] = {}
    for sc in scores:
        buckets[score_bucket(sc.total)] = buckets.get(score_bucket(sc.total), 0) + 1
    print("Score buckets (diagnostic, qaida nahi): "
          + ", ".join(f"{k} {buckets.get(k, 0)}" for k in
                      ("90+", "85-89", "80-84", "70-79", "60-69", "60-"))
          + " | exact score 2-decimal print hota hai, 79.75 ko 80 nahi ginna jayega")
    eligible = [s for s in scores if s.eligible]
    # Chief faisla 2026-12-29 10:26 PKT: entry LIVE ticker qeemat
    # par, purani band 1H candle close par kabhi nahi. Stop/target
    # faasla waisa hi, sirf entry ke hisaab se shift. Live na mile
    # to woh coin eligible nahi rehta.
    if eligible and args.execute and not challenge.get("open_trade"):
        live_eligible = []
        for s in eligible:
            try:
                live = (live_fetcher or fetch_live_price)(s.symbol, config)
            except Exception as exc:
                print(f"{s.symbol} LIVE QEEMAT FAIL — entry band: {exc}")
                continue
            delta = float(live["price"]) - float(s.entry)
            _diary_record(
                "dream", s.symbol, "long", 60, s.entry, live["price"],
                candle_open_time_ms=getattr(s, "candle_open_time_ms", None),
                live_at=live.get("fetched_at_pkt"),
                live_source=live.get("source"), stop=s.stop,
                entry=live["price"], detail="dream eligible shadow signal")
            s.entry = float(live["price"]); s.price = float(live["price"])
            s.stop = float(s.stop) + delta
            s.target = float(s.target) + delta
            s.entry_price_basis = "live_ticker"
            s.entry_price_source = live.get("source")
            s.entry_price_at_pkt = live.get("fetched_at_pkt")
            s.order_book_depth = _depth_capture(
                s.symbol, config, source="dream", direction="long",
                timeframe_minutes=60, entry=s.entry,
                candle_open_time_ms=getattr(
                    s, "candle_open_time_ms", None),
                notional=500.0, depth_fetcher=depth_fetcher,
                execute=True)
            live_eligible.append(s)
        eligible = live_eligible
    if eligible and not challenge.get("open_trade"):
        if args.execute:
            # Claude 2026-12-25: top coin hadd par rukay to wajah
            # log karke agla gates-pass coin parkho (hadd naram nahi).
            trade, skips = open_first_eligible(
                challenge, eligible, config, now=now)
            for skip in skips:
                print(f"Shadow trade skip: {skip['symbol']} score "
                      f"{skip['score']:.2f} — {skip['reason']}")
                if not already_logged(
                        challenge.get("eligible_skip_log", []),
                        skip["symbol"], skip["candle_open_time_ms"],
                        now.isoformat()):
                    challenge.setdefault(
                        "eligible_skip_log", []).append(skip)
            if trade:
                print(f"Shadow trade khuli: {trade['symbol']} score "
                      f"{trade['score']:.2f} entry {trade['entry']:.4f} "
                      f"stop {trade['stop']:.4f} target "
                      f"{trade['target']:.4f} risk {trade['risk_amount']:.4f} "
                      f"USDT (challenge ka {dcfg['risk_pct']}%, live nahi)")
            elif skips:
                print("Shadow trade nahi khuli: tamam gates-pass coin "
                      "maujooda haddoon par rukay (wajah oopar log hai).")
        else:
            print(f"DRY-RUN: {eligible[0].symbol} 80+ hai, --execute hota to "
                  "shadow trade khulti; challenge ledger nahi badli.")
    elif not eligible:
        print("Koi coin tamam sharaait par eligible nahi — har ghantay zabardasti trade nahi, "
              "yehi dream engine ka usool hai.")
    if args.execute:
        # Signal log: har strategy ka signal alag darj (saboot ke liye).
        # Ek band candle = ek record: wohi candle par doosra execute
        # scan duplicate nahi banayega (2026-12-24 19:56 sabak: 19:05
        # aur 19:56 ek hi band 1H candle par thay, BNB rubber_band
        # do dafa ginna gaya tha).
        skipped_dupes = 0
        for score in scores:
            for signal in score.signals:
                if already_logged(challenge.get("signal_log", []),
                                  score.symbol,
                                  score.candle_open_time_ms,
                                  now.isoformat(),
                                  strategy=signal.get("strategy")):
                    skipped_dupes += 1
                    continue
                challenge.setdefault("signal_log", []).append({
                    "at": now.isoformat(), **signal, "score": score.total,
                    "regime": score.regime, "price": score.price,
                    "candle_open_time_ms": score.candle_open_time_ms})
        # Gemini 18:56 hourly: friction decomposition pullback +
        # rejected counterfactual (sirf shadow, live nahi badalta).
        # Purane records pehle parkho, phir naye 80+ rejected jodo;
        # ek hi ghantay mein ek symbol ka duplicate record nahi.
        price_by_symbol = {sc.symbol: sc.price for sc in scores}
        # Claude 2026-12-25 10:56: overlap jaanch + diagnostic
        # quarantine — kharab record scan nahi girayega.
        overlap = validate_no_position_overlap(
            challenge.get("closed_trades", []),
            challenge.get("open_trade"))
        if overlap["overlap"]:
            print(f"KHABARDAR overlap: {overlap['detail']} "
                  "(invalid_backdated flag laga, record mitaya nahi)")
        quarantine = challenge.setdefault("diagnostic_quarantine", [])
        for rec in challenge.get("rejected_counterfactual_log", []):
            if rec["symbol"] in price_by_symbol:
                safe_evaluate_counterfactual(
                    rec, price_by_symbol[rec["symbol"]], now,
                    quarantine)
        pullback_run_attempted = 0
        for rec in challenge.get("friction_pullback_log", []):
            ds15 = data_15m.get(rec["symbol"])
            if ds15 is not None and rec.get("status") == "tracking":
                pullback_run_attempted += 1
                evaluate_pullback_shadow(rec, [
                    {"at": datetime.fromtimestamp(
                        c.open_time_ms / 1000, tz=timezone.utc),
                     "high": c.high, "low": c.low, "close": c.close}
                    for c in ds15.candles
                    if c.open_time_ms is not None])
        for sc in scores:
            counter = None
            if already_logged(
                    challenge.get("rejected_counterfactual_log", []),
                    sc.symbol, sc.candle_open_time_ms, now.isoformat()):
                skipped_dupes += 1
            else:
                counter = build_rejected_counterfactual(sc, config, now)
            if counter:
                challenge.setdefault(
                    "rejected_counterfactual_log", []).append(counter)
                print(f"Rejected counterfactual darj: {sc.symbol} "
                      f"score {sc.total:.2f} shadow-cap "
                      f"{sc.shadow_capped_score} friction "
                      f"{sc.friction_breakdown.get('friction_r')}R "
                      f"(fees {sc.friction_breakdown.get('fee_r')}R + "
                      f"slippage {sc.friction_breakdown.get('slippage_r')}R, "
                      f"stop {sc.friction_breakdown.get('stop_distance_pct')}%)")
            pullback = None
            if already_logged(
                    challenge.get("friction_pullback_log", []),
                    sc.symbol, sc.candle_open_time_ms, now.isoformat()):
                skipped_dupes += 1
            else:
                pullback = build_pullback_shadow_record(sc, config, now)
            if pullback:
                challenge.setdefault(
                    "friction_pullback_log", []).append(pullback)
                print(f"Pullback shadow darj: {sc.symbol} limit "
                      f"{pullback['limit_price']} fill-threshold "
                      f"{pullback['fill_threshold']} (2 ghantay, virtual)")
        # Gemini 20:56: gates pass lekin 1-position cap par rukay
        # setup alag capacity_blocked bucket mein (rejected_gate se
        # mix nahi), incumbent ke saath head-to-head saboot ke liye.
        incumbent = (challenge.get("open_trade") or {}).get("symbol")
        for rec in challenge.get("capacity_blocked_log", []):
            if rec["symbol"] in price_by_symbol:
                safe_evaluate_counterfactual(
                    rec, price_by_symbol[rec["symbol"]], now,
                    quarantine)
        if incumbent:
            cap_ranks = rank_capacity_candidates(
                [sc for sc in scores
                 if sc.eligible and sc.symbol != incumbent])
            for sc in scores:
                if already_logged(challenge.get("capacity_blocked_log", []),
                                  sc.symbol, sc.candle_open_time_ms,
                                  now.isoformat()):
                    if sc.eligible and sc.symbol != incumbent:
                        skipped_dupes += 1
                    continue
                cap_rec = build_capacity_blocked_counterfactual(
                    sc, config, now, incumbent,
                    capacity_rank=cap_ranks.get(sc.symbol))
                if cap_rec:
                    challenge.setdefault("capacity_blocked_log", []).append(cap_rec)
                    print(f"Capacity-blocked counterfactual darj: {sc.symbol} "
                          f"score {sc.total:.2f} bucket {cap_rec['score_bucket']} "
                          f"incumbent {incumbent} (1-position hadd barqarar)")
        # ChatGPT 23:56 SQD shadow: 80+ asal signal immutable,
        # baad ki readings alag; entry qaida nahi badalta.
        for sc in scores:
            if already_logged(challenge.get("sqd_log", []), sc.symbol,
                              sc.candle_open_time_ms, now.isoformat()):
                continue
            sqd = build_sqd_record(sc, now)
            if sqd:
                challenge.setdefault("sqd_log", []).append(sqd)
        # ChatGPT 01:56: scout-volume par rukay 80+ alag bucket
        # (gate barqarar, sirf counterfactual saboot).
        for rec in challenge.get("scout_volume_rejected_log", []):
            if rec["symbol"] in price_by_symbol:
                safe_evaluate_counterfactual(
                    rec, price_by_symbol[rec["symbol"]], now,
                    quarantine)
        # Claude 06:56: 2+ control group bhi usi simulation se
        for rec in challenge.get("scout_volume_control_log", []):
            if rec["symbol"] in price_by_symbol:
                safe_evaluate_counterfactual(
                    rec, price_by_symbol[rec["symbol"]], now,
                    quarantine)
        for sc in scores:
            if already_logged(
                    challenge.get("scout_volume_control_log", []),
                    sc.symbol, sc.candle_open_time_ms, now.isoformat()):
                continue
            control_rec = build_scout_volume_control_record(sc, config, now)
            if control_rec:
                challenge.setdefault(
                    "scout_volume_control_log", []).append(control_rec)
        for sc in scores:
            if already_logged(
                    challenge.get("scout_volume_rejected_log", []),
                    sc.symbol, sc.candle_open_time_ms, now.isoformat()):
                continue
            scout_rec = build_scout_volume_rejected_record(sc, config, now)
            if scout_rec:
                mark_same_coin_resignal(
                    scout_rec,
                    (challenge.get("open_trade") or {}).get("symbol"),
                    challenge.get("scout_volume_rejected_log", []))
                challenge.setdefault(
                    "scout_volume_rejected_log", []).append(scout_rec)
                print(f"Scout-volume rejected bucket darj: {sc.symbol} "
                      f"score {sc.total:.2f} volume ratio "
                      f"{scout_rec['observed_volume_ratio']} "
                      f"(gate barqarar)")
        # Khuli trade nigrani: MFE/MAE sirf entry ke baad ki band
        # 1m/5m candles se (Claude 2026-12-25 04:56; pehle aakhri
        # band 1H candle entry se pehle ki harkat gin leti thi).
        ot = challenge.get("open_trade")
        if ot and ot["symbol"] in data_1h:
            ds_ot = data_1h[ot["symbol"]]
            flag_legacy_mfe_mae(ot)
            ds5_ot = data_5m.get(ot["symbol"])
            mm = post_entry_mfe_mae(
                ot,
                ds1m_open.candles if ds1m_open is not None else [],
                ds5_ot.candles if ds5_ot is not None else [],
                now)
            ot.update(mm)
            opened = datetime.fromisoformat(ot["opened_at"])
            hours_open = round((now - opened).total_seconds() / 3600, 2)
            candle_ms = ds_ot.last.open_time_ms
            if not already_logged(challenge.get("open_trade_monitor_log", []),
                                  ot["symbol"], candle_ms, now.isoformat()):
                challenge.setdefault("open_trade_monitor_log", []).append({
                    "symbol": ot["symbol"], "at": now.isoformat(),
                    "candle_open_time_ms": candle_ms,
                    "price": ds_ot.last.close, "hours_open": hours_open,
                    "mfe_r_v2": mm["mfe_r_v2"], "mae_r_v2": mm["mae_r_v2"],
                    "mfe_mae_basis": mm["mfe_mae_basis"],
                    "mfe_mae_unit": mm["mfe_mae_unit"],
                    "uncovered_seconds": mm["uncovered_seconds"],
                    "exit_bar_ambiguous": mm["exit_bar_ambiguous"],
                    "macro_bullish": f"{macro['bullish_count']}/{macro['total']}",
                    "htf_aligned": False,
                    # ChatGPT 05:56 append-only snapshot (diagnostic)
                    "diagnostic_snapshot": diagnostic_snapshot_record(
                        ot, now.isoformat(),
                        mark_price=ds_ot.last.close,
                        mfe_r=mm["mfe_r_v2"], mae_r=mm["mae_r_v2"],
                        regime=ot.get("regime"))})
            print(f"Khuli trade nigrani {ot['symbol']}: qeemat {ds_ot.last.close:.4f} "
                  f"hours_open {hours_open} MFE {mm['mfe_r_v2']}R "
                  f"MAE {mm['mae_r_v2']}R ({mm['mfe_mae_basis']}, "
                  f"uncovered {mm['uncovered_seconds']}s) "
                  f"macro {macro['bullish_count']}/{macro['total']} (sirf log)")
        # RS/universe bhi ek band candle par ek hi record.
        scan_candle_ms = next(
            (sc.candle_open_time_ms for sc in scores
             if sc.symbol == "BTCUSDT"), None)
        if scan_candle_ms is None and scores:
            scan_candle_ms = scores[0].candle_open_time_ms
        def _scan_already(log):
            return any(
                r.get("candle_open_time_ms") == scan_candle_ms
                and scan_candle_ms is not None
                for r in log or [])
        if rs_ranking and not _scan_already(
                challenge.get("rs_ranking_log", [])):
            challenge.setdefault("rs_ranking_log", []).append(
                {"at": now.isoformat(), "ranking": rs_ranking,
                 "candle_open_time_ms": scan_candle_ms})
        elif rs_ranking:
            skipped_dupes += 1
        if universe_info and not _scan_already(
                challenge.get("universe_log", [])):
            challenge.setdefault("universe_log", []).append({
                "at": now.isoformat(),
                "candle_open_time_ms": scan_candle_ms,
                "universe_size": universe_info["universe_size"],
                "liquidity_eligible": universe_info.get(
                    "liquidity_eligible"),
                "min_quote_volume_usdt": universe_info.get(
                    "min_quote_volume_usdt"),
                "rejected": universe_info.get("rejected"),
                "universe": [u["symbol"] for u in universe_info["universe"]],
                "candidates": universe_info["candidates"],
                "deep_scored": [s.symbol for s in scores],
                "over_80": [s.symbol for s in over_80],
                "over_80_exact_scores": {s.symbol: s.total for s in over_80},
                "score_buckets": buckets,
                "eligible": [s.symbol for s in eligible],
                "gate_counts": gate_counts,
                "universe_audit": universe_audit(
                    universe_info, [s.symbol for s in scores]),
                "source": universe_info["source"]})
        elif universe_info:
            skipped_dupes += 1
        if skipped_dupes:
            print(f"Duplicate records roke gaye: {skipped_dupes} "
                  "(wohi band candle pehle se darj thi; ginti "
                  "jhooti nahi hogi)")

        # Gemini 09:56: counterfactual resolver dream-scan ke aakhir
        # mein — batch 15, sirf band 1m candles, data_gap jhoota
        # resolve nahi. Sirf diagnostic, qaida nahi badalta.
        def _cf_fetch(symbol, start, end):
            ds = (fetcher or fetch_klines_with_fallback)(
                symbol, config, interval="1m", limit=1000)
            return [{"open_time": datetime.fromtimestamp(
                        c.open_time_ms / 1000, tz=timezone.utc),
                     "high": c.high, "low": c.low, "close": c.close}
                    for c in ds.candles if c.open_time_ms is not None]
        # Claude 14:56 registry: scout bucket bhi resolver mein;
        # pullback fill-aware evaluate se attempted gina jata hai.
        run_attempted = {
            "friction_pullback_log": pullback_run_attempted}
        for log_name in ("rejected_counterfactual_log",
                         "capacity_blocked_log",
                         "scout_volume_rejected_log"):
            recs = challenge.get(log_name, [])
            summ = resolve_pending_counterfactuals(recs, _cf_fetch, now)
            run_attempted[log_name] = summ["attempted"]
            done = sum(1 for r in recs
                       if r.get("seq_status") == "resolved")
            gaps = sum(1 for r in recs
                       if r.get("seq_status") == "data_gap_retry")
            print(f"Counterfactual resolver {log_name}: kul {len(recs)} "
                  f"(seq-resolved {done}, data_gap {gaps}, "
                  f"is run attempted {summ['attempted']} "
                  f"resolved {summ['resolved']})")
        for _k, _v in resolver_health(challenge).items():
            print(f"Resolver health CF {_k}: total {_v['total']} | "
                  f"resolved {_v['resolved']} "
                  f"(status {_v.get('status_resolved')} + "
                  f"seq {_v.get('seq_resolved')} - "
                  f"both {_v.get('resolved_both')}) | "
                  f"data_gap {_v['data_gap']} | open {_v['open']} | "
                  f"integrity_mismatch {_v.get('integrity_mismatch')}")
        _reg = resolver_registry_report(challenge, now, run_attempted)
        for _k, _v in _reg["buckets"].items():
            print(f"Resolver registry {_k}: due {_v['due']} | "
                  f"run_attempted {_v['run_attempted']} | "
                  f"resolved {_v['resolved']} | "
                  f"gap {_v['gap_reason_counts']}")
        for _viol in _reg["violations"]:
            print(f"Resolver registry KHABARDAR: {_viol}")
        save_json_atomic(challenge_path, challenge)
        save_json_atomic(weights_path, weights_data)
    s = challenge_stats(challenge, config)
    print(f"Challenge umar {s['age_days']} din, haalat {s['alive_status']} "
          f"(asal paimana zinda rehna hai)")
    print(f"Challenge: {s['balance']:.2f} USDT (phase {s['phase']}, "
          f"100 tak faasla {s['distance_to_target']:.2f}) band "
          f"{s['closed_trades']} win {s['win']} lose {s['lose']} "
          f"ratio {s['win_ratio_pct']} expectancy "
          f"{s['expectancy_per_trade']} USDT/trade")
    print(f"Scan waqt: {time.monotonic() - scan_started:.1f} second "
          f"({len(pool)} coins mukammal score, universe "
          f"{universe_info['universe_size'] if universe_info else 'data nahi'})")
    return 0


def cmd_dream_report(args) -> int:
    config = _load_config(args.config)
    dcfg = config["dream"]
    challenge_path = getattr(args, "challenge_file", None) or str(
        REPO_ROOT / dcfg["challenge_file"])
    weights_path = getattr(args, "weights_file", None) or str(
        REPO_ROOT / dcfg["weights_file"])
    challenge = load_challenge(challenge_path, config)
    weights_data = load_weights(weights_path, config)
    s = challenge_stats(challenge, config)
    gate = dcfg["real_money_gate"]
    lines = [
        "# Dream Challenge Report (10 -> 100 USDT, shadow)",
        "",
        "Sirf farzi paisa. 10x zamanat nahi; win rate se zyada "
        "positive expectancy ahem hai. Live 1,000 USDT account alag hai.",
        "",
        f"- Equity (fees ke baad): **{s['balance']:.4f} USDT** "
        f"(cash {s['cash']:.4f}, phase {s['phase']}, "
        f"progress {s['progress_pct']}%, 100 tak faasla "
        f"{s['distance_to_target']:.4f})",
        f"- Band trades: {s['closed_trades']} | win {s['win']} | "
        f"lose {s['lose']} | breakeven {s['breakeven']} | "
        f"win ratio {s['win_ratio_pct']}%",
        f"- Ausat jeet {s['avg_win']} USDT | ausat haar {s['avg_loss']} USDT",
        f"- Expectancy {s['expectancy_per_trade']} USDT/trade "
        f"({s['expectancy_r']}R) | kul {s['total_pnl']} USDT",
        f"- Profit factor {s['profit_factor']} | max drawdown "
        f"{s['max_drawdown_pct']}% | peak {s['peak_balance']:.4f} USDT",
        f"- Khuli shadow trade: {s['open_trade']}",
        f"- Cooldown: {s['cooldown_until']}",
        f"- Challenge umar: {s['age_days']} din | haalat: "
        f"{s['alive_status']} (DeepSeek nazariya: asal paimana account "
        "kitne din zinda rehta hai; 10->100 prediction se nahi, "
        "survival aur compounding se aata hai)",
        f"- Weights (sirf shadow): {weights_data['weights']}",
        f"- Signal log records: {len(challenge.get('signal_log', []))} "
        "(rubber_band / shadow_sniper / coiled_spring / healthy_dip / "
        "ghost_ladder alag ginay jatay hain)",
        f"- Universe log records: {len(challenge.get('universe_log', []))} "
        "(har scan 150+ universe, 30 deep candidate mukammal score)",
        f"- Friction pullback shadow: "
        f"{len(challenge.get('friction_pullback_log', []))} records "
        f"(filled {sum(1 for r in challenge.get('friction_pullback_log', []) if r.get('filled_at'))}, "
        f"no-fill {sum(1 for r in challenge.get('friction_pullback_log', []) if r.get('outcome') == 'no_fill')}) "
        "— virtual, koi order nahi; gate 0.20R barqarar",
        f"- Capacity-blocked counterfactual: "
        f"{len(challenge.get('capacity_blocked_log', []))} records "
        f"(resolved {sum(1 for r in challenge.get('capacity_blocked_log', []) if r.get('status') == 'resolved')}) "
        "— gates pass, sirf 1-position cap; hindsight warning, hadd barqarar",
        f"- Rejected 80+ counterfactual: "
        f"{len(challenge.get('rejected_counterfactual_log', []))} records "
        f"(resolved {sum(1 for r in challenge.get('rejected_counterfactual_log', []) if r.get('status') == 'resolved')}) "
        "— 30-50 records ke baad gate ka saboot, hindsight warning",
        "",
        "## Asal paisay se pehle ki sharaait (RAMS)",
        f"- Paper trades kam az kam {gate['min_paper_trades']} "
        f"(abhi {s['closed_trades']})",
        f"- Profit factor kam az kam {gate['min_profit_factor']} "
        f"(abhi {s['profit_factor']}; Agent 3 ne 1.35 kaha tha, "
        "sakht 1.5 rakha hai)",
        f"- Net expectancy +{gate.get('min_expectancy_r', 0.15)}R se oopar "
        f"(abhi {s['expectancy_r']}R) — proof lock: 100-150 band trades "
        "(2-3 BTC regime samait) se pehle core parameters nahi badlay jayenge",
        f"- Max drawdown {gate['max_drawdown_pct']}% se kam "
        f"(abhi {s['max_drawdown_pct']}%)",
        "- Aakhri manzoori Chief ki; asal paisa tab hi jab Chief khud hukm dein.",
        "",
        "## Band shadow trades",
    ]
    if challenge["closed_trades"]:
        for trade in challenge["closed_trades"]:
            lines.append(
                f"- {trade['exit_at'][:16]} {trade['symbol']} "
                f"{trade['outcome']} {trade['pnl']:+.4f} USDT "
                f"({trade['exit_reason']}, score {trade['score']:.0f}, "
                f"regime {trade['regime']})")
    else:
        lines.append("- Abhi koi band shadow trade nahi.")
    lines.append("")
    lines.append("## Rejected / signal log (aakhri 10)")
    for rec in challenge.get("signal_log", [])[-10:]:
        lines.append(f"- {rec.get('at', '')[:16]} {rec.get('strategy')} "
                     f"{rec.get('symbol')} score {rec.get('score')} — "
                     f"{rec.get('reason')}")
    if not challenge.get("signal_log"):
        lines.append("- Abhi koi shadow signal darj nahi.")
    text = "\n".join(lines) + "\n"
    if getattr(args, "output", None):
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"Dream report likh di: {args.output}")
    else:
        print(text)
    return 0


def cmd_scalp_scan(args, fetcher=None, universe_fetcher=None,
                   live_fetcher=None, depth_fetcher=None) -> int:
    """Tez 1m/3m/5m scalp scan + 50x/100x leverage shadow hisaab.

    Dry-run default hai — koi ledger nahi badalti. --execute sirf
    alag leverage shadow ledger badalta hai; live 1,000 USDT aur
    10 USDT challenge ko haath nahi lagta. Asal order kabhi nahi.
    3m/5m band 1m candles se bantay hain (MEXC spot par 3m nahi).
    """
    config = _load_config(args.config)
    cfg = lcfg(config)
    scfg = cfg.get("scalp", {})
    ledger_path = getattr(args, "leverage_file", None) or str(
        REPO_ROOT / cfg.get("ledger_file", "data/leverage_experiment.json"))
    experiment = load_experiment(ledger_path, config)
    wallet_path = getattr(args, "wallet_file", None) or str(
        REPO_ROOT / wcfg(config).get("ledger_file", "data/wallet_20.json"))
    wallet = load_wallet(wallet_path, config)
    now = datetime.now(PKT)
    started = time.monotonic()
    print(f"Scalp scan 1m/3m/5m (leverage SHADOW) — "
          f"{now.strftime('%Y-%m-%d %H:%M PKT')} — sirf farzi paisa, "
          "asal order nahi, quick profit zamanat nahi")
    dcfg = config["dream"]
    symbols: list[str] = []
    for symbol in (dcfg["macro_filter"] + dcfg["core_coins"]
                   + dcfg["scout_coins"]):
        if symbol not in symbols:
            symbols.append(symbol)
    try:
        universe_info = (universe_fetcher or fetch_mexc_universe)(config)
        for cand in universe_info["candidates"]:
            if cand["symbol"] not in symbols:
                symbols.append(cand["symbol"])
        print(f"Universe {universe_info['universe_size']} coins, "
              f"candidate {len(universe_info['candidates'])}")
    except DataError as exc:
        print(f"Universe DATA FAIL — {exc} (watchlist scan jaari hai)")
    # Khuli trade ka symbol hamesha scan list mein pehle (exit miss
    # na ho — 2026-12-25 UCN/RIVER wala sabak)
    symbols = prioritize_open_symbols(
        symbols, experiment, int(scfg.get("max_symbols", 30)))
    if wallet.get("open_trade") and \
            wallet["open_trade"]["symbol"] not in symbols:
        symbols = [wallet["open_trade"]["symbol"]] + symbols
    fetch = fetcher or fetch_klines_with_fallback
    delay = float(dcfg.get("universe", {}).get(
        "request_delay_seconds", 0.05))

    def _fetch_1m(symbol):
        if delay > 0 and fetcher is None:
            time.sleep(delay)
        return fetch(symbol, config, min_bars=120,
                     exchange=getattr(args, "exchange", None),
                     interval="1m",
                     limit=int(scfg.get("klines_limit_1m", 300)))

    datasets: dict = {}
    errors: list[str] = []
    if fetcher is None and len(symbols) > 1:
        workers = max(1, min(12, int(dcfg.get("universe", {}).get(
            "fetch_workers", 6))))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {s: executor.submit(_fetch_1m, s) for s in symbols}
            for symbol in symbols:
                try:
                    datasets[symbol] = futures[symbol].result()
                except DataError as exc:
                    errors.append(f"{symbol}: {exc}")
    else:
        for symbol in symbols:
            try:
                datasets[symbol] = _fetch_1m(symbol)
            except DataError as exc:
                errors.append(f"{symbol}: {exc}")
    dropped = sum(ds.dropped_incomplete for ds in datasets.values())
    print(f"Band candles hi istemal hongi — incomplete 1m girayi: "
          f"{dropped} (lookahead mana hai) | scan coins {len(datasets)}")
    for err in errors:
        print(f"DATA FAIL — {err}")
    _exit_closed = []
    # Khuli shadow trades ka exit pehle (band 1m candles par)
    for key, sleeve in experiment["sleeves"].items():
        trade = sleeve.get("open_trade")
        if not trade:
            continue
        ds = datasets.get(trade["symbol"])
        if ds is None:
            print(f"{key} khuli {trade['symbol']}: data nahi, exit nahi parkha")
            continue
        if args.execute:
            closed = check_shadow_exit(experiment, key, ds.candles,
                                       config, now=now)
            if closed:
                _exit_closed.append((f"scalp_{key}", closed))
                print(f"{key} band: {closed['symbol']} "
                      f"{closed['outcome']} {closed['pnl']:+.4f} USDT "
                      f"({closed['exit_reason']}, costs "
                      f"{closed['costs']['total_cost']:.4f})")
            else:
                print(f"{key} khuli {trade['symbol']} entry "
                      f"{trade['entry']:.6f} stop {trade['stop']:.6f} "
                      f"liquidation {trade['liquidation_price']:.6f}")
        else:
            print(f"{key} khuli {trade['symbol']} entry "
                  f"{trade['entry']:.6f} stop {trade['stop']:.6f} "
                  f"liquidation {trade['liquidation_price']:.6f} "
                  "(dry-run, exit nahi likha)")
    # 20 dollar wallet khuli trade ka exit (alag ledger)
    if wallet.get("open_trade"):
        wtrade = wallet["open_trade"]
        ds = datasets.get(wtrade["symbol"])
        if ds is None:
            print(f"20$ wallet khuli {wtrade['symbol']}: data nahi, "
                  "exit nahi parkha")
        elif args.execute:
            wclosed = check_wallet_exit(wallet, ds.candles, config, now=now)
            if wclosed:
                _exit_closed.append(("wallet_20", wclosed))
                print(f"20$ wallet band: {wclosed['symbol']} "
                      f"{wclosed['direction']} {wclosed['outcome']} "
                      f"{wclosed['pnl']:+.4f} USDT ({wclosed['exit_reason']})")
            else:
                print(f"20$ wallet khuli {wtrade['symbol']} "
                      f"{wtrade.get('direction', 'long')} entry "
                      f"{wtrade['entry']:.6f} stop {wtrade['stop']:.6f} "
                      f"liquidation {wtrade['liquidation_price']:.6f}")
        else:
            print(f"20$ wallet khuli {wtrade['symbol']} "
                  f"{wtrade.get('direction', 'long')} (dry-run, exit "
                  "nahi likha)")
    signals = []
    for symbol in symbols:
        if symbol not in datasets:
            continue
        signal = scalp_signal(symbol, datasets[symbol], config)
        signals.append(signal)
        status = "SIGNAL" if signal["passed"] else "no"
        print(f"{symbol}: {status} {signal.get('direction', 'long')} "
              f"qeemat {signal['price']:.6f} "
              f"momentum5m {signal['momentum_5m_pct']}% volume "
              f"{signal['volume_ratio_5m']}x stop-faasa "
              f"{signal['stop_distance_pct']}%"
              + ("" if signal["passed"]
                 else " | " + "; ".join(signal["reasons"][:3])))
    passed = [s for s in signals if s["passed"]]
    funnel_rows = {s["symbol"]: {"symbol": s["symbol"],
                    "failed_trade_gates": [], "opened": False,
                    "daily_cap_blocked": False} for s in passed}
    print(f"Scalp signal: {len(passed)}/{len(signals)} coins par bana "
          f"(long {sum(1 for s in passed if s.get('direction') == 'long')} "
          f"short {sum(1 for s in passed if s.get('direction') == 'short')})")
    # Slippage diary (Chief 2026-12-31): passed shadow signal par
    # candle-close vs live farq sirf log; entry qeemat nahi badalti.
    _live_by_symbol = {}
    if passed and (fetcher is None or live_fetcher is not None):
        for sig in passed:
            try:
                live = (live_fetcher or fetch_live_price)(
                    sig["symbol"], config)
            except Exception:
                continue
            _live_by_symbol[sig["symbol"]] = live
            ds = datasets.get(sig["symbol"])
            last = ds.last if ds is not None else None
            _diary_record(
                "scalp_5m", sig["symbol"], sig.get("direction", "long"),
                5, sig["price"], live["price"],
                candle_close_at=(
                    datetime.fromtimestamp(
                        (int(last.open_time_ms) + 60_000) / 1000, tz=PKT)
                    if last is not None
                    and getattr(last, "open_time_ms", None) else None),
                live_at=live.get("fetched_at_pkt"),
                live_source=live.get("source"), stop=sig.get("stop"),
                entry=sig["price"], detail="scalp passed shadow signal")
    if args.execute:
        for _source, _closed in _exit_closed:
            _exit_diary_record(
                _source, _closed,
                live=_live_by_symbol.get(_closed.get("symbol")))
    # Chief hukm 2026-12-25: tries double (do exchanges), signal par
    # cross-exchange tasdeeq gate — farq zyada ho to reject.
    sources = config.get("exchange", {}).get("sources", ["mexc"])
    print(f"Total try is scan mein: {count_scan_tries(len(signals), 2)} "
          f"({len(signals)} coins x 2 exchanges mexc+binance; "
          f"sources {','.join(sources)})")
    if passed and fetcher is None:
        confirmed = []
        for sig in passed:
            check = cross_exchange_check(sig["symbol"], sig["price"],
                                         config)
            sig["cross_exchange"] = check
            sig["order_book_depth"] = _depth_capture(
                sig["symbol"], config, source="scalp_5m",
                direction=sig.get("direction"),
                timeframe_minutes=5, entry=sig.get("price"),
                candle_open_time_ms=sig.get("candle_open_time_ms"),
                notional=1000.0, depth_fetcher=depth_fetcher,
                execute=bool(args.execute))
            if args.execute:
                try:
                    from .cross_exchange_diary import record as _cross_record
                    _cross_record(
                        check, direction=sig.get("direction"),
                        timeframe_minutes=5, source="scalp_5m",
                        candle_open_time_ms=sig.get(
                            "candle_open_time_ms"))
                except Exception:
                    pass
            print(f"Cross-exchange {sig['symbol']}: {check['reason']} "
                  f"(confirm {check['confirm_source']} "
                  f"{check['confirm_price']})")
            if check["passed"]:
                confirmed.append(sig)
            elif sig["symbol"] in funnel_rows:
                funnel_rows[sig["symbol"]]["failed_trade_gates"].append("cross_ex")
        passed = confirmed
    # Seekhne wala loop (Chief hukm 2026-12-26): band trades ke
    # pattern scorecard se gate — nuqsan pattern block/aadha size,
    # jeet pattern tarjeeh (priority tartib). Scorecard har scan
    # taaza banta hai, is liye har band trade ke baad khud update.
    challenge_path = str(REPO_ROOT / config["dream"].get(
        "challenge_file", "data/challenge_10_to_100.json"))
    try:
        challenge = load_challenge(challenge_path, config)
    except Exception:
        challenge = {"closed_trades": []}
    learning = build_learning(challenge, experiment, wallet, config)
    print(learning["sabak_satar"])
    if passed:
        gated = []
        for sig in passed:
            gate = learning_gate(sig, learning["decisions"], config)
            sig["learning_gate"] = gate
            for reason in gate["reasons"]:
                print(f"Learning gate {sig['symbol']}: {reason}")
            if gate["action"] in ("block", "half_size") and sig["symbol"] in funnel_rows:
                _mom = abs(float(sig.get("momentum_5m_pct") or 0))
                _tag = ("momentum_lt_030" if _mom < 0.30 else
                        "volume_half" if gate["action"] == "half_size"
                        else "learning_block")
                funnel_rows[sig["symbol"]]["failed_trade_gates"].append(_tag)
            if gate["action"] == "block":
                print(f"Learning gate {sig['symbol']}: BLOCK — "
                      "trade nahi khulegi")
                continue
            if gate["action"] == "half_size":
                sig["learning_size_scale"] = 0.5
            gated.append(sig)
        passed = sorted(gated, key=lambda s: -s["learning_gate"]["priority"])
    if args.execute:
        scorecard_path = REPO_ROOT / config.get("learning", {}).get(
            "scorecard_file", "data/learning_scorecard.json")
        scorecard_path.write_text(json.dumps(
            {k: learning[k] for k in
             ("total", "lessons", "scorecard", "decisions",
              "sabak_satar")}, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
    # Har signal par dono leverage ka hisaab saaf dikhao
    example = passed[0] if passed else (signals[0] if signals else None)
    if example and example.get("stop"):
        print(f"Leverage hisaab misaal ({example['symbol']} entry "
              f"{example['price']:.6f} stop {example['stop']:.6f} "
              f"target {example['target']:.6f}):")
        for key, sleeve in sorted(experiment["sleeves"].items()):
            plan = leverage_plan(example, float(sleeve["balance"]),
                                 float(sleeve["leverage"]), config)
            print(f"  {key}: margin {plan['margin']:.4f} notional "
                  f"{plan['notional']:.2f} liquidation "
                  f"{plan['liquidation_price']:.6f} "
                  f"({plan['liquidation_distance_pct']:.3f}% neechay) "
                  f"costs {plan['costs']['total_cost']:.4f} USDT "
                  f"(margin ka {plan['costs']['total_cost_margin_pct']}%) "
                  f"target par net {plan['net_if_target']:+.4f} stop par "
                  f"net {plan['net_if_stop']:+.4f} liquidation par "
                  f"{plan['net_if_liquidation']:+.4f} | eligible "
                  f"{plan['eligible']}"
                  + ("" if plan["eligible"]
                     else " | " + "; ".join(plan["reasons"])))
    if passed and not scalp_entries_enabled(config):
        # Reset 2026-12-27: 5m scalp entry band, sirf observation.
        # Khuli trades ka exit oopar parkha ja chuka hai.
        for sig in passed:
            sig["strategy"] = "scalp_5m"
            check = entry_checklist(sig, learning["trades"], config,
                                    now=now)
            print(f"Observation {sig['symbol']} {sig.get('direction')} "
                  f"5m signal — entry band: "
                  + "; ".join(check["blocks"][:2]))
        if args.execute:
            save_experiment(ledger_path, experiment)
            save_wallet(wallet_path, wallet)
        passed = []
    if passed:
        chosen = passed[0]
        if args.execute:
            opened, skipped = open_first_eligible_signal(
                experiment, passed, config, now=now)
            for item in skipped:
                print(f"Signal skip {item['symbol']}: "
                      + "; ".join(item["reasons"]))
            if opened:
                for item in opened:
                    print(f"Shadow trade khuli {item['sleeve']}: "
                          f"{item['symbol']} margin {item['margin']:.4f} "
                          f"notional {item['notional']:.2f} liquidation "
                          f"{item['liquidation_price']:.6f}")
            else:
                print("Signal bana lekin koi sleeve eligible nahi "
                      "(gate/hadd/khuli trade) — trade nahi khuli.")
            save_experiment(ledger_path, experiment)
            # 20 dollar wallet: pehla eligible signal, ticket fixed 20
            # (aadha-size pattern wallet mein skip — ticket fixed hai,
            # aadha ticket Chief ke 20 dollar hukm ke khilaf hoga)
            for sig in passed:
                if sig.get("learning_size_scale", 1.0) < 1.0:
                    print(f"20$ wallet skip {sig['symbol']}: "
                          "aadha-size pattern, ticket fixed hai")
                    continue
                wopened = open_wallet_trade(wallet, sig, config, now=now)
                if wopened:
                    print(f"20$ wallet trade khuli: {wopened['symbol']} "
                          f"{wopened['direction']} margin "
                          f"{wopened['margin']:.2f} notional "
                          f"{wopened['notional']:.2f} liquidation "
                          f"{wopened['liquidation_price']:.6f}")
                    break
            save_wallet(wallet_path, wallet)
        else:
            print(f"DRY-RUN: {chosen['symbol']} signal hai, --execute "
                  "hota to shadow trade khulti; koi ledger nahi badli.")
    elif args.execute:
        save_experiment(ledger_path, experiment)
        save_wallet(wallet_path, wallet)
    for _sym, _row in funnel_rows.items():
        _sig = next((x for x in signals if x["symbol"] == _sym), None)
        if _sig and _sig.get("stop") and _sig.get("target"):
            try:
                _plan = leverage_plan(_sig, 10.0, 50.0, config)
                if any("round-trip" in r for r in _plan["reasons"]):
                    _row["failed_trade_gates"].append("cost_lt_5x")
            except Exception:
                pass
        _row["opened"] = any(
            (sl.get("open_trade") or {}).get("symbol") == _sym
            for sl in experiment["sleeves"].values()) or (
            (wallet.get("open_trade") or {}).get("symbol") == _sym)
        if not _row["failed_trade_gates"] and not _row["opened"]:
            _row["daily_cap_blocked"] = bool(args.execute)
    print(gate_funnel(list(funnel_rows.values()))["line"])
    for key in sorted(experiment["sleeves"]):
        s = sleeve_stats(experiment["sleeves"][key], config=config)
        print(f"{key}: balance {s['balance']:.4f} USDT band "
              f"{s['closed_trades']} win {s['win']} lose {s['lose']} "
              f"liquidation {s['liquidation']} aaj net "
              f"{s['day_pnl_after_fees']:+.4f} haalat "
              f"{'zinda' if s['alive'] else 'KHATAM'}")
    print(wallet_hourly_line(wallet))
    print(f"Scan waqt: {time.monotonic() - started:.1f} second")
    return 0


def cmd_leverage_report(args) -> int:
    config = _load_config(args.config)
    cfg = lcfg(config)
    ledger_path = getattr(args, "leverage_file", None) or str(
        REPO_ROOT / cfg.get("ledger_file", "data/leverage_experiment.json"))
    experiment = load_experiment(ledger_path, config)
    text = render_leverage_report(experiment, config)
    if getattr(args, "output", None):
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"Leverage report likh di: {args.output}")
    else:
        print(text)
    return 0


def cmd_inverse_report(args) -> int:
    """Har band trade ka ulta post-mortem asal candle data se."""
    config = _load_config(args.config)
    cfg = lcfg(config)
    ledger_path = getattr(args, "leverage_file", None) or str(
        REPO_ROOT / cfg.get("ledger_file", "data/leverage_experiment.json"))
    experiment = load_experiment(ledger_path, config)
    challenge_path = getattr(args, "challenge_file", None) or str(
        REPO_ROOT / config["dream"].get(
            "challenge_file", "data/challenge_10_to_100.json"))
    challenge = load_challenge(challenge_path, config)
    analysis = analyze_inverse(challenge, experiment, config)
    text = render_inverse_report(analysis)
    out_json = getattr(args, "json_output", None) or str(
        REPO_ROOT / "data" / "inverse_postmortem.json")
    Path(out_json).write_text(
        json.dumps(analysis, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    if getattr(args, "output", None):
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"Ulta report likh di: {args.output} | hisaab JSON: {out_json}")
    print(text)
    return 0


def cmd_wallet_report(args) -> int:
    config = _load_config(args.config)
    wallet_path = getattr(args, "wallet_file", None) or str(
        REPO_ROOT / wcfg(config).get("ledger_file", "data/wallet_20.json"))
    wallet = load_wallet(wallet_path, config)
    s = wallet_stats(wallet)
    print("# 20 Dollar Ticket Wallet (shadow, farzi paisa)")
    print(f"Shuru {s['initial_capital']:.2f} USDT | ab "
          f"{s['balance']:.4f} | profit {s['profit']:+.4f} USDT | "
          f"ticket {s['ticket_margin']:.0f} margin {s['leverage']}x")
    print(wallet_hourly_line(wallet))
    print(f"Long: band {s['by_direction']['long']['closed']} win "
          f"{s['by_direction']['long']['win']} lose "
          f"{s['by_direction']['long']['lose']} pnl "
          f"{s['by_direction']['long']['pnl']:+.4f} | Short: band "
          f"{s['by_direction']['short']['closed']} win "
          f"{s['by_direction']['short']['win']} lose "
          f"{s['by_direction']['short']['lose']} pnl "
          f"{s['by_direction']['short']['pnl']:+.4f} | kul costs "
          f"{s['total_costs']:.4f}")
    return 0


def cmd_learning_report(args) -> int:
    """Ghaltiyon se sabak + pattern scorecard exact report."""
    config = _load_config(args.config)
    cfg = lcfg(config)
    experiment = load_experiment(
        getattr(args, "leverage_file", None) or str(
            REPO_ROOT / cfg.get("ledger_file",
                                "data/leverage_experiment.json")), config)
    wallet = load_wallet(
        getattr(args, "wallet_file", None) or str(
            REPO_ROOT / wcfg(config).get("ledger_file",
                                         "data/wallet_20.json")), config)
    challenge = load_challenge(
        getattr(args, "challenge_file", None) or str(
            REPO_ROOT / config["dream"].get(
                "challenge_file", "data/challenge_10_to_100.json")), config)
    learning = build_learning(challenge, experiment, wallet, config)
    scorecard_path = REPO_ROOT / config.get("learning", {}).get(
        "scorecard_file", "data/learning_scorecard.json")
    scorecard_path.write_text(json.dumps(
        {k: learning[k] for k in
         ("total", "lessons", "scorecard", "decisions", "sabak_satar")},
        ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(render_learning_report(learning))
    return 0

def _candle_dicts(ds, symbol):
    return [{"symbol": symbol, "open_time_ms": c.open_time_ms,
             "open": c.open, "high": c.high, "low": c.low,
             "close": c.close, "volume": c.volume}
            for c in ds.candles]


def cmd_cohort_scan(args, fetcher=None, live_fetcher=None,
                    depth_fetcher=None) -> int:
    """15m/30m/1H rotation cohort + daily 10->100, sirf farzi.

    Rotation waqt PKT se tay hai: 2026-12-27 13:00 PKT 15m,
    14:00 30m, 15:00 1H, phir dohrao. Hourly cron yehi command
    chalaye, timeframe khud sahi chuna jayega. Entry report mein
    timeframe lazmi likha jata hai. Dry-run default.
    """
    config = _load_config(args.config)
    cfg = rcfg(config)
    now = datetime.now(PKT)
    tf = timeframe_for_time(now, config)
    print(f"Cohort scan — {now.strftime('%Y-%m-%d %H:%M PKT')} — "
          "sirf farzi paisa, asal order nahi")
    for row in rotation_schedule(now, hours=3, config=config):
        print(f"  tartib {row['at_pkt']}: {row['label']}")
    cohorts_path = str(REPO_ROOT / cfg.get("cohort_file",
                                           "data/cohorts.json"))
    daily_path = str(REPO_ROOT / cfg.get("daily_target_file",
                                         "data/daily_target.json"))
    cohorts = load_cohorts(cohorts_path, config)
    daily = load_daily_target(daily_path)
    sympathy_path = str(REPO_ROOT / cfg.get("sympathy_file", "data/sympathy.json"))
    sympathy = load_sympathy(sympathy_path)
    fetch = fetcher or fetch_klines_with_fallback

    def fetch_tf(symbol, minutes):
        ds = fetch(symbol, config, min_bars=220, interval=f"{minutes}m",
                   limit=320)
        return _candle_dicts(ds, symbol)

    _exit_closed = []
    # Khuli trades ka exit pehle, har cohort apnay timeframe par
    for minutes in ROTATION:
        cohort = cohorts["cohorts"][f"{minutes}m"]
        trade = cohort.get("open_trade")
        if not trade:
            continue
        try:
            candles = fetch_tf(trade["symbol"], minutes)
        except DataError as exc:
            print(f"{minutes}m khuli {trade['symbol']}: data nahi ({exc})")
            continue
        if args.execute:
            closed = check_cohort_exit(cohorts, minutes, candles, now=now)
            if closed:
                _exit_closed.append((f"cohort_{minutes}m", closed))
                print(f"EXIT {minutes}m {closed['symbol']} "
                      f"{closed['direction']} entry {closed['entry']:.6f} "
                      f"exit {closed['exit']:.6f} {closed['outcome']} "
                      f"margin {closed.get('margin', 20):.2f} "
                      f"{closed.get('leverage', 5):.0f}x gross "
                      f"{closed['gross_pnl']:+.4f} costs "
                      f"{closed['costs']:.4f} net {closed['pnl']:+.4f} "
                      f"USDT ({closed['exit_reason']})")
            else:
                print(f"{minutes}m khuli {trade['symbol']} "
                      f"{trade['direction']} entry {trade['entry']:.6f}")
    for day in daily["days"].values():
        trade = day.get("open_trade")
        if not trade:
            continue
        minutes = int(trade["timeframe_minutes"])
        try:
            candles = fetch_tf(trade["symbol"], minutes)
        except DataError as exc:
            print(f"Daily khuli {trade['symbol']}: data nahi ({exc})")
            continue
        if args.execute:
            closed = check_daily_exit(daily, candles, now=now)
            if closed:
                _exit_closed.append(("daily_target", closed))
                print(f"EXIT daily {minutes}m {closed['symbol']} "
                      f"{closed['direction']} {closed['outcome']} "
                      f"net {closed['pnl']:+.4f} USDT, din balance "
                      f"{closed['day_balance_after']:.4f} haalat "
                      f"{closed['day_status']}")
    sym_trade = sympathy.get("open_trade")
    if sym_trade and args.execute:
        try:
            sym_candles = fetch_tf(sym_trade["symbol"], int(sym_trade["timeframe_minutes"]))
            sym_closed = sympathy_check_exit(sympathy, sym_candles, now=now)
            if sym_closed:
                _exit_closed.append(("sympathy", sym_closed))
                print(f"EXIT sympathy {sym_closed['timeframe_minutes']}m {sym_closed['symbol']} {sym_closed['direction']} {sym_closed['outcome']} margin {sym_closed.get('margin',20):.2f} {sym_closed.get('leverage',5):.0f}x net {sym_closed['pnl']:+.4f} USDT ({sym_closed['exit_reason']})")
        except DataError as exc:
            print(f"Sympathy khuli {sym_trade['symbol']}: data nahi ({exc})")
    if tf is None:
        print("Cohort trial abhi shuru nahi — pehla ghanta "
              "2026-12-27 13:00 PKT 15m hai. Koi entry nahi.")
        if args.execute:
            for _source, _closed in _exit_closed:
                _exit_diary_record(_source, _closed, live=None)
            save_cohorts(cohorts_path, cohorts)
            save_daily_target(daily_path, daily)
            save_sympathy(sympathy_path, sympathy)
        print(cohort_line(cohorts))
        print(daily_line(daily, now))
        return 0
    print(f"Is ghantay ka cohort: {tf}m")
    # Checklist ke liye purani band trades (sab ledgers)
    experiment = load_experiment(
        str(REPO_ROOT / lcfg(config).get(
            "ledger_file", "data/leverage_experiment.json")), config)
    wallet = load_wallet(
        str(REPO_ROOT / wcfg(config).get(
            "ledger_file", "data/wallet_20.json")), config)
    challenge = load_challenge(
        str(REPO_ROOT / config["dream"].get(
            "challenge_file", "data/challenge_10_to_100.json")), config)
    learning = build_learning(challenge, experiment, wallet, config)
    closed_all = list(learning["trades"])
    for cohort in cohorts["cohorts"].values():
        closed_all += cohort["closed_trades"]
    for day in daily["days"].values():
        closed_all += day["closed_trades"]
    gate = profit_gate(cohorts["cohorts"][f"{tf}m"]["closed_trades"],
                       config, label=f"{tf}m cohort")
    print(gate["reason"])
    signals = []
    # Per-gate rejection counter (Chief haan): sirf read-only
    # tashkhees, entry/exit/sizing/gate hadd nahi badalti.
    gate_counts: dict = {}
    six_events = []
    candles_by_symbol = {}
    live_by_symbol = {}
    gate_coins = 0
    gate_data_fail = 0
    for symbol in cfg.get("coins", []):
        gate_coins += 1
        _fetch_started = datetime.now(PKT)
        try:
            candles = fetch_tf(symbol, tf)
        except DataError as exc:
            gate_data_fail += 1
            print(f"{symbol} {tf}m DATA FAIL — {exc}")
            continue
        _fetch_finished = datetime.now(PKT)
        candles_by_symbol[symbol] = candles
        indicators = _indicators(candles)
        i = len(candles) - 1
        # Chief faisla 2026-12-29 10:26 PKT: signal band candles
        # se, entry LIVE ticker qeemat par. Live na mile to is
        # coin ki entry band, purani close kabhi nahi.
        _live_started = datetime.now(PKT)
        try:
            live = (live_fetcher or fetch_live_price)(symbol, config)
        except Exception as exc:
            gate_data_fail += 1
            print(f"{symbol} {tf}m LIVE QEEMAT FAIL — entry band: {exc}")
            continue
        _live_finished = datetime.now(PKT)
        live_by_symbol[symbol] = live
        merge_gate_counts(gate_counts, gate_rejection_counts(
            candles, indicators, i, tf, config,
            entry_override=float(live["price"])))
        # 6 diary pack (Chief 2027-01-02): sirf record, qaida
        # nahi badalta. Execute par hi log, dedupe slot par.
        cands = None
        try:
            cands = candidate_diagnostics(
                candles, indicators, i, tf, config,
                entry_override=float(live["price"]))
            open_ms = candles[-1].get("open_time_ms")
            close_at = datetime.fromtimestamp(
                (int(open_ms) + tf * 60_000) / 1000, tz=PKT) \
                if open_ms else None
            live_at = None
            if live.get("fetched_at_pkt"):
                live_at = datetime.fromisoformat(
                    str(live["fetched_at_pkt"]))
                if live_at.tzinfo is None:
                    live_at = live_at.replace(tzinfo=PKT)
            six_events.append({
                "kind": "cohort_check", "paper_only": True,
                "slot_pkt": now.replace(minute=0, second=0,
                                        microsecond=0).isoformat(),
                # Claude CFO 2027-01-02 17:05: key asal parkhi
                # gayi candle ke close se, ghante walay slot se
                # nahi (16:31 ki 15m candle 16:30 close hai).
                "signal_bar_close_at": close_at.isoformat()
                if close_at else None,
                "candle_open_time_ms": open_ms,
                "at_pkt": now.isoformat(), "symbol": symbol,
                "timeframe_minutes": tf,
                "volume_ratio": cands[0].get("volume_ratio")
                if cands else None,
                "live_price": float(live["price"]),
                "live_source": live.get("source"),
                "candle_age_seconds": round(
                    (now - close_at).total_seconds(), 1)
                if close_at else None,
                "live_minus_candle_close_seconds": round(
                    (live_at - close_at).total_seconds(), 1)
                if live_at and close_at else None,
                "candidates": cands, "entry_hui": False,
            })
        except Exception:
            pass
        sig = signal_at(candles, indicators, i, tf, config,
                        entry_override=float(live["price"]))
        _gate_decided = datetime.now(PKT)
        # Latency capture (Gemini HAAN 2027-01-02 14:01): sirf
        # local timestamps reuse, extra API call nahi, 120s hadd
        # barqarar. Har check log, signal par trade se juray ga.
        _latency_event = None
        try:
            from .latency_capture import build_event as _lat_build
            _latency_event = _lat_build(
                symbol=symbol, timeframe_minutes=tf,
                candle_open_time_ms=candles[-1].get("open_time_ms"),
                candle_close_price=candles[-1].get("close"),
                scan_started_at=now,
                fetch_started_at=_fetch_started,
                fetch_finished_at=_fetch_finished,
                live_started_at=_live_started,
                live_finished_at=_live_finished,
                live_price=live.get("price"),
                live_source=live.get("source"),
                gate_decided_at=_gate_decided,
                direction=(sig or {}).get("direction"),
                signal_hui=bool(sig),
                entry=(sig or {}).get("entry"))
            _latency_record(_latency_event,
                            execute=bool(args.execute))
        except Exception:
            _latency_event = None
        try:
            from .volume_baseline_audit import build_event as _vb_build
            _volume_baseline_record(_vb_build(
                symbol=symbol, timeframe_minutes=tf,
                candle_open_time_ms=candles[-1].get("open_time_ms"),
                indicator=indicators[i], signal_hui=bool(sig)),
                execute=bool(args.execute))
        except Exception: pass
        # Tamam-gates vector (Gemini HAAN 2027-01-02 16:01):
        # candidate_diagnostics reuse, extra API call nahi,
        # missing/NaN alag, live short-circuit qaida wohi.
        try:
            from .gate_vector_capture import build_event as _gv_build
            _gate_vector_record(_gv_build(
                symbol=symbol, timeframe_minutes=tf,
                candle_open_time_ms=candles[-1].get("open_time_ms"),
                candidates=cands, indicator=indicators[i],
                signal_hui=bool(sig)),
                execute=bool(args.execute))
        except Exception: pass
        if sig:
            sig["latency_capture"] = _latency_event
            sig["symbol"] = symbol
            sig["entry_price_basis"] = "live_ticker"
            sig["entry_price_source"] = live.get("source")
            sig["entry_price_at_pkt"] = live.get("fetched_at_pkt")
            sig["order_book_depth"] = _depth_capture(
                symbol, config, source=f"cohort_{tf}m",
                direction=sig["direction"], timeframe_minutes=tf,
                entry=sig["entry"],
                candle_open_time_ms=candles[-1].get("open_time_ms"),
                notional=500.0, depth_fetcher=depth_fetcher,
                execute=bool(args.execute))
            _diary_record(
                f"cohort_{tf}m", symbol, sig["direction"], tf,
                candles[-1]["close"], live["price"],
                candle_open_time_ms=candles[-1].get("open_time_ms"),
                live_at=live.get("fetched_at_pkt"),
                live_source=live.get("source"), stop=sig.get("stop"),
                entry=sig.get("entry"), detail="cohort shadow signal")
            signals.append(sig)
            print(f"SIGNAL {tf}m {symbol} {sig['direction']} entry "
                  f"{sig['entry']:.6f} stop {sig['stop']:.6f} target "
                  f"{sig['target']:.6f} volume {sig['volume_ratio']}x "
                  f"RSI {sig['rsi']} live-qeemat {sig['entry_price_source']} {sig['entry_price_at_pkt']}")
    print(gate_rejection_line(tf, gate_coins, gate_data_fail,
                              gate_counts))
    if args.execute:
        for _source, _closed in _exit_closed:
            _exit_diary_record(
                _source, _closed,
                live=live_by_symbol.get(_closed.get("symbol")))
    if args.execute:
        try:
            from .six_diary_pack import record_scan_event
            signal_symbols = {s.get("symbol") for s in signals}
            for ev in six_events:
                ev["entry_hui"] = ev["symbol"] in signal_symbols
                record_scan_event(ev)
        except Exception:
            pass
    # Sympathy tareeqa (Chief 2026-12-28): finder alag, verifier
    # alag. Entry sirf maujooda gates + checklist pass par.
    sym_found = sympathy_find(candles_by_symbol, tf, config)
    sym_decisions = []
    for cand in sym_found["candidates"]:
        verdict = sympathy_verify(cand, candles_by_symbol[cand["symbol"]], closed_all, config, now=now, live_price=live_by_symbol.get(cand["symbol"]))
        sym_decisions.append({"candidate": cand, **verdict})
        print(f"SYMPATHY {tf}m leader {cand['leader']} {cand['leader_move_pct']:+.2f}% related {cand['symbol']} move {cand['candidate_move_pct']:+.2f}% corr {cand['correlation']:.2f} lag {cand['lag_pct']:.2f}% verifier {'APPROVED' if verdict['approved'] else 'REJECT: ' + '; '.join(verdict['reasons'][:2])}")
    if args.execute:
        sympathy_record(sympathy, sym_found, sym_decisions, tf, now=now)
        for dec in sym_decisions:
            if dec["approved"]:
                dec["signal"]["order_book_depth"] = _depth_capture(
                    dec["candidate"]["symbol"], config,
                    source="sympathy",
                    direction=dec["signal"].get("direction"),
                    timeframe_minutes=tf,
                    entry=dec["signal"].get("entry"),
                    candle_open_time_ms=dec["candidate"].get(
                        "decision_candle_open_time_ms"),
                    notional=500.0, depth_fetcher=depth_fetcher,
                    execute=True)
                sym_opened = sympathy_open(sympathy, dec["candidate"], dec["signal"], now=now)
                if sym_opened:
                    print(f"ENTRY sympathy {tf}m {sym_opened['symbol']} {sym_opened['direction']} entry {sym_opened['entry']:.6f} leader {sym_opened['leader']} margin {sym_opened['margin']:.2f} {sym_opened['leverage']:.0f}x notional {sym_opened['notional']:.2f}")
                break
    print(sympathy_line(sympathy, sym_found, sym_decisions))
    for dec in sym_decisions:
        cand = dec["candidate"]
        live = live_by_symbol.get(cand["symbol"])
        candles = candles_by_symbol.get(cand["symbol"]) or []
        if live and candles:
            _diary_record(
                "sympathy", cand["symbol"], cand["direction"], tf,
                candles[-1]["close"], live["price"],
                candle_open_time_ms=candles[-1].get("open_time_ms"),
                live_at=live.get("fetched_at_pkt"),
                live_source=live.get("source"),
                stop=(dec.get("signal") or {}).get("stop"),
                entry=(dec.get("signal") or {}).get("entry"),
                detail="sympathy candidate shadow signal")
    danger_path=str(REPO_ROOT/"data"/"danger_skills.json"); danger=load_danger(danger_path)
    _danger_closed_before=len(danger.get("closed_trades",[]))
    danger,danger_found,danger_opened=danger_scan(candles_by_symbol,tf,danger,now=now,live_prices=live_by_symbol)
    if len(danger.get("closed_trades",[]))>_danger_closed_before:
        _dc=danger["closed_trades"][-1]
        if args.execute:
            _exit_diary_record(
                f"danger_{_dc.get('skill')}", _dc,
                live=live_by_symbol.get(_dc.get("symbol")))
        print(f"EXIT danger-skill {_dc['timeframe_minutes']}m {_dc['symbol']} {_dc['direction']} {_dc['outcome']} margin {_dc.get('margin',20):.2f} {_dc.get('leverage',5):.0f}x gross {_dc['gross_pnl']:+.4f} costs {_dc['costs']:.4f} net {_dc['pnl']:+.4f} USDT ({_dc['exit_reason']})")
    for found in danger_found:
        candles = candles_by_symbol.get(found["symbol"]) or []
        # Danger signal aakhri band candle par banta hai (fetch
        # incomplete gira deta hai); pehli candle par banana signal
        # ek candle purana kar deta tha (Claude CFO 2027-01-01).
        signal_candle = candles[-1] if candles else None
        if found.get("decision_price") and signal_candle:
            _diary_record(
                f"danger_{found['skill']}", found["symbol"],
                found["direction"], tf, signal_candle["close"],
                found["decision_price"],
                candle_open_time_ms=signal_candle.get("open_time_ms"),
                live_at=found.get("entry_price_at_pkt"),
                live_source=found.get("entry_price_source"),
                stop=(found["decision_price"]
                      - (1 if found["direction"] == "long" else -1)
                      * float(found.get("stop_dist") or 0)),
                entry=found["decision_price"],
                detail="danger skill shadow signal")
    if args.execute:
        # Market breadth diary: candidate/entry snapshot sirf asal
        # execute scan par darj, dry-run par nahi. Sirf report hai,
        # fail ho to scan/entry par koi asar nahi.
        try:
            from .market_breadth import record_event as _breadth_record
            for found in danger_found:
                _breadth_record("candidate", found,
                                found.get("market_breadth"), now=now)
            if danger_opened:
                _breadth_record("entry", danger_opened,
                                danger_opened.get("market_breadth"),
                                now=now)
        except Exception:
            pass
    if args.execute:
        for found in danger_found:
            if found.get("decision_price"):
                found["order_book_depth"] = _depth_capture(
                    found["symbol"], config,
                    source=f"danger_{found['skill']}",
                    direction=found.get("direction"),
                    timeframe_minutes=tf,
                    entry=found.get("decision_price"),
                    candle_open_time_ms=None, notional=500.0,
                    depth_fetcher=depth_fetcher, execute=True)
        if danger_opened:
            _match = next((f for f in danger_found
                           if f["symbol"] == danger_opened["symbol"]
                           and f["skill"] == danger_opened["skill"]),
                          None)
            if _match is not None:
                danger_opened["order_book_depth"] = _match.get(
                    "order_book_depth")
    if danger_opened:
        try:
            from .market_breadth import breadth_alignment as _align
            danger_opened.update(_align(
                danger_opened.get("direction"),
                danger_opened.get("market_breadth") or {}))
        except Exception:
            pass
    if danger_opened: print(f"ENTRY danger-skill {tf}m {danger_opened['symbol']} {danger_opened['direction']} {danger_opened['skill']} entry {danger_opened['entry']:.6f} margin {danger_opened['margin']:.2f} {danger_opened['leverage']:.0f}x notional {danger_opened['notional']:.2f} shadow farzi")
    print(danger_line(danger,danger_found))
    if args.execute: save_danger(danger_path,danger)
    portfolio=sync_portfolio(load_portfolio(),danger,now=now); print(portfolio_line(portfolio))
    if args.execute: save_portfolio(portfolio)
    if not signals:
        print(f"Is ghantay {tf}m koi entry nahi — sakht gates "
              "(trend/pullback/volume>=3/cost cap) pass nahi huay.")
    elif not gate["allowed"]:
        print(f"{tf}m cohort profit gate par band hai — entry nahi.")
    elif args.execute:
        for sig in signals:
            opened = open_cohort_trade(cohorts, sig, closed_all,
                                       config, now=now)
            if opened:
                print(f"ENTRY {tf}m {opened['symbol']} "
                      f"{opened['direction']} entry "
                      f"{opened['entry']:.6f} stop {opened['stop']:.6f} "
                      f"target {opened['target']:.6f} margin "
                      f"{opened['margin']:.2f} {opened['leverage']:.0f}x "
                      f"notional {opened['notional']:.2f} "
                      f"wajah trend+pullback reclaim volume>=3")
                # Daily-target wohi signal, alag ledger/ginti
                dopened = open_daily_trade(daily, sig, closed_all,
                                           config, now=now)
                if dopened:
                    print(f"ENTRY daily {tf}m {dopened['symbol']} "
                          f"{dopened['direction']} entry "
                          f"{dopened['entry']:.6f} margin "
                          f"{dopened['margin']:.4f} 20x target din "
                          "100 par out")
                break
            else:
                log = cohorts["cohorts"][f"{tf}m"]["signal_log"][-1]
                print(f"{tf}m {sig['symbol']} entry block: "
                      + "; ".join(log["reasons"][:3]))
    else:
        print(f"DRY-RUN: {len(signals)} signal {tf}m, --execute hota "
              "to cohort trade khulti; koi ledger nahi badli.")
    if args.execute:
        save_cohorts(cohorts_path, cohorts)
        save_daily_target(daily_path, daily)
        save_sympathy(sympathy_path, sympathy)
        try:
            # 21:01 funding accrual: mojooda funding diary mein
            # merge, extra API call nahi, fail ho to scan nahi
            # rukta. Rate scan mein na ho to estimate flag.
            from .ten_diary_pack import (
                capture_exposure_risk, capture_open_funding)
            capture_open_funding(now=now)
            # 23:01 ek-simt exposure risk: open-set badlay par
            # snapshot event, extra API call zero.
            capture_exposure_risk(now=now)
        except Exception:
            pass
    print(cohort_line(cohorts))
    print(daily_line(daily, now))
    return 0


def cmd_reset_report(args) -> int:
    """Reset haalat: rotation, cohort ginti, daily, backtest gate."""
    config = _load_config(args.config)
    cfg = rcfg(config)
    now = datetime.now(PKT)
    print(f"# Best-of-Best Reset — {now.strftime('%Y-%m-%d %H:%M PKT')}")
    print("5m scalp entry: "
          + ("ON" if scalp_entries_enabled(config)
             else "BAND (sirf observation)"))
    for row in rotation_schedule(now, hours=6, config=config):
        print(f"  {row['at_pkt']}: {row['label']}")
    cohorts = load_cohorts(
        str(REPO_ROOT / cfg.get("cohort_file", "data/cohorts.json")),
        config)
    daily = load_daily_target(
        str(REPO_ROOT / cfg.get("daily_target_file",
                                "data/daily_target.json")))
    print(cohort_line(cohorts))
    print(daily_line(daily, now))
    bt_path = REPO_ROOT / cfg.get("backtest_file",
                                  "data/reset_backtest.json")
    if bt_path.exists():
        bt = json.loads(bt_path.read_text(encoding="utf-8"))
        for key, row in bt.get("per_timeframe", {}).items():
            f, o, g = row["full"], row["out_of_sample"], row["gate"]
            print(f"Backtest {key}: band {f['closed']} win {f['win']} "
                  f"lose {f['lose']} gross {f['gross_pnl']:+.4f} "
                  f"costs {f['costs']:.4f} net {f['net_pnl']:+.4f} "
                  f"GrossPF {f['gross_profit_factor']} NetPF "
                  f"{f['net_profit_factor']} expectancy "
                  f"{f['expectancy']:+.4f} DD {f['max_drawdown_usdt']} | "
                  f"OOS band {o['closed']} GrossPF "
                  f"{o['gross_profit_factor']} NetPF "
                  f"{o['net_profit_factor']} | gate "
                  f"{'PASS' if g['passed'] else 'FAIL: ' + '; '.join(g['reasons'])}")
    else:
        print("Backtest file nahi mili — gate natija maloom nahi.")
    return 0


def cmd_trader_library(args) -> int:
    """Trader library haalat: ginti, sabak checklist, source jaanch."""
    from .trader_library import LIBRARY_RULES, library_stats, load_library
    data = load_library()
    s = library_stats(data)
    print(f"Trader library: kul {s['traders']} trader, case source "
          f"ke saath {s['cases_with_source']}, not-public "
          f"{s['not_public']} — sirf public sources, andaza nahi")
    for rule in LIBRARY_RULES:
        print(f"  sabak: {rule['label']} "
              f"({', '.join(rule['traders'][:3])}...)")
    print("Har cohort entry par ye checklist pass/fail log hoti hai; "
          "hard fail entry block karta hai.")
    return 0


def cmd_trader_strategies(args) -> int:
    """One-by-one trader strategy test + 1000->10000 hisaab."""
    import json as _json
    from .trader_strategies import ensure_paper_account
    account = ensure_paper_account()
    print(f"Naya paper hisaab: balance {account['balance']:.4f} / "
          f"target {account['target_balance']:.0f} farzi USDT, "
          f"band {len(account['closed_trades'])}, default "
          f"{account['default_strategy']} — purani ginti alag mehfooz")
    path = REPO_ROOT / "data" / "trader_strategy_backtest.json"
    if not path.exists():
        print("Backtest file nahi hai — pehle trader_strategies chalao")
        return 0
    r = _json.loads(path.read_text(encoding="utf-8"))
    for key in r["ranking_15m_expectancy"]:
        s = r["strategies"][key]
        f = s["per_timeframe"]["15m"]["full"]
        g = s["per_timeframe"]["60m"]["full"]
        print(f"  {s['trader']}: 15m band {f['closed']} win {f['win']} "
              f"lose {f['lose']} net {f['net_pnl']:+.4f} | 60m band "
              f"{g['closed']} win {g['win']} lose {g['lose']} net "
              f"{g['net_pnl']:+.4f} | gate "
              f"{s['per_timeframe']['15m']['gate']['passed']}/"
              f"{s['per_timeframe']['60m']['gate']['passed']}")
    return 0


def cmd_exchange_health(args) -> int:
    """Exchange health scoreboard: ghantay-war timeout/data_fail ginti.

    Sirf jaanch/report hai; koi gate ya trade qaida nahi badalta.
    Snapshot docs/library/exchange-health.json mein likha jata hai
    taake mobile dashboard wahi parhay.
    """
    from .exchange_health import report_lines, write_snapshot
    board = write_snapshot()
    for line in report_lines(board):
        print(line)
    print("Snapshot: docs/library/exchange-health.json "
          "(dashboard par Exchange Health hissa)")
    return 0


def cmd_slippage_diary(args) -> int:
    """Slippage diary: candle-close vs live farq, sirf report."""
    from .slippage_diary import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/slippage-diary.json "
          "(dashboard par Slippage Diary hissa)")
    return 0


def cmd_session_diary(args) -> int:
    """Session/time-of-day diary: band trade waqt ginti, sirf report."""
    from .session_diary import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/session-diary.json "
          "(dashboard par Session Diary hissa)")
    return 0


def cmd_market_breadth(args) -> int:
    """Danger entry market breadth diary: sirf report."""
    from .market_breadth import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/market-breadth.json "
          "(dashboard par Market Breadth hissa)")
    return 0


def cmd_coin_offenders(args) -> int:
    """Coin repeat-offender list: sirf report."""
    from .coin_offenders import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/coin-offenders.json "
          "(dashboard par Coin Offenders hissa)")
    return 0


def cmd_exit_reason_audit(args) -> int:
    """Exit-reason audit pack: stop/target/time net, sirf report."""
    from .exit_reason_audit import report_lines, write_snapshot
    audit = write_snapshot()
    for line in report_lines(audit):
        print(line)
    print("Snapshot: docs/library/exit-reason-audit.json "
          "(dashboard par Exit Reason Audit hissa)")
    return 0


def cmd_open_trade_board(args) -> int:
    """Open-trade umar/faasla board: khuli trade ek satar, sirf report."""
    from .open_trade_board import report_lines, write_snapshot
    board = write_snapshot()
    for line in report_lines(board):
        print(line)
    print("Snapshot: docs/library/open-trade-board.json "
          "(dashboard par Open Trade Board hissa)")
    return 0


def cmd_signal_balance_diary(args) -> int:
    """Long/short signal balance diary: ghanta-war ginti, sirf report."""
    from .signal_balance_diary import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/signal-balance-diary.json "
          "(dashboard par Signal Balance Diary hissa)")
    return 0


def cmd_cross_exchange_diary(args) -> int:
    """Cross-exchange tasdeeq fail diary: sirf report."""
    from .cross_exchange_diary import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/cross-exchange-diary.json "
          "(dashboard par Cross-Exchange Diary hissa)")
    return 0


def cmd_portfolio_report(args) -> int:
    """Chief format: kul win/lose % expectancy + muddat-war net."""
    from .portfolio_report import report_lines, write_snapshot
    report = write_snapshot()
    for line in report_lines(report):
        print(line)
    print("Snapshot: docs/library/portfolio-report.json "
          "(dashboard par Portfolio Report hissa)")
    return 0


def cmd_capital_drawdown_diary(args) -> int:
    """Capital drawdown diary: sab bari girawat roz log, sirf report."""
    from .capital_drawdown_diary import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/capital-drawdown-diary.json "
          "(dashboard par Capital Drawdown Diary hissa)")
    return 0


def cmd_sample_confidence(args) -> int:
    """Sample-size confidence nishan: expectancy band ginti saath."""
    from .sample_confidence import report_lines, write_snapshot
    report = write_snapshot()
    for line in report_lines(report):
        print(line)
    print("Snapshot: docs/library/sample-confidence.json "
          "(dashboard par Sample Confidence hissa)")
    return 0


def cmd_atr_bucket_diary(args) -> int:
    """ATR bucket diary: tez harkat kharch edge, sirf report."""
    from .atr_bucket_diary import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/atr-bucket-diary.json "
          "(dashboard par ATR Bucket Diary hissa)")
    return 0


def cmd_mae_mfe_diary(args) -> int:
    """MAE/MFE diary: band trade khilaf/haq harkat, sirf report."""
    from .mae_mfe_diary import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/mae-mfe-diary.json "
          "(dashboard par MAE/MFE Diary hissa)")
    return 0


def cmd_rsi_bucket_diary(args) -> int:
    """RSI bucket diary: entry RSI range jeet/expectancy, sirf report."""
    from .rsi_bucket_diary import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/rsi-bucket-diary.json "
          "(dashboard par RSI Bucket Diary hissa)")
    return 0


def cmd_gate_pass_margin_diary(args) -> int:
    """Gate-pass margin diary: entry gate se kitna oopar, sirf report."""
    from .gate_pass_margin_diary import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/gate-pass-margin-diary.json "
          "(dashboard par Gate-Pass Margin Diary hissa)")
    return 0


def cmd_open_trade_diary(args) -> int:
    """Khuli trade diary: umar/faasa/kharch ghanta log, sirf report."""
    from .open_trade_diary import report_lines, write_snapshot
    diary = write_snapshot()
    for line in report_lines(diary):
        print(line)
    print("Snapshot: docs/library/open-trade-diary.json "
          "(dashboard par Open Trade Diary hissa)")
    return 0


def _six_diary_cmd(only, snapshot):
    def run(args) -> int:
        from .six_diary_pack import report_lines, write_snapshot
        pack = write_snapshot()
        for line in report_lines(pack, only=only):
            print(line)
        print(f"Snapshot: docs/library/{snapshot} "
              "(dashboard par 6 Diary Pack hissa)")
        return 0
    return run


cmd_near_miss_diary = _six_diary_cmd("near_miss",
                                     "near-miss-diary.json")
cmd_cost_killer_report = _six_diary_cmd("cost_killer",
                                        "cost-killer-report.json")
cmd_stop_faasa_bucket = _six_diary_cmd("stop_faasa",
                                       "stop-faasa-bucket.json")
cmd_volume_histogram = _six_diary_cmd("volume_histogram",
                                      "volume-histogram.json")
cmd_data_freshness_diary = _six_diary_cmd(
    "data_freshness", "data-freshness-diary.json")
cmd_zero_entry_board = _six_diary_cmd("zero_entry",
                                      "zero-entry-board.json")


def _ten_diary_cmd(only, snapshot):
    def run(args) -> int:
        from .ten_diary_pack import report_lines, write_snapshot
        pack = write_snapshot()
        for line in report_lines(pack, only=only):
            print(line)
        print(f"Snapshot: docs/library/{snapshot} "
              "(dashboard par 10 Diary Pack hissa)")
        return 0
    return run


cmd_expectancy_costs = _ten_diary_cmd(
    "expectancy_costs", "expectancy-after-costs-diary.json")
cmd_cost_share = _ten_diary_cmd("cost_share",
                                "cost-share-diary.json")
cmd_missed_slot = _ten_diary_cmd("missed_slot",
                                 "missed-slot-diary.json")
cmd_entry_slippage = _ten_diary_cmd("entry_slippage",
                                    "entry-slippage-diary.json")
cmd_funding_diary = _ten_diary_cmd("funding", "funding-diary.json")
cmd_exposure_diary = _ten_diary_cmd("exposure",
                                    "exposure-diary.json")
cmd_signal_spread = _ten_diary_cmd("signal_spread",
                                   "signal-spread-diary.json")
cmd_duration_net = _ten_diary_cmd("duration_net",
                                  "duration-net-diary.json")


def cmd_order_book_depth(args) -> int:
    """Entry order-book depth capture report, sirf capture."""
    from .order_book_depth import report_lines, write_snapshot
    report = write_snapshot()
    for line in report_lines(report):
        print(line)
    print("Snapshot: docs/library/order-book-depth.json "
          "(dashboard par Order-Book Depth hissa)")
    return 0


def cmd_limit_market_shadow(args) -> int:
    """Limit-vs-market shadow report, sirf shadow."""
    from .limit_market_shadow import report_lines, write_snapshot
    report = write_snapshot(resolve=True)
    for line in report_lines(report):
        print(line)
    print("Snapshot: docs/library/limit-market-shadow.json "
          "(dashboard par Limit-vs-Market hissa)")
    return 0


def cmd_latency_capture(args) -> int:
    """Candle-close latency capture report, sirf report."""
    from .latency_capture import report_lines, write_snapshot
    report = write_snapshot()
    for line in report_lines(report):
        print(line)
    print("Snapshot: docs/library/latency-capture.json "
          "(dashboard par Latency Capture hissa)")
    return 0


def cmd_volume_baseline_audit(args) -> int:
    from .volume_baseline_audit import report_lines, write_snapshot
    report = write_snapshot()
    for line in report_lines(report): print(line)
    print("Snapshot: docs/library/volume-baseline-audit.json")
    return 0


def cmd_gate_vector_capture(args) -> int:
    from .gate_vector_capture import report_lines, write_snapshot
    report = write_snapshot()
    for line in report_lines(report): print(line)
    print("Snapshot: docs/library/gate-vector-capture.json")
    return 0


def cmd_near_miss_forward_shadow(args) -> int:
    from .near_miss_forward_shadow import report_lines, write_snapshot
    report = write_snapshot(resolve=True)
    for line in report_lines(report): print(line)
    print("Snapshot: docs/library/near-miss-forward-shadow.json")
    return 0


def cmd_continuous_scan(args) -> int:
    """Lagatar scan service (systemd foreground process)."""
    from .continuous_scan import cmd_continuous_scan as _run
    return _run(args)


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

    p_dream = sub.add_parser(
        "dream-scan",
        help="hourly dream scan: 150+ universe halki jaanch + 30 candidate mukammal score, 80+ aur tamam gates par shadow trade")
    p_dream.add_argument("--exchange", choices=["mexc", "binance"],
                         default=None)
    p_dream.add_argument("--challenge-file", default=None)
    p_dream.add_argument("--weights-file", default=None)
    p_dream.add_argument("--extras", action="store_true",
                         help="funding/order-book public extras bhi log karo")
    p_dream.add_argument("--execute", action="store_true",
                         help="challenge shadow ledger mein darj karo "
                              "(dry-run default hai)")
    p_dream.set_defaults(func=cmd_dream_scan)

    p_dream_report = sub.add_parser(
        "dream-report", help="10->100 challenge exact report")
    p_dream_report.add_argument("--challenge-file", default=None)
    p_dream_report.add_argument("--weights-file", default=None)
    p_dream_report.add_argument("--output", default=None)
    p_dream_report.set_defaults(func=cmd_dream_report)

    p_scalp = sub.add_parser(
        "scalp-scan",
        help="tez 1m/3m/5m scalp scan + 50x/100x leverage SHADOW hisaab "
             "(dry-run default, asal order kabhi nahi)")
    p_scalp.add_argument("--exchange", choices=["mexc", "binance"],
                         default=None)
    p_scalp.add_argument("--leverage-file", default=None)
    p_scalp.add_argument("--wallet-file", default=None)
    p_scalp.add_argument("--execute", action="store_true",
                         help="leverage shadow ledger mein darj karo "
                              "(dry-run default hai)")
    p_scalp.set_defaults(func=cmd_scalp_scan)

    p_lev_report = sub.add_parser(
        "leverage-report", help="50x/100x shadow experiment exact report")
    p_lev_report.add_argument("--leverage-file", default=None)
    p_lev_report.add_argument("--output", default=None)
    p_lev_report.set_defaults(func=cmd_leverage_report)

    p_inverse = sub.add_parser(
        "inverse-report",
        help="har band trade ka ulta (short) post-mortem asal candles par")
    p_inverse.add_argument("--leverage-file", default=None)
    p_inverse.add_argument("--challenge-file", default=None)
    p_inverse.add_argument("--output", default=None)
    p_inverse.add_argument("--json-output", default=None)
    p_inverse.set_defaults(func=cmd_inverse_report)

    p_wallet = sub.add_parser(
        "wallet-report", help="20 dollar ticket wallet exact report")
    p_wallet.add_argument("--wallet-file", default=None)
    p_wallet.set_defaults(func=cmd_wallet_report)

    p_learning = sub.add_parser(
        "learning-report",
        help="ghaltiyon se sabak + pattern scorecard (shadow)")
    p_learning.add_argument("--leverage-file", default=None)
    p_learning.add_argument("--wallet-file", default=None)
    p_learning.add_argument("--challenge-file", default=None)
    p_learning.set_defaults(func=cmd_learning_report)

    p_cohort = sub.add_parser(
        "cohort-scan",
        help="15m/30m/1H rotation cohort + daily 10->100 (farzi, "
             "rotation waqt PKT se tay, dry-run default)")
    p_cohort.add_argument("--execute", action="store_true",
                          help="cohort/daily shadow ledger mein darj karo")
    p_cohort.set_defaults(func=cmd_cohort_scan)

    p_reset = sub.add_parser(
        "reset-report",
        help="reset haalat: rotation, cohort/daily ginti, backtest gate")
    p_reset.set_defaults(func=cmd_reset_report)

    p_lib = sub.add_parser(
        "trader-library",
        help="best 50 traders library ginti + sabak checklist")
    p_lib.set_defaults(func=cmd_trader_library)
    p_ts = sub.add_parser(
        "trader-strategies",
        help="one-by-one trader strategy test + 1000 se 10000 hisaab")
    p_ts.set_defaults(func=cmd_trader_strategies)

    p_cont = sub.add_parser(
        "continuous-scan",
        help="lagatar paper scan service: scalp har 5m, cohort :01/:31 "
             "(sirf farzi, scheduled agent runs ke baghair)")
    p_cont.add_argument(
        "--log-dir",
        default=("/home/hatch/workspace/goals/"
                 "paper-trade-seekhna-farzi-paisa/hidden_files"),
        help="continuous scan log/state folder")
    p_cont.add_argument(
        "--once", choices=["due", "scalp-scan", "cohort-scan"],
        default=None, help="sirf ek dafa chala kar ruk jao (test)")
    p_cont.set_defaults(func=cmd_continuous_scan)

    p_eh = sub.add_parser(
        "exchange-health",
        help="mexc/binance/okx timeout/data_fail ghantay-war scoreboard "
             "(sirf jaanch, qaida nahi badalta)")
    p_eh.set_defaults(func=cmd_exchange_health)

    p_sd = sub.add_parser(
        "slippage-diary",
        help="candle-close vs live entry farq diary "
             "(sirf report, qaida nahi badalta)")
    p_sd.set_defaults(func=cmd_slippage_diary)

    p_session = sub.add_parser(
        "session-diary",
        help="band trade entry waqt/session ginti diary "
             "(sirf report, qaida nahi badalta)")
    p_session.set_defaults(func=cmd_session_diary)

    p_breadth = sub.add_parser(
        "market-breadth",
        help="danger entry market breadth snapshot diary "
             "(sirf report, qaida nahi badalta)")
    p_breadth.set_defaults(func=cmd_market_breadth)

    p_coin = sub.add_parser(
        "coin-offenders",
        help="coin-wise repeat-offender list: rukay signal/nuqsan "
             "(sirf report, qaida nahi badalta)")
    p_coin.set_defaults(func=cmd_coin_offenders)

    p_exit = sub.add_parser(
        "exit-reason-audit",
        help="band trade stop/target/time-exit alag net audit "
             "(sirf report, qaida nahi badalta)")
    p_exit.set_defaults(func=cmd_exit_reason_audit)

    p_open = sub.add_parser(
        "open-trade-board",
        help="khuli farzi trade umar aur stop/target faasla ek satar "
             "(sirf report, qaida nahi badalta)")
    p_open.set_defaults(func=cmd_open_trade_board)

    p_signal = sub.add_parser(
        "signal-balance-diary",
        help="har ghantay long/short signal alag ginti diary "
             "(sirf report, qaida nahi badalta)")
    p_signal.set_defaults(func=cmd_signal_balance_diary)

    p_cross = sub.add_parser(
        "cross-exchange-diary",
        help="mexc/binance/okx tasdeeq pass/fail aur qeemat farq diary "
             "(sirf report, qaida nahi badalta)")
    p_cross.set_defaults(func=cmd_cross_exchange_diary)

    p_report = sub.add_parser(
        "portfolio-report",
        help="kul win/lose % expectancy net + 12h-30d muddat-war "
             "portfolio hisaab (sirf report, qaida nahi badalta)")
    p_report.set_defaults(func=cmd_portfolio_report)

    p_dd = sub.add_parser(
        "capital-drawdown-diary",
        help="portfolio/cohort sab se bari capital girawat roz log "
             "(sirf report, qaida nahi badalta)")
    p_dd.set_defaults(func=cmd_capital_drawdown_diary)

    p_sample = sub.add_parser(
        "sample-confidence",
        help="har expectancy band ginti saath, band 30 se kam "
             "sample chhota warning (sirf report, qaida nahi)")
    p_sample.set_defaults(func=cmd_sample_confidence)

    p_diary = sub.add_parser(
        "open-trade-diary",
        help="khuli farzi trade umar target/stop faasa kharch "
             "andaza ghanta-war diary (sirf report, qaida nahi)")
    p_diary.set_defaults(func=cmd_open_trade_diary)

    p_atr = sub.add_parser(
        "atr-bucket-diary",
        help="band trade ATR bucket jeet sharah expectancy net "
             "(sirf report, qaida nahi badalta)")
    p_atr.set_defaults(func=cmd_atr_bucket_diary)

    p_mae = sub.add_parser(
        "mae-mfe-diary",
        help="band farzi trade MAE/MFE khilaf/haq harkat net "
             "saath (sirf report, qaida nahi badalta)")
    p_mae.set_defaults(func=cmd_mae_mfe_diary)

    p_gate = sub.add_parser(
        "gate-pass-margin-diary",
        help="entry har gate se kitna oopar pass hui band natija "
             "net saath (sirf report, qaida nahi badalta)")
    p_gate.set_defaults(func=cmd_gate_pass_margin_diary)

    p_rsi = sub.add_parser(
        "rsi-bucket-diary",
        help="band trade entry RSI bucket jeet sharah expectancy net "
             "(sirf report, qaida nahi badalta)")
    p_rsi.set_defaults(func=cmd_rsi_bucket_diary)

    for name, func, help_text in (
            ("near-miss-diary", cmd_near_miss_diary,
             "sirf ek gate se rukay candidate shadow natija "
             "gate-wise (sirf report, qaida nahi badalta)"),
            ("cost-killer-report", cmd_cost_killer_report,
             "band trade fee/slippage/funding hissa alag, cost "
             "edge kha rahi hai ya nahi (sirf report)"),
            ("stop-faasa-bucket", cmd_stop_faasa_bucket,
             "band trade stop faasla bucket win/lose/net "
             "expectancy (sirf report, qaida nahi badalta)"),
            ("volume-histogram", cmd_volume_histogram,
             "cohort check volume ratio bucket taqseem "
             "(sirf report, volume>=3 gate nahi badalta)"),
            ("data-freshness-diary", cmd_data_freshness_diary,
             "candle umar aur live ticker waqt farq log "
             "(sirf report, qaida nahi badalta)"),
            ("zero-entry-board", cmd_zero_entry_board,
             "zero-entry streak aur nearest candidate ek satar "
             "(sirf report, qaida nahi badalta)")):
        p_six = sub.add_parser(name, help=help_text)
        p_six.set_defaults(func=func)
    for name, func, help_text in (
            ("expectancy-after-costs-diary", cmd_expectancy_costs,
             "cohort/portfolio post-cost net expectancy roz satar "
             "(sirf report, qaida nahi badalta)"),
            ("cost-share-diary", cmd_cost_share,
             "fee/slippage/funding gross ka feesad hissa "
             "(sirf report, qaida nahi badalta)"),
            ("missed-slot-diary", cmd_missed_slot,
             "missed/late slot 120s breach jitter gap record "
             "(sirf report, hadd nahi badalti)"),
            ("entry-slippage-diary", cmd_entry_slippage,
             "signal candle close vs live fill farq alag "
             "(sirf report, qaida nahi badalta)"),
            ("funding-diary", cmd_funding_diary,
             "entry funding rate + khuli running cost andaza "
             "estimate flag saath (sirf report)"),
            ("exposure-diary", cmd_exposure_diary,
             "ek waqt khuli side margin notional exposure "
             "(sirf report, size qaida nahi badalta)"),
            ("signal-spread-diary", cmd_signal_spread,
             "har signal spread aur gate natija ek log "
             "(sirf report, hadd nahi badalti)"),
            ("duration-net-diary", cmd_duration_net,
             "band trade muddat bucket win net expectancy "
             "(sirf report, qaida nahi badalta)")):
        p_ten = sub.add_parser(name, help=help_text)
        p_ten.set_defaults(func=func)
    p_depth = sub.add_parser(
        "order-book-depth",
        help="entry order-book depth capture patli/moti band "
             "natija net saath (sirf capture, qaida nahi badalta)")
    p_depth.set_defaults(func=cmd_order_book_depth)
    p_limit = sub.add_parser(
        "limit-market-shadow",
        help="limit-vs-market entry shadow 60s fill/missed "
             "(sirf shadow, qaida nahi badalta)")
    p_limit.set_defaults(func=cmd_limit_market_shadow)
    p_latency = sub.add_parser(
        "latency-capture",
        help="candle-close se gate faislay tak stage latency aur "
             "qeemat harkat band net saath (sirf report, 120s "
             "hadd/qaida nahi badalta)")
    p_latency.set_defaults(func=cmd_latency_capture)
    p_vb = sub.add_parser("volume-baseline-audit",
        help="rvol denominator baseline/window aggregated audit (sirf log, gate nahi badalta)")
    p_vb.set_defaults(func=cmd_volume_baseline_audit)
    p_gv = sub.add_parser("gate-vector-capture",
        help="tamam gates pass/fail/missing vector aggregated (sirf saboot, qaida nahi badalta)")
    p_gv.set_defaults(func=cmd_gate_vector_capture)
    p_nm = sub.add_parser("near-miss-forward-shadow",
        help="sirf volume par rukay candidate forward shadow band-candle natija kharch baad net saath (sirf saboot, qaida nahi badalta)")
    p_nm.set_defaults(func=cmd_near_miss_forward_shadow)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if getattr(args, "execute", False):
            # Service + scheduled scan ek saath aa jayen to ek hi
            # slot chalega; duplicate paper trade nahi khulega.
            with execute_guard(args.command, REPO_ROOT):
                return args.func(args)
        return args.func(args)
    except ScanGuardError as exc:
        print(f"Scan skip: {exc}", file=sys.stderr)
        return 75
    except (DataError, LedgerError, DreamError, LeverageError,
            ValueError) as exc:
        print(f"Ruka: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
