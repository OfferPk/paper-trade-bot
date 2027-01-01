# ATR Volatility Bucket Expectancy Diary

Chief hukm 2027-01-01 18:13 PKT (18:01 hourly idea, sirf Bot wala;
ISP aur Business skip). Sirf report hai — koi gate, volume≥3,
120-second hadd, entry, exit, sizing ya risk qaida nahi badalta.

Band farzi trades ATR% bucket mein gintay hain: sust <0.25,
darmiyan 0.25–0.5, tez 0.5–1.0, bohat tez ≥1.0, maloom nahi.
Har bucket: band/win/lose, win %/lose %, gross/kharch/net,
kharch ke baad expectancy (band ginti aur band 30 se kam par
"sample chhota, natija pakka nahi" warning ke saath), gross
expectancy, kharch edge ka kitna hissa kha gaya, profit factor,
ATR% ausat/median, aur sust banam tez muqabla.

ATR sachai: asal ATR record mein ho to basis `asal`. Na ho to
stop faaslay se andaza sirf maloom multiplier par (cohort 1.5,
danger skill 1.2/1.5, leverage/wallet 1.0 floor 0.25% se oopar)
aur basis `stop_se_andaza` saaf label — andaza asal nahi. Baqi
`maloom_nahi` bucket mein, andaza nahi banaya jata. Mirror
portfolio/daily trades kul mein dobara nahi gintay.

Dashboard: https://offerpk.github.io/paper-trade-bot/ par
**ATR Bucket Diary** hissa, snapshot
`docs/library/atr-bucket-diary.json`, lagatar scan har job ke
baad taaza karta hai. Command: `atr-bucket-diary`.

Sirf farzi paisa; asal paisa/login/order kabhi nahi.
