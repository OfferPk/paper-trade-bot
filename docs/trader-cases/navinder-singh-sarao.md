# Navinder Singh Sarao — Trader Case

> ⚠️ **ILLEGAL SPOOFING WARNING CASE — yeh strategy copy karnay ke liye NAHI hai.** Spoofing (aisay orders lagana jinhein execute karnay ka irada hi na ho, sirf doosron ko dhoka de kar price hilana) America mein jurm hai. Is case mein trader ne wire fraud aur spoofing par guilty plea kiya, permanent trading ban laga, aur $38 million se zyada monetary sanctions hue. Paper Trade Bot ke liye yeh file sirf **defensive sabak** hai: order book mein jhooti supply/demand pehchanna aur aisay signal par trade na karna — khud spoofing karna kabhi nahi.
>
> Sirf PUBLIC published data. Private, stolen ya jhooti history nahi. Jahan exact entry price, exit price ya zaati profit/loss public record mein pakka nahi mila, wahan saaf **not-public** likha gaya hai.
> Tayyar: 2026-12-27. Har daaway ke saath source link diya gaya hai.

## Naam

- **Navinder Singh Sarao** — British futures trader, Hounslow, United Kingdom se; DOJ ke mutabiq guilty plea ke waqt umar 37 saal thi. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- Us ki company ka naam CFTC record mein **Nav Sarao Futures Limited PLC** hai, jo usi enforcement action mein defendant thi. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- 9 November 2016 ko us ne U.S. District Court (Northern District of Illinois) mein ek count wire fraud aur ek count spoofing par guilty plea kiya. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- Confidence: **High** — DOJ aur CFTC ke official public record par mabni hai.

## Market

- **E-mini S&P 500 futures (E-minis), Chicago Mercantile Exchange (CME)** — S&P 500 index par mabni stock index futures contract. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- CFTC ke mutabiq yeh near-month E-mini S&P 500 contract tha, jo duniya ke sab se popular aur liquid equity index futures contracts mein se ek hai. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- Crypto ya spot shares nahi — yeh regulated U.S. futures market thi, isi liye CFTC aur DOJ dono ka case bana. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- Confidence: **High**.

## Strategy (ILLEGAL — sirf samajhnay ke liye, copy karnay ke liye nahi)

- **Spoofing / dynamic layering:** Sarao ne automated trading program aur doosri techniques se E-mini market manipulate karnay ka iqrar kiya — hazaron aisay orders lagaye jinhein trade karnay ka irada nahi tha ("spoof orders"), taake jhooti barri supply/demand ka manzar banay aur doosray participants woh price/quantity par trade karein jo woh aam tor par na karte. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- **Dynamic layering program ki tafseel (CFTC order):** program aam tor par 4 se 6 ghair-mamooli baray sell orders order book mein lagata tha, har order ek price point ke faslay par, best asking price se kam az kam 3 ya 4 price points door se shuru karke. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- Jaise market price harkat karti, program tamam price levels par orders ko khud-ba-khud aur ek saath modify kar deta, taake orders best asking price se 3–4 price points door hi rahen aur execute na hon; aksar yeh baray layered orders sainkadon martaba modify hue phir cancel kar diye gaye. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- Is ke ilawa **back-of-queue program** bhi istemal hua jo baray orders lagata tha lekin CME matching functionality ka faida utha kar execution ka chance kam se kam rakhta tha, aur **manual spoofing** bhi hui — baray orders lagana aur cancel karna baghair execution ke iraday ke. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- **Asal (genuine) orders spoof ke saath:** jab market reaction aata, Sarao aksar asal orders execute karta — aam tor par artificially low price par buy ya artificially high price par sell — aur spoof orders ke qareeb waqt mein genuine orders buy/sell karke baray trading profits banaye. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- CFTC order ke mutabiq spoof orders ka maqsad aur asar dono yahi tha ke E-mini price artificially depress ya inflate ho, aur aksar in artificial prices ke baad wohi orders execute hue jin se defendants ko faida hua. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- **Scale:** CFTC order ke mutabiq kam az kam 12 din (27 April 2010 – 10 March 2014) successful manipulation hui, April 2010 – 17 April 2015 ke darmiyan tens of thousands martaba manipulation ki koshish hui, aur 16 July 2011 – 17 April 2015 ke darmiyan tens of thousands spoof bids/offers lagaye gaye. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- Confidence: **High** — yeh sab guilty plea aur CFTC consent order mein admitted findings hain, sirf ilzam nahi.

