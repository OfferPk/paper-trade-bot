"""Claude adaptive 2026-12-24 20:56: actual risk / R / min-notional."""
import copy, json, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from paper_trade_bot.dream import (DreamScore, actual_risk_amount,
    check_challenge_exit, new_challenge, open_challenge_trade)
ROOT=Path(__file__).resolve().parents[1]
CONFIG=json.loads((ROOT/"config.json").read_text(encoding="utf-8"))
PKT=timezone(timedelta(hours=5))
def score(entry=2.2525, stop=2.2097, target=2.3168):
    return DreamScore(symbol="NEARUSDT", kind="scout", tier="scout",
        price=entry, regime="trending", total=82.75, eligible=True,
        entry=entry, stop=stop, target=target, source="test")
class TestActualRisk(unittest.TestCase):
    def test_near_cap_actual_risk_taqreeban_011(self):
        ch=new_challenge(CONFIG, created="2026-12-24")
        tr=open_challenge_trade(ch, score(), CONFIG,
            now=datetime(2026,12,24,20,8,tzinfo=PKT))
        self.assertAlmostEqual(tr["intended_risk"],0.2,places=6)
        self.assertTrue(0.09 < tr["actual_risk"] < 0.13, tr["actual_risk"])
        self.assertEqual(tr["risk_amount"], tr["actual_risk"])
        self.assertEqual(tr["accounting_version"],2)
        self.assertTrue(tr["position_cap_applied"])
    def test_purana_record_actual_risk_fallback(self):
        old={"quantity":2.21643007,"entry_fill":2.25362625,
             "stop":2.2096633288102554,"entry_fee":0.004995,
             "risk_amount":0.2}
        self.assertTrue(0.09 < actual_risk_amount(old,CONFIG) < 0.13)
    def test_r_multiple_actual_risk_par(self):
        ch=new_challenge(CONFIG, created="2026-12-24")
        now=datetime(2026,12,24,20,8,tzinfo=PKT)
        tr=open_challenge_trade(ch, score(), CONFIG, now=now)
        closed=check_challenge_exit(ch, CONFIG, price=2.20, high=2.26,
            low=2.20, now=now+timedelta(hours=1))
        self.assertEqual(closed["exit_reason"],"stop-loss")
        self.assertAlmostEqual(closed["r_multiple"],
            round(closed["pnl"]/closed["actual_risk"],4), places=4)
        self.assertLess(closed["r_multiple"], -0.8)  # intended par -0.5 dikhta
    def test_partial_min_notional_se_chhota_nahi(self):
        ch=new_challenge(CONFIG, created="2026-12-24")
        now=datetime(2026,12,24,20,8,tzinfo=PKT)
        open_challenge_trade(ch, score(), CONFIG, now=now)
        # 1R oopar lekin hissa ~2.5 USDT < 5 min-notional: partial nahi
        res=check_challenge_exit(ch, CONFIG, price=2.30, high=2.30,
            low=2.26, now=now+timedelta(minutes=30))
        self.assertTrue(res is None or not res.get("partial"))
        self.assertIsNotNone(ch["open_trade"])
if __name__=="__main__": unittest.main()
