# Capital Drawdown Diary

Chief hukm 2027-01-01 14:07 PKT (14:01 hourly idea, sirf Bot wala;
ISP aur Business skip): $1000 portfolio aur cohort ki sab se bari
capital girawat kharch ke baad net ke saath roz log ho, taake musbat
expectancy ke saath khatra bhi saboot se nazar aaye.

Sirf report hai — koi gate, volume, 120-second hadd, entry, exit,
sizing ya risk qaida nahi badalta. Sirf farzi paisa; asal
paisa/login/order kabhi nahi.

## Core

- Equity curve band trades ke net pnl (kharch ke baad) se banti hai.
  Portfolio shuru 1000 farzi se, cohort 15m/30m/60m alag aur
  majmooi cumulative net curve shuru 0 se (reset.py wala hisaab).
- Peak-to-trough sab se bari girawat USDT aur peak ke % mein, peak
  aur trough equity aur waqt PKT ke saath.
- Roz log (PKT tareekh): din band/win/lose, din net, din aakhir
  equity, us din tak sab se bari girawat, peak se girawat.
- Khuli trade equity mein shamil nahi — natija abhi nahi, andaza
  nahi.

## 5 Enhancements

1. Abhi peak se girawat, wapas peak tak recovery % darkaar,
   underwater haalat aur kab se.
2. Roz log aakhri 30 din dashboard par aakhri 7 din dikhta hai.
3. Expectancy, win %/lose %, gross/kharch/net har hisse ke saath —
   naya hadaf (kharch baad musbat expectancy, capital munafa) aur
   khatra ek nazar mein.
4. Sab se lambi haar lari aur sab se lambi underwater muddat
   (ghantay, band trade points par).
5. Sample label (`band_trade_20_se_kam_saboot_nahi` jab band < 20),
   kharab record ginti, atomic snapshot; diary fail ho to lagatar
   scan kabhi nahi rukta.

## Kahan nazar aayegi

- Dashboard https://offerpk.github.io/paper-trade-bot/ par
  **Capital Drawdown Diary** hissa, snapshot
  `docs/library/capital-drawdown-diary.json` se; lagatar scan har
  job ke baad snapshot taaza karta hai.
- Command `capital-drawdown-diary` hourly report ke liye satrein
  deti hai.

Cohort % peak equity par hai; peak 0 ho to % `—` hai, andaza nahi.
