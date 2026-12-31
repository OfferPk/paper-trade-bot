# Exit-Reason Audit Pack

Chief hukm 2027-01-01 00:31 PKT (00:01 hourly idea). Sirf report
hai — koi gate, volume≥3, 120-second hadd, entry, exit, sizing
ya risk qaida nahi badalta. Sirf farzi paisa.

## Kya ginna hai

Tamam asal paper/shadow ledgers ke band trades exit wajah category
wise: stop, target, time_exit, liquidation, partial/trailing,
data_gap, deegar. Har category band/win/lose, net/gross/costs,
expectancy, profit factor, win %, ausat jeet/haar, kul band aur
kul nuqsan ka hissa, hold duration ausat/median/kam/zyada.

Daily-target aur $1000 portfolio mirror records kul ginti mein
dobara nahi ginay jatay; mirror tadaad data-quality satar mein
dikhti hai.

## 5 enhancements

1. Asal raw exit_reason alag (stop vs stop-loss, time_stop vs
   time-stop naam ka farq chhupa nahi).
2. Har category source/timeframe/direction/session breakdown.
3. Hold duration minute hisaab har category.
4. Expectancy/PF/win%/costs/nuqsan hissa.
5. Sample label, mirror/kharab ginti, atomic snapshot; fail ho
   to lagatar scan nahi rukta.

## Kahan dikhega

- Mobile dashboard par **Exit Reason Audit** hissa, snapshot
  `docs/library/exit-reason-audit.json` se; lagatar scan har job
  ke baad taaza karta hai.
- Command `exit-reason-audit` hourly report ke liye satrein deti
  hai.

## Saboot ki hadd

Exit wajah par dawa tab jab stop, target aur time_exit har ek
mein kam az kam 20 band trade hon aur source/ticket size ka farq
parkha jaye. Is se pehle sirf ishara hai, qaida Chief ke faislay
baghair nahi badalna.
