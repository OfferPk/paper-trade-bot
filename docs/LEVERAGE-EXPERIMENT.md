# Leverage Shadow Experiment (50x / 100x, 1m/3m/5m scalp)

Chief hukm 2026-12-24 22:53 PKT: "Bot ki deakhny ki salahiyat ko tez Karo 5mint 3mint 1mint k chart py trade kary 50x 100x leverage sy quick profit chahyee humy daily"

## Sakht hadd

- Yeh **sirf shadow experiment** hai, alag farzi ledger `data/leverage_experiment.json` mein. Asal paisa, asal account, asal order, exchange login ya API key ka koi rasta is code mein hai hi nahi.
- Live 1,000 USDT spot account (8-point checklist, risk 0.5%) aur 10 USDT dream challenge apnay qaiday par barqarar hain — leverage experiment unhein haath nahi lagata.
- Sirf **band (closed) candles** signal mein jati hain, lookahead mana hai. MEXC spot par 3m interval nahi milta, is liye 3m/5m band 1m candles se bantay hain (adhoora bucket gira diya jata hai).
- **Quick profit ki zamanat nahi.** Maqsad asal natija exact ginti mein dikhana hai taake faisla saboot par ho, khwab par nahi.

## Saaf hisaab: liquidation kitni qareeb hai

Isolated margin andaza (long), maintenance margin assumption 0.5%:

| Leverage | Liquidation tak ulta move | Margin 1 USDT par notional | Fees+slippage round trip* | Margin ka % |
|---:|---:|---:|---:|---:|
| 50x | takreeban **1.5%** neechay | 50 USDT | takreeban 0.07 USDT | **7%** |
| 100x | takreeban **0.5%** neechay | 100 USDT | takreeban 0.14 USDT | **14%** |

\* Taker fees assumption 0.05% entry+exit aur slippage 0.02% dono taraf, **notional par** — yehi woh bojh hai jo quick profit ko kha jata hai. Funding assumption 0.01% per 8 ghantay, waqt ke hisaab se prorated. Sab farzi assumption hain, kisi exchange ki asal fee ya liquidation formula ka dawa nahi; asal exchange par maintenance tier, mark price aur liquidation fee isay aur sakht kar sakti hai.

Matlab saaf hai: 100x par sirf 0.5% ki aam si ulta harkat poora margin le jati hai, aur trade shuru hotay hi fees margin ka 14% kha chuki hoti hain. Isi liye stop liquidation se pehle aur mehfooz faaslay par hona lazmi hai, warna signal reject ho jata hai.

## Design

- **Tez scan:** universe ke behtreen candidate + watchlist (zyada se zyada 30 coins), 1m band candles; 3m/5m unhi se bantay hain.
- **Scalp signal (long only, tamam sharaait lazmi):** 5m EMA9 > EMA21, qeemat 5m VWAP se oopar, 5m momentum kam az kam 0.15%, 5m volume ratio kam az kam 1.5, 3m EMA9 > EMA21, 1m EMA9 > EMA21 aur qeemat 1m VWAP se oopar. Stop 5m ATR se (kam az kam 0.25%), target stop ka 1.5 guna.
- **Do sleeve, muqabla saaf:** 50x aur 100x har ek alag farzi 10 USDT se shuru; har signal par dono ka hisaab record hota hai. 100x gate par ruk sakti hai jabke 50x khul jaye — yehi muqabla asal saboot hai.
- **Risk haddain:** margin balance ka 10% per trade (martingale mana — haar ke baad margin nahi barhta), rozana nuqsan hadd initial ka 20%, zyada se zyada 10 trades roz, time-stop 60 minute, stop liquidation faaslay ke 0.7 guna se zyada door ho to reject, target round-trip cost ke 3 guna se kam ho to reject.
- **Liquidation haar hai:** poora margin nuqsan ginna jata hai, wajah record hoti hai. Balance khatam ho to sleeve halt, report mein saaf dikhta hai.
- **Daily quick profit ka asal hisaab:** `leverage-report` mein har sleeve ka aaj ka net fees ke baad, kul costs, expectancy, win/lose/liquidation ginti aur sab se bara nuqsan exact aata hai.

## Chalana

```bash
export PYTHONPATH=src
python3 -m paper_trade_bot scalp-scan            # dry-run, koi ledger nahi badalti
python3 -m paper_trade_bot scalp-scan --execute  # sirf leverage shadow ledger
python3 -m paper_trade_bot leverage-report
```

## Asal paisay ki shart

Wahi sakht pass shartein jo dream engine ki hain: kam az kam 150–200 paper trades, fees ke baad positive expectancy, profit factor 1.5+, max drawdown 12% se kam, aur Chief ka khud hukm. Is experiment ka natija akela asal leverage ki ijazat nahi hai — pehle saboot, phir faisla Chief ka.
