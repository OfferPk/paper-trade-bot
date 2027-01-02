# 10 Diary Pack — Gemini HAAN walay ideas (sirf report)

Chief hukm 2027-01-02: baqi 19 Bot ideas par Gemini HAAN walay
implement, NA skip, dobara poochna nahi. Sirf paper/farzi paisa;
asal paisa/login/order kabhi nahi. Koi gate, volume>=3, 120s
hadd, size, entry ya exit qaida nahi badla.

HAAN: 11 expectancy-after-costs, 25 cost-share, A missed-slot,
15 entry slippage, B/20 funding log (ek), 19 ek-waqt exposure,
12 signal-time spread (22 jama), 13 duration vs net (23 jama),
18 stop-distance (6-pack No.3 stop-faasa mein jama, raw stop%
save). NA skip, repeat nahi: 14 session/regime, 16 liquidity,
17 price-level, 21 hafta-din, 24 loss-streak, C correlation,
D duplicate-skip.

Commands: `expectancy-after-costs-diary`, `cost-share-diary`,
`missed-slot-diary`, `entry-slippage-diary`, `funding-diary`,
`exposure-diary`, `signal-spread-diary`, `duration-net-diary`.
Dashboard par **10 Diary Pack** hissa, snapshot
`docs/library/ten-diary-pack.json` + har diary alag snapshot;
lagatar scan har job baad taaza karta hai.

Sachai: jo record mein nahi woh maloom_nahi; funding running
cost sirf estimate flag ke saath andaza; bid/ask record nahi is
liye spread cross-exchange log se; bucket natija band 30 se kam
pakka nahi.

## Funding accrual (21:01 HAAN, 2027-01-02)
Khuli farzi trade ka funding accrual har cohort scan par mojooda funding diary mein hi log hota hai (`data/funding_accrual_events.jsonl`), alag pipeline nahi, extra API call nahi. Discrete settlement events (8h boundary 05/13/21 PKT) aur interim estimates hamesha alag ginti mein hain; jama shuda cost sirf settlement kul + har khuli trade ka aakhri interim hai, purane interim snapshot kabhi jama nahi hote (double-count hifazat). Rate scan/record se na mile to 0.01%/8h assumption estimate flag ke saath — asal exchange funding ka dawa nahi. Long positive rate par cost deta hai, short leta hai (cost manfi). Sirf report, qaida nahi badalta, paper farzi hi.