## Indicators / Tools

- **Koi technical indicator set (RSI, MACD, moving average waghera) Sarao ke naam se public tor par pakka sabit nahi mila — not-public / not verified.** Us ka "tool" chart indicator nahi, order book ko jhoota dikhanay wala automated program tha.
- **Order book imbalance:** spoof orders se supply/demand ka materially false aur misleading impression banana hi asal mechanism tha, taake doosray participants react karke buy/sell karein. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- **Best ask se fasla:** layered orders ko best asking price se 3–4 price points door rakhna aur price harkat ke saath modify karte rehna — yeh execution se bachnay ki technique thi. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- **Modification count vs execution:** Flash Crash walay din program ke orders 81,000 se zyada martaba modify hue lekin sirf 81 lots execute hue — yeh ratio hi spoofing ki pehchan hai. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- **Sell-side share:** Flash Crash walay din us ke orders order book ki poori sell-side ka 20–29% thay — ek hi participant ka itna hissa ghair-mamooli hai. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- Confidence: **High** order-book mechanics par; **High** ke fixed TA indicator set not-public hai.

## Risk Qaida

- **Yahan "risk" market risk se zyada legal risk tha — aur wohi sab se bara sabit hua:** guilty plea wire fraud + spoofing par hua, jo DOJ ke mutabiq paanch saal se zyada ke scheme se jura tha. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- **Permanent trading aur registration ban:** CFTC consent order ne Sarao par Commodity Exchange Act ki mazeed khilaf-warzi ki permanent pabandi aur permanent trading/registration bans lagaye. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- **Monetary sanctions:** $25,743,174.52 civil monetary penalty aur $12,871,587.26 disgorgement — kul $38 million se zyada. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- **Extradition aur qaid:** woh 7 November 2016 ko United States extradite hua. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash) Sentencing se pehlay woh 2015 mein UK prison mein chaar mahinay guzar chuka tha. [Source](https://www.dechert.com/knowledge/news/2020/1/dechert-represents-london-based-trader-navinder-singh-sarao.html)
- **Saza (28 January 2020):** Judge Virginia Kendall ne "time served" ki saza di, release ki shart ek saal home confinement thi — yani UK ke chaar mahinon se zyada prison nahi. [Source](https://www.dechert.com/knowledge/news/2020/1/dechert-represents-london-based-trader-navinder-singh-sarao.html) Prosecution aur defence dono ne mazeed jail time na denay ki sifarish ki thi, cooperation ki wajah se. [Source](https://www.thenationalnews.com/business/markets/british-flash-crash-trader-sentenced-to-home-incarceration-for-one-year-1.971096)
- Yeh narmi cooperation aur zaati halaat ki wajah se mili — yeh koi guarantee nahi ke spoofing par saza halki hogi; shuruaat mein charges 100 saal se zyada qaid tak ja sakte thay. [Source](https://www.dechert.com/knowledge/news/2020/1/dechert-represents-london-based-trader-navinder-singh-sarao.html)
- Exact stop-loss %, max drawdown % ya per-trade risk % Sarao ke naam se public pakka **not-public** hai — koi number yahan invent nahi kiya gaya.
- Confidence: **High** ban, sanctions, extradition aur saza par; **High** ke risk percentages not-public hain.

## Entry Rule (ILLEGAL pattern — pehchan ke liye)

- **Published legal/mechanical entry rule: not-public** — aur jo pattern public hai woh ghair-qanooni hai, is liye bot mein istemal ke liye nahi likha ja raha, sirf pehchan ke liye.
- Public record ke mutabiq pattern yeh tha: pehlay baray spoof sell orders best ask se 3–4 price points door lagaye jatay, price ke saath modify hote rehte taake execute na hon, aur jab doosray participants react karke price artificially gir jati to genuine buy order artificially low price par execute hota; ulta pattern artificially high price par genuine sell ke liye bhi istemal hua. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf) [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- Exact entry price, order size per trade ya timing formula public record mein pakka **not-public** hai.
- Confidence: **High** pattern par (admitted findings); **High** ke exact prices not-public hain.

## Exit Rule (ILLEGAL pattern — pehchan ke liye)

- **Spoof orders ka "exit" cancel karna tha:** layered orders aksar sainkadon martaba modify honay ke baad eventually cancel kar diye jatay thay, execute honay se pehlay. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- **Genuine orders ka exit:** genuine buy/sell spoof orders ke qareeb waqt mein execute karke profit liya jata tha. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- Koi published stop-loss ya take-profit formula **not-public** hai.
- Confidence: **High** cancel-based exit par; **High** ke exact exit prices not-public hain.

## Mashhoor Case 1 — Flash Crash Day, 6 May 2010

- **Background:** 6 May 2010 ko Dow Jones Industrial Average paanch minute mein 600 points gira — yeh wohi din hai jise "Flash Crash" kaha gaya. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- **Entry (spoof side, public):** us din Sarao ne kam az kam 85 spoof sell orders lagaye jo mukhtalif auqaat mein market mein nazar aanay walay tamam E-mini sell orders ke 20% se kahin zyada thay — yeh us ka apna iqrar hai. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- CFTC order ke mutabiq dynamic layering program us din kul 4 ghantay 25 minute se zyada chala, orders 81,000 se zyada martaba modify hue, sirf 81 lots execute hue, aur 1:40 p.m. CT par cancel honay se pehlay yeh orders takreeban $170 million se $200 million se zyada ki persistent downward pressure aur sell-side ka 20–29% thay. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- **Exit:** spoof orders 1:40 p.m. CT par cancel hue. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf) Genuine orders ki exact entry/exit prices us din ke liye **not-public** hain.
- **Profit (us ek din ka exact): not-public** pakkay official record mein is file ke sources se sabit nahi mila — is liye koi number invent nahi kiya gaya.
- **Causation par ehtiyaat:** CFTC order ke mutabiq Sarao ke actions ne extreme order book imbalance mein hissa dala, aur liquidity ki kami ne doosray market events ke saath mil kar E-mini price crash mein directly contribute kiya. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf) Lekin SEC/CFTC ki 2010 joint report ne crash ka trigger ek baray trader ka computer sell program bataya tha — 75,000 E-mini contracts, takreeban $4.1 billion, 20 minute mein bechay gaye. [Source](https://www.lexology.com/library/detail.aspx?g=80878e65-2bbd-4668-b7c5-38a956a47ea0) Yani "Sarao ne akelay Flash Crash kiya" kehna durust nahi; admitted jurm spoofing/manipulation hai, crash ki poori wajah par record mein dono pehlu hain.
- Confidence: **High** 85 orders, 20–29%, 81,000 modifications, 81 lots aur cancel time par; **Medium-High** causation ke dono pehluon par; **High** ke din ka exact profit aur prices not-public hain.

## Mashhoor Case 2 — Paanch Saal ka Scheme aur Us ka Anjaam (2010–2020)

- **Entry (scheme-level):** April 2010 se April 2015 tak tens of thousands martaba manipulation ki koshish aur hazaron spoof orders — genuine orders artificial prices par execute karke profit liya gaya. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf) [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash)
- **Profit (admitted, public):** DOJ ke mutabiq Sarao ne iqrar kiya ke scheme se us ne kam az kam **$12.8 million** illicit gains banaye. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash) Disgorgement ki exact rakam $12,871,587.26 tay hui. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
- **Profit (alleged, pehlay ki reporting):** giraftari ke waqt ki reporting mein kaha gaya tha ke us ne 2010–2014 mein takreeban $40 million kamaye — yeh ilzam/reporting wala figure hai, admitted $12.8 million se alag hai, is liye dono ko mila kar ek number nahi banaya gaya. [Source](https://www.business-standard.com/amp/article/reuters/uk-speed-trader-arrested-over-role-in-2010-flash-crash-115042200088_1.html)
- **Loss / qeemat jo ada ki:** $25,743,174.52 penalty + $12,871,587.26 disgorgement (kul $38 million se zyada), permanent trading/registration ban, extradition, UK prison mein chaar mahinay, aur ek saal home confinement. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf) [Source](https://www.dechert.com/knowledge/news/2020/1/dechert-represents-london-based-trader-navinder-singh-sarao.html)
- **Timeline:** April 2015 mein CFTC action unseal hua aur giraftari hui; 9 November 2016 guilty plea; 17 November 2016 CFTC consent order; 28 January 2020 saza. [Source](https://www.Cftc.gov/About/HistoryoftheCFTC/history_2010s.html) [Source](https://www.dechert.com/knowledge/news/2020/1/dechert-represents-london-based-trader-navinder-singh-sarao.html)
- **Zaati kul profit/loss (poori zindagi ka audited P&L): not-public.** Sirf admitted illicit gains aur sanctions public hain.
- Confidence: **High** admitted $12.8M, sanctions, ban aur timeline par; **Medium** $40M alleged figure par (reporting, admitted nahi); **High** ke zaati audited P&L not-public hai.

## Sabak (Paper Trade Bot ke liye — sirf defensive)

1. **Spoofing kabhi strategy nahi:** jhooti supply/demand bana kar price hilana jurm hai — is case mein guilty plea, $38M+ sanctions aur permanent ban laga. Bot mein aisi koi logic, order placement ya cancel pattern kabhi na ho jo execute karnay ke iraday ke baghair market ko dhoka de. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
2. **Order book hamesha sach nahi bolta:** ek hi participant sell-side ka 20–29% jhooti orders se bana sakta hai. Bot mein sirf order-book imbalance par entry na lo; executed volume aur price confirmation bhi dekho. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
3. **Baray orders jo price ke qareeb aatay hi peechay hat jayen, woh warning hai:** layered orders best ask se 3–4 points door rehte aur sainkadon martaba modify hote thay. Bot mein aisi "wall" ko asal support/resistance na samjho. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
4. **Modification-to-execution ratio pehchan hai:** 81,000 modifications par sirf 81 lots execute hue. Jahan orders lagtay-cancel hotay rahen lekin trade na ho, wahan signal kamzor ya jhoota ho sakta hai. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
5. **Liquidity achanak ghayab ho sakti hai:** Flash Crash mein order imbalance aur liquidity ki kami ne price ko minutes mein gira diya, aur ek baray sell program ne 20 minute mein $4.1 billion ke contracts bech diye. Bot mein hard stop, size cap aur tez girawat par ruknay ka qaida pehlay se ho. [Source](https://www.lexology.com/library/detail.aspx?g=80878e65-2bbd-4668-b7c5-38a956a47ea0)
6. **"Profit" jo jurm se aaye woh profit nahi rehta:** admitted $12.8M gains ke badlay $38M+ sanctions, ban, extradition aur qaid mili. Bot ka har signal legal aur exchange rules ke andar ho — shortcut ka anjaam is case jaisa hota hai. [Source](https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash) [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf)
7. **Causation mein ehtiyaat:** ek mashhoor naam ko poori crash ki wajah kehna ghalat ho sakta hai — official record mein spoofing bhi hai aur bara sell program bhi. Bot ke post-mortem mein bhi ek wajah par ruknay ke bajaye poora record dekho. [Source](http://business.cch.com/srd/pr7486-16-11182016.pdf) [Source](https://www.lexology.com/library/detail.aspx?g=80878e65-2bbd-4668-b7c5-38a956a47ea0)

## Confidence Summary

- **High:** pehchan, company, market (E-mini S&P 500, CME), spoofing/dynamic layering ka admitted pattern, Flash Crash din ke numbers (85 orders, 20–29%, 81,000 modifications, 81 lots, 1:40 p.m. CT cancel), guilty plea (9 Nov 2016), admitted kam az kam $12.8M illicit gains, $38M+ sanctions, permanent ban, saza (time served + ek saal home confinement, 28 Jan 2020).
- **Medium-High:** Flash Crash causation ke dono pehlu (CFTC imbalance finding + SEC/CFTC 2010 sell-program report).
- **Medium:** takreeban $40M kamai wala pehlay ki reporting ka alleged figure.
- **Not-public:** exact entry/exit prices, Flash Crash walay din ka exact profit, zaati audited kul P&L, stop-loss/risk percentages, fixed TA indicator set, per-trade order size/timing formula.

## Sources (ginti: 7)

1. https://www.justice.gov/archives/opa/pr/futures-trader-pleads-guilty-illegally-manipulating-futures-market-connection-2010-flash
2. http://business.cch.com/srd/pr7486-16-11182016.pdf
3. https://www.dechert.com/knowledge/news/2020/1/dechert-represents-london-based-trader-navinder-singh-sarao.html
4. https://www.thenationalnews.com/business/markets/british-flash-crash-trader-sentenced-to-home-incarceration-for-one-year-1.971096
5. https://www.lexology.com/library/detail.aspx?g=80878e65-2bbd-4668-b7c5-38a956a47ea0
6. https://www.business-standard.com/amp/article/reuters/uk-speed-trader-arrested-over-role-in-2010-flash-crash-115042200088_1.html
7. https://www.Cftc.gov/About/HistoryoftheCFTC/history_2010s.html
