# Cross-Exchange Tasdeeq Fail Diary

Chief hukm 2027-01-01 10:19 PKT, sirf Bot idea; ISP/Business skip.

Har asal scalp signal par cross-exchange check ka natija
`data/cross_exchange_diary_events.jsonl` mein darj hota hai:
mexc primary qeemat, binance/okx har confirm koshish ka
pass/fail, confirm qeemat, spread %, 0.5% hadd aur wajah.

Dashboard snapshot `docs/library/cross-exchange-diary.json`,
command `cross-exchange-diary`. Lagatar scan har job ke baad
snapshot taaza karta hai.

Enhancements: ghanta/aaj/24h/kul ginti, exchange-wise
koshish/pass/fail/na-azmaya, spread ausat/median/p95/max,
coin/direction/timeframe breakdown, dedupe/atomic snapshot/
90 din retention/sample label.

Sirf report hai. Koi gate, 0.5% hadd, volume, 120-second
hadd, entry, exit, sizing ya risk qaida nahi badalta.
Sirf farzi paisa; asal paisa/login/order kabhi nahi.
Diary se pehle ki adhoori log satron se andaza nahi banaya.
