"""Claude CFO 2027-01-02 19:05 mashwara: breadth candle + cost_to_risk."""
import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot import danger_skills, market_breadth

PKT = timezone(timedelta(hours=5))


def candles(n=80, trend=-0.002):
    price, out = 100.0, []
    for i in range(n):
        price *= 1 + trend
        out.append({"open": price, "high": price * 1.001,
                    "low": price * 0.999, "close": price,
                    "volume": 100,
                    "open_time_ms": 1_700_000_000_000 + i * 900_000})
    return out


class Claude1905Tests(unittest.TestCase):
    def test_breadth_aakhri_band_candle_par(self):
        data = {f"C{i}USDT": candles() for i in range(10)}
        data["BTCUSDT"] = candles()
        snap = market_breadth.compute_breadth(
            data, 15, now=datetime(2027, 1, 2, 19, 5, tzinfo=PKT))
        last_ms = data["BTCUSDT"][-1]["open_time_ms"]
        expected = datetime.fromtimestamp(
            (last_ms + 900_000) / 1000, tz=PKT).isoformat()
        self.assertEqual(snap["signal_candle_close_at_pkt"], expected)

    def test_falling_short_breadth_shart_nahi(self):
        # Skill ki tareef coin-level hai; breadth sirf log hai.
        rule = dict(danger_skills.SKILLS)["falling_market_short"]
        self.assertIn("EMA50<200", rule)
        self.assertNotIn("breadth", rule.lower())

    def test_cost_to_risk_hisaab(self):
        # XRP 19:01 wali misaal: stop faasla 0.4348%, notional 500,
        # bunyadi kharch 0.14% = 0.70, risk 2.174, ratio ~0.322.
        from paper_trade_bot.reset import _costs
        risk = 0.004348 * 500
        self.assertAlmostEqual(_costs(0, 500), 0.70, places=6)
        self.assertAlmostEqual(_costs(0, 500) / risk, 0.322, places=3)


if __name__ == "__main__":
    unittest.main()
