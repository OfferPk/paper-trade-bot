# MAE/MFE Diary

Chief hukm 2027-01-01 21:06 PKT (20:01 hourly idea, sirf Bot wala;
ISP aur Business skip). Sirf report hai — koi gate, volume≥3,
120-second hadd, entry, exit, sizing ya risk qaida nahi badalta.

Har band farzi trade par entry ke baad sab se zyada khilaf harkat
(MAE, R mein) aur sab se zyada haq mein harkat (MFE, R mein) kharch
ke baad net ke saath log hoti hai, taake stop/target faasla saboot
se jaancha jaye.

## Sachai ki hadd

- Asal MAE/MFE sirf wahan jahan record mein darj hai
  (`asal_record`, challenge `mae_r`/`mfe_r`).
- Baqi trades mein andar ki harkat darj nahi, is liye sirf pakki
  hadd (`hadd_kam_az_kam`) di jati hai: stop exit par MAE kam az
  kam 1R, target exit par MFE kam az kam target R, warna exit
  harkat jitni hadd. Hadd asal qeemat nahi hai.
- Jo maloom nahi woh `maloom_nahi` hai, andaza nahi banaya jata.
- Mirror portfolio/daily trades dobara nahi ginay jatay.
- Band 30 se kam group par "sample chhota, natija pakka nahi"
  warning lazmi hai.

## Kahan nazar aayegi

- Dashboard https://offerpk.github.io/paper-trade-bot/ par
  **MAE/MFE Diary** hissa, snapshot
  `docs/library/mae-mfe-diary.json` se; lagatar scan har job ke
  baad snapshot taaza karta hai, fail ho to scan nahi rukta.
- Command `mae-mfe-diary` hourly report ke liye satrein deti hai.

Sirf farzi paisa; asal paisa/login/order kabhi nahi.
