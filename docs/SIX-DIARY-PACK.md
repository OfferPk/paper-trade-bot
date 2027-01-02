# 6 Diary Pack — sirf report, qaida nahi badalta

Chief faisla 2027-01-02 10:02 PKT: Gemini HAAN walay 6 Paper Bot
ideas implement, baqi 19 skip (repeat nahi). Sab sirf
report/diary, paper/farzi hi, asal paisa/login/order kabhi nahi.
Entry/exit/gate/size qaida bilkul nahi badla.

## 1. Near-miss diary (`near-miss-diary`)
Core: sirf ek gate se rukay candidate ka shadow natija gate-wise.
Enhancements: (1) gate-wise band/win/net/expectancy, (2)
timeframe-wise, (3) pending ginti, (4) aakhri 10 near-miss,
(5) sample warning + sparse label. Shadow natija baad walay scan
ki live qeemat se hai (sparse), candle high/low ka dawa nahi;
farzi size margin 100, 5x, notional 500, cost 0.14% assumption.

## 2. Cost-killer report (`cost-killer-report`)
Core: band trade fee/slippage/funding hissa alag, gross banam net.
Enhancements: (1) cost ne jeet khayi ginti, (2) kharch margin/
notional % ausat, (3) win banam lose, (4) source-wise,
(5) halat label (cost edge kha rahi / gross bhi manfi / net
musbat). Scalar cost ka hissa maloom_nahi, andaza nahi.

## 3. Stop-faasa bucket (`stop-faasa-bucket`)
Core: stop faasla bucket (<0.25, 0.25-0.5, 0.5-1, 1-2, >=2%)
win/lose/net/expectancy. Enhancements: (1) bucket stop ausat/
median, (2) win banam lose stop ausat, (3) direction-wise,
(4) tang banam chaura expectancy farq, (5) sample halat label.

## 4. Volume histogram (`volume-histogram`)
Core: har cohort check volume ratio bucket (<1, 1-2, 2-3, 3+).
Enhancements: (1) hissa %, (2) ausat/median, (3) timeframe-wise,
(4) hadd ke sab qareeb 5, (5) gate pass hissa %. Volume>=3 gate
bilkul nahi badla, sirf taqseem ka saboot.

## 5. Data freshness diary (`data-freshness-diary`)
Core: candle umar aur live ticker waqt farq har cohort scan.
Enhancements: (1) ausat/median/p95/sab zyada, (2) umar buckets
(<=120s, 121-300s, >300s), (3) timeframe-wise, (4) source-wise,
(5) aakhri 10 check. 120s hadd nahi badli.

## 6. Zero-entry board (`zero-entry-board`)
Core: zero-entry streak ghantay + nearest candidate ek satar.
Enhancements: (1) aakhri entry waqt, (2) record scan ginti,
(3) entry walay check, (4) nearest gate/volume faasa,
(5) ek-satar board line.

## Data
Scan event log `data/six_diary_events.jsonl` cohort scan
(execute) se record hota hai, dedupe slot+symbol+timeframe par;
band-trade diaries asal ledgers se, mirror portfolio/daily
dobara nahi. Snapshot `docs/library/six-diary-pack.json` +
har diary ki alag snapshot; lagatar scan har job baad taaza
karta hai. Dashboard par "6 Diary Pack" hissa hai. Diary fail
ho to scan kabhi nahi rukta.
