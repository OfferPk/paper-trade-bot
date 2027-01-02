"""Claude CFO 2027-01-02 21:05: joint exposure + counter record."""
import unittest

from paper_trade_bot import diagnostics as dg

BTC = {"symbol": "BTCUSDT", "direction": "long", "notional": 500,
       "entry": 46959.41, "stop": 46358.178790212165,
       "risk_usdt": 6.401605, "est_cost_usdt": 0.7}
HYPE = {"symbol": "HYPEUSDT", "direction": "long", "notional": 500,
        "entry": 69.38, "stop": 68.05267922808125}


class Claude2105Tests(unittest.TestCase):
    def test_joint_exposure_dono_long(self):
        r = dg.joint_exposure_report([BTC, HYPE])
        long = r["side_wise"]["long"]
        self.assertEqual(long["khuli"], 2)
        self.assertEqual(long["notional_kul"], 1000)
        # BTC 6.401605 + HYPE ~9.5655
        self.assertAlmostEqual(long["stop_risk_kul"], 15.967, places=2)
        self.assertEqual(long["cost_maloom_nahi"], 1)
        self.assertEqual(r["rule_change"], "NONE")

    def test_counter_record_stale_breadth(self):
        xrp = {"symbol": "XRPUSDT", "skill": "falling_market_short",
               "timeframe_minutes": 15, "entry": 0.7202,
               "stop": 0.7233311395859494, "notional": 500,
               "pnl": 4.725264, "counter_breadth": None,
               "signal_bar_close_at_pkt": "2027-01-02T19:00:00+05:00",
               "market_breadth": {
                   "signal_candle_close_at_pkt":
                   "2027-01-02T18:45:00+05:00"}}
        r = dg.counter_breadth_record(xrp)
        self.assertEqual(r["breadth_freshness"],
                         "breadth_stale_unverified")
        self.assertAlmostEqual(r["net_r"], 2.174, places=2)

    def test_counter_record_taaza_breadth(self):
        btc = {**BTC, "skill": "liquidity_sweep_divergence",
               "timeframe_minutes": 60, "counter_breadth": True,
               "signal_bar_close_at_pkt": "2027-01-02T21:00:00+05:00",
               "market_breadth": {
                   "signal_candle_close_at_pkt":
                   "2027-01-02T21:00:00+05:00"}}
        r = dg.counter_breadth_record(btc)
        self.assertEqual(r["breadth_freshness"], "taaza")
        self.assertIsNone(r["net_r"])  # khuli trade, natija nahi
