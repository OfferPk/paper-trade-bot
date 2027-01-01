# Long/Short Signal Balance Diary

Chief hukm 2027-01-01 09:45 PKT (09:01 hourly idea): har ghantay long aur short signal ki alag ginti log mein rakho. Sirf report hai, qaida tabdeeli nahi.

## Core

Asal paper/shadow signal logs se unique signal events ghanta-war PKT long/short ginti mein aatay hain. Wallet aur leverage ek hi scalp candle/signal do jagah likhtay hain, is liye symbol+candle+timeframe par dedupe hota hai aur sources alag darj rehtay hain. Direction darj na ho to `maloom_nahi`, andaza nahi.

## 5 enhancements

1. Is ghantay, aaj, pichlay 24 ghantay aur kul balance.
2. Source aur timeframe wise long/short breakdown.
3. Khulay signal banam rukay signal alag ginti.
4. Har direction ke top coins aur aakhri signal.
5. Imbalance/sample label, dedupe/data-quality ginti, atomic dashboard snapshot; fail ho to scan kabhi nahi rukta.

## Kahan dikhega

Mobile dashboard par **Signal Balance Diary** hissa, snapshot `docs/library/signal-balance-diary.json` se. Lagatar scan har job ke baad snapshot taaza karta hai. Command: `signal-balance-diary`.

## Saboot ki hadd

Long/short balance ka ishara kam az kam 20 maloom-direction signal par hai. Source/timeframe farq parkhay baghair qaida nahi badalna. Koi gate, volume≥3, 120-second hadd, entry, exit, sizing ya risk qaida nahi badalta. Sirf farzi paisa.
