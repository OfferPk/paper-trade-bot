"""Claude adaptive 2026-12-24 22:56: net_rr, r_basis, exit_mode."""
import json, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from paper_trade_bot.dream import (DreamScore, check_challenge_exit,
    new_challenge, open_challenge_trade)
ROOT=Path(__file__).resolve().parents[1]
CONFIG=json.loads((ROOT/"config.json").read_text(encoding="utf-8"))
PKT=timezone(timedelta(hours=5))
def score():
    return DreamScore(symbol="NEARUSDT", kind="scout", tier="scout",
        price=2.2525, regime="trending", total=82.75, eligible=True,
        entry=2.2525, stop=2.2097, target=2.3168, source="test")
class TestClaude2256(unittest.TestCase):
    def test_net_rr_gross_se_kam_aur_exit_mode_full(self):
        ch=new_challenge(CONFIG, created="2026-12-24")
        tr=open_challenge_trade(ch, score(), CONFIG,
            now=datetime(2026,12,24,20,8,tzinfo=PKT))
        self.assertTrue(0.9 < tr["net_rr"] < 1.5, tr["net_rr"])
        self.assertEqual(tr["exit_mode"], "full")  # balance 10 < 50
        # Claude 2026-12-25 04:56: basis v2 (post-entry 1m/5m)
        self.assertEqual(tr["mfe_mae_basis"],
                         "post_entry_closed_1m5m_v2")
        self.assertEqual(tr["mfe_mae_unit"], "price_R")
    def test_band_trade_r_basis_actual_r_intended_alag(self):
        ch=new_challenge(CONFIG, created="2026-12-24")
        now=datetime(2026,12,24,20,8,tzinfo=PKT)
        open_challenge_trade(ch, score(), CONFIG, now=now)
        closed=check_challenge_exit(ch, CONFIG, price=2.20, high=2.26,
            low=2.20, now=now+timedelta(hours=1))
        self.assertEqual(closed["r_basis"], "actual_recomputed")
        self.assertIn("r_intended", closed)
        self.assertLess(closed["r_multiple"], closed["r_intended"])
if __name__=="__main__": unittest.main()
