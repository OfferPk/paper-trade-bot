# Entry Order-Book Depth Capture — sirf capture/report

Chief/Gemini HAAN 2027-01-02 12:01 PKT: har signal/entry par
bid aur ask taraf ki kul depth (top 20 levels) usi waqt log ho
aur band natijay ke kharch (fee/slippage/funding) ke baad net
ke saath jure. Sirf paper/farzi paisa; asal paisa/login/order
kabhi nahi. Koi gate, volume>=3, 120s hadd, size, entry ya
exit qaida nahi badla.

Gemini hidayat par depth call mojooda spread capture ke saath
juri hai aur extra bhaar kam rakha hai: sirf asal signal par
ek public read-only call (har coin scan par nahi), top 20
levels, timeout zyada se zyada 2 second, best-effort — fail ho
to entry kabhi nahi rukti, sirf fail record banta hai. Capture
cohort, danger-skill, sympathy, scalp passed aur dream
eligible signal par execute scan mein hoti hai; dry-run par
API call/record nahi.

Record `data/order_book_depth_events.jsonl` mein hai (dedupe
source+symbol+direction+timeframe+candle): best bid/ask,
bid-ask spread bps, bid/ask depth quantity aur notional,
total/min-side depth notional, imbalance, coverage
(min-side depth / trade notional), latency aur error. Wohi
event signal/trade par `order_book_depth` ke tor par chipakta
hai taake band natija seedha juray.

Bucket pehle se tay hai: coverage <1x patli, 1-10x darmiyan,
>=10x moti. Raw metrics mehfooz hain. Patli vs moti post-cost
net/expectancy muqabla baray closed sample (band 30+) ke baad
hi pakka; us se pehle sample chhota, dawa nahi. Purani trade
par depth ka andaza kabhi nahi — woh maloom_nahi hai.

Command: `order-book-depth`. Dashboard par **Order-Book Depth
Capture** hissa, snapshot `docs/library/order-book-depth.json`;
lagatar scan har job baad taaza karta hai.
