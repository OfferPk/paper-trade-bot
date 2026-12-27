# Best-of-Best Reset — 2026-12-27

Chief hukm 12:08-12:12 PKT: seekhna asal mein badlo, insaan ko
haraana hai to wohi ghalti dobara nahi; tartib agla ghanta 15
minute, phir 30 minute, phir 1 hour; daily 10 se 100 bana kar
out; focus sirf profit, jo cohort haar de ruk jaye. Sirf
paper/shadow farzi paisa, asal paisa/login/order kabhi nahi,
jeet ka waada nahi.

## Kya band kiya

- **5m scalp entry BAND** — signal sirf observation/log hoga,
  nayi scalp trade nahi khulegi. Khuli trade (50x DOSUSDT) ka
  exit jaanch barqarar hai.
- Wajah saboot: ek saal 5m backtest band 3932, win rate 38.4%,
  expectancy -1.6301, costs nuqsan ka 86%, gross manfi.

## Rotation tartib (PKT)

Anchor 2026-12-27 13:00 PKT se: 13:00 **15m**, 14:00 **30m**,
15:00 **60m**, 16:00 15m... Hourly cron `cohort-scan --execute`
chalaye, timeframe code khud waqt se chunta hai. Teeno cohort
alag ledger ginti (`data/cohorts.json`), costs/gross/net alag,
entry report mein timeframe lazmi.

## Nayi strategy (pehle se tay, parameter ghumana band)

Trend EMA50/200, EMA20 pullback reclaim, volume ratio >=3,
RSI long 40-70 / short 30-60, anti-chase EMA20 se 1 ATR hadd,
stop 1.5 ATR, target 2R, max-hold 24 ghantay sab se pehle,
margin 20 leverage 5x notional 100, cost cap target >=3 guna
round-trip cost (7 guna par 15m mein 0 trade saboot mila, target
0.98% ATR stop se poora nahi hota tha — hisaab se badla,
munafay ke liye nahi ghumaya). Ek khuli trade per cohort,
rozana zyada se zyada 3 trade aur 20 USDT nuqsan hadd per cohort.

## Post-mortem checklist (code mein lazmi)

Har haar ki wajah darja bandi sabak qaida banti hai
(`postmortem_rules`): kamzor momentum block, late entry
anti-chase, stop qareeb block, fees cost cap, trend against
block, volume tasdeeq. Haar ke baad usi coin **flip re-entry
240 minute band**, revenge entry 120 minute band, ek coin par
7 din mein 3 haar hon to coin 24 ghantay band.

## Profit gate

Cohort ki band trades 10 ya zyada hon aur net manfi/sifar ho to
cohort band — haar wala aagay nahi chalega. Munafa wala chalega.
Chhota sample sirf note hai.

## Ek saal backtest natija — gate FAIL, saaf likha hai

10 coins (BTC ETH SOL BNB XRP LINK AERO NEAR CRV HYPE), OKX
public 15m band candles bina key (Binance mirror bulk par 418
rok), 30m/1H 15m se aggregate, AERO sirf 4389 candles (listing
baad ki), baqi 35039 har ek. Walk-forward: pehle 2/3
in-sample, aakhri 1/3 out-of-sample. Gate: OOS Gross PF>=1.25,
Net PF>=1.15, OOS band >=30, kul expectancy musbat.

| TF | Band | Win | Lose | Gross | Costs | Net | GrossPF | NetPF | Expectancy | DD | OOS GrossPF | OOS NetPF | Gate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 15m | 597 | 225 | 372 | +45.5982 | 85.5314 | -39.9330 | 1.185 | 0.867 | -0.0669 | 50.7573 | 1.329 | 1.002 | FAIL |
| 30m | 292 | 90 | 202 | -16.5404 | 42.6313 | -59.1716 | 0.911 | 0.725 | -0.2026 | 64.4099 | 1.094 | 0.896 | FAIL |
| 60m | 123 | 36 | 87 | -44.3751 | 18.4700 | -62.8451 | 0.661 | 0.562 | -0.5109 | 64.7085 | 0.798 | 0.701 | FAIL |

Sach: 15m pehli strategy hai jis ka **gross musbat** hai aur OOS
Gross PF 1.329 gate se oopar hai, lekin costs gross ko kha kar
net manfi kar deti hain. 30m/60m gross bhi manfi hai. Chief ki
try manzoori par cohort paper trial sakht gates ke saath chalega,
lekin ye gate pass nahi hai — profit gate 10 band trades ke baad
haar walay cohort ko rok dega. Data: `data/reset_backtest.json`.

## Daily 10 se 100 cohort

Alag ledger `data/daily_target.json`, rotation ke saath jura:
din 10 farzi se shuru, margin poora balance, leverage 20x,
target 100 miltay hi din **out** (target_hit), balance 5 ya
neechay to **loss_out**, rozana zyada se zyada 12 trade.
Exact ginti: kitnay din target, kitnay nuqsan-out, kitnay
expired — `daily_line` har report mein.

Sach hisaab: roz 10x ka matlab har din balance 10 guna. 20x par
ek stop (1.5 ATR, takreeban 0.75% qeemat) balance ka takreeban
15% khata hai, target (2R) takreeban +30% deta hai, costs har
trade notional ka 0.14% yani balance ka 2.8% hain. 10 se 100
tak takreeban 9-10 saaf jeeton ki lari chahiye baghair bari haar
ke — backtest win rate 37.7% par ye bohat mushkil hai, aksar din
target nahi milega. Ye paper parakh hai, waada nahi.

## Guides tajweez parkh

Gemini gate (Gross PF>=1.25, Net PF>=1.15, 5m retire) implement
hai. Claude entry parkhna aur ChatGPT survival pehle checklist
aur profit gate mein hain. Qaida badalnay wali koi tajweez
Chief faislay baghair implement nahi hui; cohort trial Chief ki
try manzoori par hai.
