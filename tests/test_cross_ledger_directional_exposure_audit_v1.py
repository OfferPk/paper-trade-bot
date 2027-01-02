import copy
from paper_trade_bot.cross_ledger_directional_exposure_audit_v1 import audit

def btc(**kw):
    base = dict(event_id="e-btc", signal_id="s-btc", coin="BTCUSDT",
                ledger="danger_skills", direction="long",
                entry_ts="2027-01-02T21:01:17+05:00",
                signal_ts="2027-01-02T21:00:00+05:00", exit_ts=None,
                regime="girti_market",
                breadth={"up": 3, "down": 7, "at_ts": "2027-01-02T21:01:17+05:00"},
                counter_breadth=True, entry=46959.41, stop=46358.18,
                target=48462.49, margin=100.0, leverage=5.0,
                notional=500.0, est_costs=0.7)
    base.update(kw); return base

def hype(**kw):
    base = dict(event_id="e-hype", signal_id="s-hype", coin="HYPEUSDT",
                ledger="cohort_60m", direction="long",
                entry_ts="2027-01-02T21:01:17+05:00",
                signal_ts="2027-01-02T21:00:00+05:00", exit_ts=None,
                regime="girti_market",
                breadth={"up": 3, "down": 7, "at_ts": "2027-01-02T21:00:00+05:00"},
                counter_breadth=None, entry=69.38, stop=68.05,
                target=72.03, margin=100.0, leverage=5.0, notional=500.0)
    base.update(kw); return base

def test_btc_hype_concentrated_ledgers_separate():
    r = audit([btc(), hype()])
    assert r["concentrated_directional_exposure"]
    assert r["gross_notional"] == 1000.0 and r["net_signed_notional"] == 1000.0
    assert r["exposure_by_ledger"] == {"danger_skills": 500.0, "cohort_60m": 500.0}
    assert r["overlaps"][0]["both_open"]
    assert all(row["outcome"] is None for row in r["rows"])  # not classified
    assert not any(row["blocks_entry"] or row["triggers_exit"] for row in r["rows"])

def test_missing_mark_correlation_insufficient_not_zero():
    r = audit([btc(), hype()])
    assert r["verdict"] == "INSUFFICIENT_DATA"
    assert all(row["unrealized_pnl"] is None for row in r["rows"])
    assert all(row["correlation"] is None for row in r["rows"])

def test_breadth_lookahead_flagged():
    bad = btc(breadth={"up": 3, "down": 7, "at_ts": "2027-01-02T22:00:00+05:00"})
    r = audit([bad])
    assert "breadth_lookahead" in r["rows"][0]["mismatches"]
    assert r["unexplained_mismatches"] == 1

def test_duplicate_once_and_short_sign():
    r = audit([btc(), btc(), hype(direction="short")])
    assert r["open_positions"] == 2
    assert r["net_signed_notional"] == 0.0 and r["gross_notional"] == 1000.0
    assert not r["concentrated_directional_exposure"]

def test_verified_mark_and_correlation_measured():
    r = audit([btc(unrealized_pnl=1.5, mark_verified=True, correlation=0.8),
               hype(unrealized_pnl=-0.5, mark_verified=True, correlation=0.8)])
    assert r["verdict"] == "EXPOSURE_MEASURED"

def test_ledger_untouched_and_deterministic():
    ledger = {"balance": 1005.1034}
    before = copy.deepcopy(ledger)
    r = audit([btc(), hype()], ledger=ledger)
    assert ledger == before and not r["ledger_mutated"]
    assert r["hash"] == audit([btc(), hype()], ledger=ledger)["hash"]
