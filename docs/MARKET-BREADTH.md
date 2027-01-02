# Danger Market Breadth Diary

Chief hukm 2026-12-31 22:42 PKT (21:01 hourly idea): danger-skill
entry par market breadth snapshot log mein rakho, taake saboot mile
ke skill asal girti market mein kaam karti hai ya nahi.

**Sirf report hai — koi gate, volume>=3, 120-second hadd, entry,
exit, sizing ya risk qaida nahi badalta. Sirf farzi paisa; asal
paisa/login/order kabhi nahi.**

## Core

- Danger candidate aur asal danger entry, dono par snapshot banta
  hai. Candidate/entry chunna snapshot se nahi badalta.
- Snapshot cohort universe (10 coins) ki band candles se banta hai,
  signal wali dusri aakhri band candle tak — entry ke baad ki
  harkat shamil nahi, lookahead nahi.
- Har snapshot: coins ki tadaad, oopar/neechaay/barabar coins aur
  %, median/ausat 4-candle harkat, 24-candle median, BTC harkat,
  dispersion, sab se kamzor/mazboot coin.
- Event log `data/market_breadth_events.jsonl`, entry snapshot
  trade record (`market_breadth`) mein bhi mehfooz.
- Recording sirf asal execute scan par; dry-run par nahi.
  Recording fail ho jaye to scan/entry kabhi nahi rukta.

## Regime label (sirf report)

- `girti_market`: 70%+ coins neechay aur median 4-candle harkat
  -0.30% ya zyada neechay.
- `kamzor`: 60%+ neechay ya median -0.15% neechay.
- `barhti_market` / `mazboot`: is ka ulta.
- Warna `mili_juli`; data na ho to `data_nahi`.

## 5 enhancements

1. Regime label aur girti-market flag.
2. BTC harkat, median/ausat, dispersion, kamzor/mazboot coin.
3. SMA50 se neechay coins % aur 20-candle nayi low walay coins %.
4. Band trade outcome join: regime/skill wise band/win/lose/net/
   expectancy/profit factor, sample label ke saath.
5. Dedupe key, atomic dashboard snapshot, kharab satar skip,
   90 din retention, snapshot se pehle ki trade alag ginti.

## Kahan nazar aayega

- Mobile dashboard par **Market Breadth** hissa
  (`docs/library/market-breadth.json`, lagatar scan har job ke
  baad taaza karta hai).
- Command `market-breadth` hourly report ke liye satrein deti hai.

## Saboot ki hadd

Girti market mein skill kaam karti hai — ye dawa tab jab
`girti_market` regime mein kam az kam 20 band trade hon. Is se
pehle sirf ishara hai, qaida nahi badalna. Snapshot se pehle ki
band trade (AERO, CRV) aur snapshot se pehle khuli trade (XRP)
ka breadth andazay se nahi banaya jata; woh alag ginti mein hain.

## Counter-breadth tag (2027-01-02 19:01 XRP short)

2027-01-02 19:01 PKT XRPUSDT short entry par breadth 10/10 coins
oopar (100%, regime `barhti_market`) thi. Aisi entry ab
`counter_breadth=true` aur `breadth_alignment=counter_breadth` tag
ke saath candidate/entry event, khuli trade aur dashboard mein log
hoti hai. Hadd mazboot breadth hai: short ke khilaf 70%+ coins
oopar, long ke khilaf 70%+ coins neechay. Ye sirf tag/saboot hai;
entry qaida abhi nahi badla. Band natija alignment wise bhi alag
dikhaya jata hai taake counter-breadth entry ka asal net saboot se
parkha ja sakay.

## Counter-breadth aggregated summary (2027-01-02 20:01 Gemini HAAN)

Duplicate audit: counter tag aur alignment outcome pehle se thay;
asal gap raw-ratio column aur counter summary tha, alag diary
nahi banayi. Mojooda band-trade ledger (`band_trade_ledger`) mein
har band trade par exact raw-ratio column hai, maslan
`10/10 up · 0/10 down` — stored counts se banta hai, extra API
call nahi, 120s lag nahi barhta. Bina snapshot wali purani trade
par raw ratio `null` hai, andaza nahi.

`counter_breadth_summary` mein candidate/entry/khuli counter
ginti, band counter gross/costs/net, win/lose %, expectancy,
breadth-ke-saath muqabla aur expectancy farq hai. Chhota sample
label saaf hai; is summary se gate faisla nahi hoga jab tak band
sample bara (kam az kam 20) na ho, aur qaida tabdeeli phir bhi
saboot + Chief hukm se hi hogi.
