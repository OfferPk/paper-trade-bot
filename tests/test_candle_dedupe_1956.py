"""Hourly 2026-12-24 19:56 PKT sabak: ek band candle = ek record.

19:05 aur 19:56 execute scan ek hi band 1H candle par thay; BNB
rubber_band signal do dafa ginna gaya. Ab signal / counterfactual /
pullback records candle open-time se dedupe hotay hain, scan ke
clock-hour se nahi. Sirf shadow/diagnostic; live qawaid nahi badaltay,
friction gate 0.20R aur score 80+ barqarar.
"""
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.dream import (
    DreamScore, already_logged, build_pullback_shadow_record,
    build_rejected_counterfactual, candle_dedupe_key,
    friction_decomposition)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text())
PKT = timezone(timedelta(hours=5))
CANDLE_MS = 1766584800000  # koi ek band 1H candle (test fixture)


def make_score(**kw):
    base = dict(symbol="BNBUSDT", kind="core", price=464.0,
                regime="trending", total=87.0, eligible=False,
                entry=464.0, stop=459.7, target=470.45,
                friction_r=0.323, atr_value=2.867,
                shadow_capped_score=87.0,
                friction_breakdown=friction_decomposition(
                    464.0, 4.3, CONFIG),
                reasons=["friction 0.32R hai — reject"],
                candle_open_time_ms=CANDLE_MS)
    base.update(kw)
    return DreamScore(**base)


class CandleDedupeTests(unittest.TestCase):
    def test_wohi_candle_doosra_scan_duplicate(self):
        log = [{"symbol": "BNBUSDT", "strategy": "rubber_band",
                "at": "2026-12-24T19:05:37+05:00",
                "candle_open_time_ms": CANDLE_MS}]
        # 19:56 scan, wohi candle, doosra clock waqt — phir bhi duplicate
        self.assertTrue(already_logged(
            log, "BNBUSDT", CANDLE_MS, "2026-12-24T19:56:54+05:00",
            strategy="rubber_band"))

    def test_nayi_candle_duplicate_nahi(self):
        log = [{"symbol": "BNBUSDT", "strategy": "rubber_band",
                "at": "2026-12-24T19:05:37+05:00",
                "candle_open_time_ms": CANDLE_MS}]
        self.assertFalse(already_logged(
            log, "BNBUSDT", CANDLE_MS + 3600_000,
            "2026-12-24T20:56:54+05:00", strategy="rubber_band"))

    def test_doosri_strategy_wohi_candle_alag_record(self):
        log = [{"symbol": "BNBUSDT", "strategy": "rubber_band",
                "at": "2026-12-24T19:05:37+05:00",
                "candle_open_time_ms": CANDLE_MS}]
        self.assertFalse(already_logged(
            log, "BNBUSDT", CANDLE_MS, "2026-12-24T19:56:54+05:00",
            strategy="healthy_dip"))

    def test_purana_record_bina_candle_time_usi_ghantay_mein_roka(self):
        # 19:05 wala asal purana record: candle time darj nahi tha.
        log = [{"symbol": "BNBUSDT", "strategy": "rubber_band",
                "at": "2026-12-24T19:05:37+05:00"}]
        self.assertTrue(already_logged(
            log, "BNBUSDT", CANDLE_MS, "2026-12-24T19:56:54+05:00",
            strategy="rubber_band"))
        # Agla ghanta, nayi candle — roka nahi jayega.
        self.assertFalse(already_logged(
            log, "BNBUSDT", CANDLE_MS + 3600_000,
            "2026-12-24T20:05:37+05:00", strategy="rubber_band"))

    def test_doosra_symbol_duplicate_nahi(self):
        log = [{"symbol": "BNBUSDT", "at": "2026-12-24T19:05:37+05:00",
                "candle_open_time_ms": CANDLE_MS}]
        self.assertFalse(already_logged(
            log, "ETHUSDT", CANDLE_MS, "2026-12-24T19:56:54+05:00"))

    def test_key_candle_ya_hour_fallback(self):
        self.assertEqual(
            candle_dedupe_key("BNBUSDT", CANDLE_MS, "2026-12-24T19:56"),
            ("BNBUSDT", "candle", CANDLE_MS))
        self.assertEqual(
            candle_dedupe_key("BNBUSDT", None, "2026-12-24T19:56:54"),
            ("BNBUSDT", "hour", "2026-12-24T19"))

    def test_counterfactual_aur_pullback_candle_time_likhay(self):
        now = datetime(2026, 12, 24, 19, 56, tzinfo=PKT)
        counter = build_rejected_counterfactual(make_score(), CONFIG, now)
        pullback = build_pullback_shadow_record(make_score(), CONFIG, now)
        self.assertEqual(counter["candle_open_time_ms"], CANDLE_MS)
        self.assertEqual(pullback["candle_open_time_ms"], CANDLE_MS)
        # Aur wohi record doosri dafa duplicate pehchana jayega.
        self.assertTrue(already_logged(
            [counter], "BNBUSDT", CANDLE_MS,
            "2026-12-24T19:59:00+05:00"))
        self.assertTrue(already_logged(
            [pullback], "BNBUSDT", CANDLE_MS,
            "2026-12-24T19:59:00+05:00"))

    def test_gate_barqarar(self):
        # Dedupe sirf ginti ki safai hai; qaida koi nahi badla.
        self.assertEqual(CONFIG["dream"]["max_friction_r"], 0.20)
        self.assertEqual(CONFIG["dream"]["min_score"], 80)
        self.assertFalse(CONFIG["leverage"])


if __name__ == "__main__":
    unittest.main()
