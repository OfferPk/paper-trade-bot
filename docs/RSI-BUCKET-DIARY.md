# RSI Bucket Expectancy Diary

Chief hukm 2027-01-01 22:28 PKT (22:01 hourly idea, teeno
implement; Paper Bot wala hissa). Sirf report hai — koi gate,
volume≥3, 120-second hadd, entry, exit, sizing ya risk qaida
nahi badalta.

Band farzi trades entry RSI bucket mein gintay hain: <30,
30–45, 45–55, 55–70, ≥70, maloom nahi. Har bucket:
band/win/lose, win %/lose %, gross/kharch/net, kharch ke baad
expectancy (band ginti aur band 30 se kam par "sample chhota,
natija pakka nahi" warning ke saath), gross expectancy, kharch
edge ka kitna hissa kha gaya, profit factor, RSI ausat/median.

Khinchi entry muqabla: direction maloom ho to long RSI≥65 ya
short RSI≤35 "khinchi", long RSI≤35 ya short RSI≥65
"ulta_extreme", darmiyan alag — expectancy farq ke saath, taake
saboot mile ke zyada khinchi hui qeemat par entry nuqsan deti
hai ya nahi. Win banam lose entry RSI ausat bhi dikhta hai.

RSI sachai: RSI sirf record se hai (`signal.rsi` /
`indicators.rsi`). Record mein na ho to `maloom_nahi` bucket —
RSI ka andaza kabhi nahi banaya jata. Mirror portfolio/daily
trades kul mein dobara nahi gintay.

Dashboard: https://offerpk.github.io/paper-trade-bot/ par
**RSI Bucket Diary** hissa, snapshot
`docs/library/rsi-bucket-diary.json`, lagatar scan har job ke
baad taaza karta hai. Command: `rsi-bucket-diary`.

Sirf farzi paisa; asal paisa/login/order kabhi nahi.
