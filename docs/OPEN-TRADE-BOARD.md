# Open-Trade Umar/Faasla Board

Chief hukm 2027-01-01 01:15 PKT (01:01 hourly idea, ISP skip,
Business Scraper aur Paper Bot implement): khuli farzi trade kitni
dair se hai aur stop/target se kitni door, ek satar mein.

## Core
Tamam asal paper/shadow ledgers (challenge, leverage 50x/100x,
wallet_20, cohort 15m/30m/60m, danger skills, sympathy, live spot,
paper 1000→10000) ki khuli trades. Har trade: umar, live qeemat
(public ticker MEXC→Binance mirror→OKX, bina key/login), harkat %,
unrealized R, stop/target se faasla % aur R mein — ek satar.
Daily-target aur $1000 portfolio mirror records kul ginti mein
dobara nahi ginay jatay, mirror ginti alag dikhti hai.

## 5 enhancements
1. Max-hold deadline, bacha waqt, hold ka guzra hissa %.
2. Khatra label: `stop_qareeb` / `target_qareeb` (<0.25R),
   `darmiyan`, `stop_paar_exit_jaanch_pending` /
   `target_paar_exit_jaanch_pending` — sirf ishara, exit yahan
   kabhi nahi hota, asal exit scan hi karta hai.
3. Unrealized R aur farzi gross pnl (margin × leverage); fees
   band honay par lagegi, net ka dawa nahi.
4. Source/direction/timeframe breakdown, sab se purani aur stop
   ke sab se qareeb trade.
5. Live qeemat na mile to `data_gap`, purani qeemat ka andaza
   kabhi nahi; mirror/kharab ginti, atomic snapshot; fail ho to
   lagatar scan kabhi nahi rukta.

## Kahan dikhega
- Mobile dashboard https://offerpk.github.io/paper-trade-bot/
  par **Open Trade Board** hissa, snapshot
  `docs/library/open-trade-board.json` se. Lagatar scan har job
  ke baad snapshot taaza karta hai (live qeemat ke saath).
- Command `open-trade-board` hourly report ke liye ek satar har
  khuli trade par deti hai.

## Qaiday
Sirf report hai. Koi gate, volume≥3, 120-second hadd, entry,
exit, sizing ya risk qaida nahi badalta. Sirf farzi paisa; asal
paisa/login/order kabhi nahi.
