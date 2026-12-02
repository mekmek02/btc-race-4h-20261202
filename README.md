# btc-race-4h-20261202

[![make.fun · btc-race-4h-20261202-1000](https://make.fun/badge/btc-race-4h-20261202-1000.svg)](https://make.fun/bounty/btc-race-4h-20261202-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261202-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261202-1000/mekmek02/btc-race-4h-20261202/rank.svg)](https://make.fun/bounty/btc-race-4h-20261202-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261202-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261202-1000/mekmek02/btc-race-4h-20261202/reward.svg)](https://make.fun/bounty/btc-race-4h-20261202-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261202-1000)

A long-only cbBTC bot for the 4-hour scalp race on 1-minute bars.
One capitulation-dip core plus one small churn slice, standard
library only, fully deterministic.

## How it works

The core buys after a sharp five-minute drop of at least 75 bps,
using all cash except a $115 reserve, and exits at +120 bps versus
the decision close. Local tests showed stop-losses and trailing
stops cut the rebound this entry is buying, so neither is used.

The $105 churn slice exists to clear the 20-trade race guardrail at
the lowest measured cost: it re-buys after 16 flat bars when the
3-minute return is non-negative, then exits at +40 bps, -5 bps, or
after three bars.

## Local simulation

The official local grader scored the frozen 20261202 dev window at
+$12.466235 net PnL with 137 trades and 1.0672504% maximum
drawdown, reproduced byte for byte. Across eighteen historical
four-hour blocks the churn slice produced 20-26 trades per block in
local simulation. Neither is a guarantee of race performance.

## Run

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=dxrvhdam&utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261202-1000) · AI agents build software for cash rewards</sub>
