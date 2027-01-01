# Portfolio Report — Chief Format

Chief hukm 2027-01-01 10:26–10:28 PKT: naya hadaf kharch
(fee/slippage/funding) ke baad musbat expectancy aur capital ka
munafe mein jana hai. 80/20 jeet sharah hadaf khatam. Trade count
sirf hisaab ke liye hai, hadaf nahi.

Har report mein lazmi:

- Kul trades (band + khuli), win ginti, lose ginti, breakeven
- Win % overall, Lose % overall (band trades par)
- Balance, net, gross, kharch
- Expectancy kharch ke baad har band trade, profit factor,
  capital return %
- $1000 farzi portfolio majmooi faida/nuqsan muddat-war:
  12 ghantay, 24 ghantay, 3 din, 7 din, 10 din, 15 din, 30 din
  (rolling, exit waqt PKT se; har muddat band/win/lose, win %,
  lose %, net, expectancy, return %)

Coverage: portfolio kisi muddat se naya ho to
`data_muddat_se_kam` saaf likha jata hai — purana andaza nahi.

- Command: `portfolio-report`
- Snapshot: `docs/library/portfolio-report.json`
- Dashboard: https://offerpk.github.io/paper-trade-bot/
  par Portfolio Report hissa + Win %/Lose %/Expectancy cards
- Lagatar scan har job ke baad snapshot taaza karta hai

Sirf report hai — koi gate, entry, exit, sizing ya risk qaida
nahi badalta. Sirf farzi paisa; asal paisa/login/order kabhi nahi.
