# Coin Repeat-Offender List

Chief hukm 2026-12-31 23:11 PKT (23:01 hourly idea): kis coin
par signal bar bar rukta hai ya nuqsan zyada hai, us ki list
banao.

**Sirf report hai — koi gate, volume>=3, 120-second hadd,
entry, exit, sizing, coin ban ya risk qaida nahi badalta.
Sirf farzi paisa; asal paisa/login/order kabhi nahi.**

## Core

- Har coin: band/win/lose, net/gross/costs aur rukay huay
  signal ki ginti ek jagah.
- Band trade asal paper/shadow ledgers se (daily-target aur
  $1000 portfolio mirror duplicate kul mein nahi).
- Rukay signal wallet/leverage/challenge/sympathy/cohort logs
  se; ek hi candle/signal ki duplicate satrein ek unique
  event, sources alag darj.

## 5 enhancements

1. Offender score sirf tartib ke liye: kul nuqsan ka hissa %
   + kul rukay signal ka hissa % (ban/qaida nahi).
2. Ruknay ki wajah category wise (cost, volume, rozana hadd,
   khuli trade, tasdeeq, momentum waghera) + top asal wajah.
3. Source, direction aur timeframe wise breakdown.
4. Expectancy, profit factor, win %, costs, ausat jeet/haar.
5. Sample/evidence label, dedupe/data-quality ginti, atomic
   dashboard snapshot; fail ho to scan kabhi nahi rukta.

## Kahan nazar aayega

- Mobile dashboard par **Coin Repeat Offenders** hissa
  (`docs/library/coin-offenders.json`, lagatar scan har job ke
  baad taaza karta hai).
- Command `coin-offenders` hourly report ke liye satrein deti
  hai.

## Saboot ki hadd

Coin par dawa/ban tab jab kam az kam 10 band trade hon aur
source/ticket size ka farq parkha jaye; 20+ rukay signal sirf
repeat ishara hai. Is se pehle sirf ishara hai, qaida Chief ke
faislay baghair nahi badalna.
