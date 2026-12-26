# Seekhne Wala Loop — ghaltiyon se profitable

Chief hukm 2026-12-26 11:04 PKT: "Ghaltiyo sy seakho khud ko
profitable bnaow". Sirf paper/shadow farzi paisa, asal
paisa/login/order kabhi nahi. Risk hadd barhana, daily-loss naram
karna ya leverage barhana is loop mein nahi hai.

## Saboot (2026-12-26, kul band 52 win 16 lose 36)

- Net -26.7655 USDT, kul costs 17.1535 USDT. Wallet audit:
  gross -1.79, costs 11.21, net -13.01 — nuqsan zyada tar costs se.
- Sabak wajah wise (primary lesson): stop_qareeb 18 band net
  -22.0981; kamzor_momentum 7 band 0 win net -16.2545;
  late_entry 4 band net -1.1778; jeet_pattern 16 band net +13.8028.
- Pattern: momentum <0.30 band 7 win 0 lose 7 net -16.2545;
  momentum 0.60-0.85 band 12 net +2.2151 (wahid munafa band);
  volume <2 band 11 net -10.9919 expectancy -0.9993;
  100x band 15 win 4 lose 11 net -3.1470, costs margin ka ~14%.

Note: ek hi signal kai ledgers (50x/100x/wallet) mein ginna jata
hai, sample correlated hai — ginti saboot hai, azaad sample nahi.

## Kya laga

1. **Pattern scorecard** (`learning.py`, `learning-report`
   command, `data/learning_scorecard.json`): simt, leverage,
   momentum band, volume band, score band, tier, session, source —
   har pattern band/win/lose/win-rate/net/expectancy/costs.
   Scorecard har scalp scan taaza banta hai, is liye har band
   trade ke baad khud update hota hai. Hourly report ke liye
   ek satar: "Seekha sabak: ...".
2. **Gate** (config `learning`): min_sample 5 se kam band par
   sirf note (overfit hifazat). Net manfi + win-rate 20% ya kam
   pattern **block** (momentum <0.30). Net manfi + expectancy
   -0.50 ya neechay pattern **aadha size** sleeves mein
   (volume <2); wallet ticket fixed 20 hai is liye aadha pattern
   wallet mein skip. Jeet pattern **tarjeeh** — signal tartib
   expectancy se tay hoti hai. Size scale kabhi 1 se zyada nahi.
3. **Fees hal — cost cap**: target round-trip cost ka kam az kam
   **5 guna** lazmi (pehle 3 guna). Round-trip cost 0.14% hai,
   yani target faasla kam az kam 0.70%. Kam trades, zyada quality.
   Maker-style entry model nahi lagaya: band candle data se maker
   fill sabit nahi hota, assumption par jeet ginna dhoka hoga.
4. **100x jaiza**: band 15 win 4 lose 11 net -3.1470, costs
   margin ka ~14% har trade. Retire ki tajweez saboot ke saath
   note hai, faisla Chief ka hai — khud band nahi kiya.

## Hadd

- Chhota sample qaida nahi badalta; score 85+ band 4 abhi note hai.
- Short trades abhi band 0 hain, simt ka saboot sirf long ka hai.
- Qaida tabdeeli is hukm ke andar shadow tak mehdood hai; live
  1,000 USDT aur challenge qaiday nahi badlay.
