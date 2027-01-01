# Khuli Trade Umar/Target-Faasa Diary — sirf report

Chief hukm 2027-01-01 17:20 PKT (17:01 hourly idea, sirf Bot wala;
ISP aur Business skip).

Har khuli farzi trade ki umar, target/stop faasa (% aur R) aur
kharch andaza har ghantay (PKT ghanta bucket, dedupe) log hota hai:
`data/open_trade_diary_events.jsonl`, snapshot
`docs/library/open-trade-diary.json`, command `open-trade-diary`,
dashboard par Open Trade Diary hissa. Lagatar scan har job ke baad
snapshot taaza karta hai; fail ho to scan nahi rukta.

Kharch andaza farzi assumption hai: fee 0.05% + slippage 0.02% har
taraf notional (margin x leverage) par, funding 0.01%/8h umar ke
hisaab prorated. Net andaza = unrealized gross - kharch; target/stop
par band honay ka net andaza bhi pehle se dikhta hai. Ye andaza hai,
asal exchange fee ya pakkay net ka dawa nahi. Live qeemat na mile to
data_gap, purani qeemat ka andaza kabhi nahi.

Koi gate, entry, exit, sizing ya risk qaida nahi badalta. Sirf farzi
paisa; asal paisa/login/order kabhi nahi.
