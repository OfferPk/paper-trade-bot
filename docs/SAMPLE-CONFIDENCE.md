# Sample-Size Confidence Nishan

Chief hukm 2027-01-01 16:16 PKT (16:01 hourly idea, sirf Bot wala;
ISP aur Business skip): har expectancy ke saath band trade ginti,
aur band 30 se kam ho to "sample chhota, natija pakka nahi"
warning, taake 1–2 jeet ko kamyabi samajhne ki ghalti na ho.

Sirf report hai — koi gate, volume, 120-second hadd, entry, exit,
sizing ya risk qaida nahi badalta. Sirf farzi paisa; asal
paisa/login/order kabhi nahi.

## Core

- $1000 portfolio aur cohort 15m/30m/60m alag + majmooi: har
  hisse ki expectancy (kharch ke baad net / band) band ginti ke
  saath, maslan `expectancy +1.9081 (band 1 · sample chhota,
  natija pakka nahi)`.
- Band 30 se kam ho to warning lazmi; 30 ya zyada par warning
  nahi, darja likha aata hai.
- Portfolio Report ki har expectancy satar (kul + muddat-war) par
  bhi yehi nishan lagta hai.

## 5 Enhancements

1. Confidence darja: 0 `data_nahi`, 1–9 `bohat_chhota`, 10–29
   `chhota`, 30–99 `ibtidai`, 100+ `behtar_zamanat_nahi` (100+
   par bhi munafa pakka nahi).
2. 30 band tak kitni baqi aur progress %.
3. Win % ka Wilson 95% interval — 1/1 jeet 100% dikhti hai magar
   interval ka neechla sira ~21% hai, yehi chhotay sample ka
   saboot hai.
4. Expectancy ka 95% interval (band ≥ 2); interval sifar ko
   chhoota ho to `edge pakka nahi` label.
5. Kharab record ginti, atomic snapshot; fail ho to lagatar scan
   kabhi nahi rukta.

## Kahan nazar aayega

- Dashboard https://offerpk.github.io/paper-trade-bot/ par
  **Sample Confidence** hissa, snapshot
  `docs/library/sample-confidence.json` se; lagatar scan har job
  ke baad snapshot taaza karta hai.
- Command `sample-confidence` hourly report ke liye satrein
  deti hai.
