# Gate-Pass Margin Diary — sirf report

Chief hukm 2027-01-01 21:17 PKT (21:01 hourly idea, sirf Bot wala;
ISP aur Business skip): jo entry gate pass kare woh har gate se
kitna oopar pass hui, band natijay aur kharch ke baad net ke saath
log ho.

## Core

Tamam asal paper/shadow ledgers ke band trades (mirror
portfolio/daily dobara nahi ginay jatay). Har trade par record
shuda gate values ka margin: value, hadd, margin aur margin hadd
ke % mein.

Gates:

- Challenge: score >= 80, stop faasla <= 3.5%
- Cohort: volume >= 3x, RSI band (long 40-70, short 30-60),
  cost-cap target >= 3x round-trip cost (0.42%)
- Scalp (leverage/wallet): volume >= 1.5x, |momentum| >= 0.15%,
  anti-chase |momentum| <= 0.85%, cost-cap target >= 3x round-trip
  cost 2026-12-27 se pehle, 5x us ke baad (Chief 2026-12-26
  learning hukm)
- Har trade: RR >= 1.5 (entry/stop/target se hisaab)

Jo gate value record mein nahi, woh maloom_nahi hai — andaza
nahi. Sab se kamzor (sab se tang) margin bucket: tang <10%,
darmiyan 10-50%, mazboot >=50%, margin maloom nahi.

## 5 enhancements

1. Gate-wise band/win/lose/net/expectancy + margin ausat/median.
2. Tang pass (<10% margin) banam mazboot pass (>=50%) muqabla
   har gate par.
3. Win banam lose sab se kamzor margin ausat/median.
4. Source-wise hisaab.
5. Sample label (band 30 se kam "sample chhota, natija pakka
   nahi" warning), kharab/mirror ginti, atomic snapshot; diary
   fail ho to lagatar scan kabhi nahi rukta.

## Kahan nazar aayegi

- Mobile dashboard par **Gate-Pass Margin Diary** hissa, snapshot
  `docs/library/gate-pass-margin-diary.json` se; lagatar scan har
  job ke baad snapshot taaza karta hai.
- Command `gate-pass-margin-diary` hourly report ke liye satrein
  deti hai.

## Hadd

Sirf report hai — koi gate, volume>=3, 120-second hadd, entry,
exit, sizing ya risk qaida nahi badalta. Sirf farzi paisa; asal
paisa/login/order kabhi nahi. Tang pass ka natija kharab niklay
tab bhi qaida saboot + Chief hukm baghair nahi badlega.
