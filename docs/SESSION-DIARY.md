# Session / Time-of-Day Diary — sirf report, qaida nahi

Chief hukm 2026-12-31 22:40 PKT (22:01 hourly ideas): har band
trade ka waqt alag ginti mein rakho taake saboot mile ke nuqsan
kisi khaas waqt/session mein zyada hai ya nahi.

## Tareeqa

- Asal paper/shadow ledgers ke tamam band trades entry waqt PKT
  ke chaar 6-ghantay session mein ginay jatay hain:
  **raat 00-06, subha 06-12, din 12-18, shaam 18-24 PKT**.
- Har session: band, win, lose, breakeven, liquidation, win
  ratio, net/gross PnL, costs, expectancy, ausat jeet/haar,
  profit factor, kul band aur kul nuqsan ka hissa.
- Daily-target aur $1000 portfolio mirror records hain; wahi
  trade cohort/danger ledger mein pehle se hai, is liye kul
  ginti mein dobara nahi ginay jatay. Chhoray gaye mirror
  duplicate ki tadaad data-quality satar mein dikhti hai.
- 50x, 100x aur wallet alag farzi sleeve/ticket records hain;
  purani kul ginti ki tarah alag ginay jatay hain.
- Kharab waqt ya PnL wala record andazay se nahi jora jata.

## 5 enhancements

1. Entry session ke saath exit session bhi alag ginti.
2. 24 ghantay aur hafta ke din wise entry ginti.
3. Source, timeframe aur direction wise breakdown.
4. Profit factor, ausat jeet/haar, costs aur nuqsan hissa.
5. Sample/evidence label: khaas waqt ka dawa tab jab har session
   mein kam az kam 20 band trade hon aur source/ticket size
   ka farq parkha jaye; is se pehle sirf ishara.
   Mirror-duplicate/kharab record ginti aur atomic snapshot;
   diary fail ho to lagatar scan nahi rukta.

## Kahan dikhta hai

- Mobile dashboard https://offerpk.github.io/paper-trade-bot/
  par **Session Diary** hissa (snapshot
  `docs/library/session-diary.json`, lagatar scan har job ke
  baad taaza karta hai; dashboard live GitHub push/merge ke baad)
- Command `session-diary` hourly report ke liye satrein deti hai

## Qaiday barqarar

Ye sirf jaanch/report hai. Koi gate, volume>=3, 120-second hadd,
entry, exit, sizing ya risk qaida nahi badalta. Sirf farzi paisa;
asal paisa, login ya order kabhi nahi.
