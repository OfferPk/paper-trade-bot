"""Chief hukm 2026-12-24 20:22 PKT — coins 150+ do-marhala scan.

Qaiday dheelay nahi: score 80+, friction/regime/macro/scout gates
aur candidate aadha size barqarar. Sirf farzi paisa.
"""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from paper_trade_bot.cli import cmd_dream_scan
from paper_trade_bot.data import Candle, DataSet, light_rank_universe, select_universe
from paper_trade_bot.dream import (DreamScore, new_challenge,
                                   open_challenge_trade, score_coin,
                                   tier_for_symbol)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))
BASE = datetime(2026, 12, 20, tzinfo=timezone.utc)


def ticker(symbol, volume, change_pct, price=10.0):
    return {"symbol": symbol, "quoteVolume": str(volume),
            "priceChangePercent": str(change_pct / 100.0),
            "lastPrice": str(price)}


def big_tickers(count=220):
    rows = [ticker("BTCUSDT", 900_000_000, 2.0, 50000),
            ticker("ETHUSDT", 500_000_000, 3.0, 3000)]
    for i in range(count):
        rows.append(ticker(f"COIN{i:03d}USDT",
                           300_000 + i * 10_000,
                           -1.0 + (i % 20) * 0.7))
    return rows


def rising_dataset(symbol, volume=3000.0):
    closes = [100.0 + i * 0.4 for i in range(260)]
    candles = []
    for i, close in enumerate(closes):
        when = BASE + timedelta(hours=i)
        prev = closes[i - 1] if i else 99.9
        candles.append(Candle(
            day=when.date(), symbol=symbol, open=prev,
            high=max(close, prev) + 0.3, low=min(close, prev) - 0.3,
            close=close, volume=volume, source="test",
            open_time_ms=int(when.timestamp() * 1000)))
    return DataSet(symbol=symbol, candles=candles, source="test")


class TestUniverse150(unittest.TestCase):
    def test_universe_160_and_deep_30(self):
        result = select_universe(big_tickers(), CONFIG)
        self.assertEqual(result["universe_size"], 160)
        self.assertEqual(len(result["candidates"]), 30)
        self.assertTrue(all(c["tier"] == "candidate"
                            for c in result["candidates"]))
        self.assertTrue(all(not c["in_pool"]
                            for c in result["candidates"]))

    def test_liquidity_blacklist_stable_leveraged_bahar(self):
        rows = big_tickers(10) + [
            ticker("LOWVOLUSDT", 50_000, 5.0),       # liquidity hadd se kam
            ticker("PEPEUSDT", 900_000_000, 5.0),     # blacklist
            ticker("USDCUSDT", 900_000_000, 0.0),     # stablecoin
            ticker("BTCUPUSDT", 900_000_000, 5.0),    # leveraged
            ticker("HOTUSDT", 900_000_000, 45.0),     # +20% se garam
            ticker("MSTRONUSDT", 900_000_000, 5.0),   # tokenized equity
        ]
        result = select_universe(rows, CONFIG)
        symbols = [u["symbol"] for u in result["universe"]]
        for bad in ("LOWVOLUSDT", "PEPEUSDT", "USDCUSDT", "BTCUPUSDT",
                    "MSTRONUSDT"):
            self.assertNotIn(bad, symbols)
        # Garam coin universe mein ho sakta hai, candidate nahi banta.
        self.assertNotIn("HOTUSDT",
                         [c["symbol"] for c in result["candidates"]])
        self.assertGreaterEqual(result["rejected"]["low_liquidity"], 1)

    def test_light_ranking_usool(self):
        universe = [
            {"symbol": "BTCUSDT", "quote_volume": 1e9,
             "change_24h_pct": 2.0, "last_price": 1, "in_pool": True},
            {"symbol": "STRONGUSDT", "quote_volume": 5e7,
             "change_24h_pct": 10.0, "last_price": 1, "in_pool": False},
            {"symbol": "WEAKUSDT", "quote_volume": 3e5,
             "change_24h_pct": -1.0, "last_price": 1, "in_pool": False},
        ]
        ranked = light_rank_universe(universe, CONFIG)
        self.assertEqual(ranked[0]["symbol"], "STRONGUSDT")
        self.assertEqual(ranked[0]["light_rank"], 1)
        self.assertAlmostEqual(ranked[0]["rs_24h_vs_btc_pct"], 8.0)


class TestCandidateGates(unittest.TestCase):
    def test_candidate_tier_aadha_size(self):
        self.assertEqual(tier_for_symbol("WLDUSDT", CONFIG), "candidate")
        score = DreamScore(
            symbol="WLDUSDT", kind="scout", tier="candidate", price=100.0,
            regime="trending", total=85.0, eligible=True, entry=100.0,
            stop=99.0, target=103.0, source="test")
        challenge = new_challenge(CONFIG, created="2026-12-24")
        trade = open_challenge_trade(
            challenge, score, CONFIG,
            now=datetime(2026, 12, 24, 21, 0, tzinfo=PKT))
        self.assertAlmostEqual(trade["intended_risk"], 0.1)  # 2% ka aadha
        self.assertLess(trade["actual_risk"], trade["intended_risk"])
        self.assertLessEqual(trade["position_value"], 2.5)

    def test_candidate_scout_volume_gate(self):
        # Volume barha hi nahi (ratio ~1) — scout shart 2 guna fail,
        # score jo bhi ho eligible nahi.
        ds = rising_dataset("WLDUSDT", volume=1000.0)
        score = score_coin("WLDUSDT", "scout", ds, ds, CONFIG,
                           {"macro_ok": True}, None, funding_rate=0.0)
        self.assertFalse(score.eligible)
        self.assertEqual(score.tier, "candidate")
        self.assertTrue(any("scout shart" in r for r in score.reasons))

    def test_dream_scan_do_marhala_dry_run(self):
        universe = select_universe(big_tickers(), CONFIG)

        def fake_fetch(symbol, config, min_bars=60, exchange=None,
                       interval=None, limit=None):
            return rising_dataset(symbol)

        with tempfile.TemporaryDirectory() as tmp:
            challenge_path = Path(tmp) / "challenge.json"
            weights_path = Path(tmp) / "weights.json"
            challenge = new_challenge(CONFIG, created="2026-12-24")
            challenge_path.write_text(json.dumps(challenge),
                                      encoding="utf-8")
            weights_path.write_text(json.dumps(
                {"weights": CONFIG["dream"]["weights"], "log": []}),
                encoding="utf-8")
            before = challenge_path.read_text(encoding="utf-8")
            args = SimpleNamespace(
                config=None, exchange=None, execute=False, extras=False,
                challenge_file=str(challenge_path),
                weights_file=str(weights_path))
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cmd_dream_scan(
                    args, fetcher=fake_fetch,
                    universe_fetcher=lambda config: {
                        **universe, "source": "test"},
                    extras_fetcher=lambda symbol, config: {
                        "funding_rate": 0.0, "open_interest": None,
                        "order_book_imbalance": None, "notes": ["test"]})
            text = out.getvalue()
            self.assertEqual(rc, 0)
            self.assertIn("160 coins", text)
            self.assertIn("deep candidate 30", text)
            self.assertIn("Doosra marhala: mukammal score 43 coins", text)
            self.assertIn("80+", text)
            # Dry-run: challenge ledger bilkul nahi badli.
            self.assertEqual(challenge_path.read_text(encoding="utf-8"),
                             before)


if __name__ == "__main__":
    unittest.main()
