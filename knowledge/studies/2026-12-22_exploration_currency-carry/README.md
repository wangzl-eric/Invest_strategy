# Exploration (G244): currency carry

2026-12-22, researcher session rf-team-g160-bond-state, on the research lead's plan. Card
[IDEA-067](../../reports/IDEAS.md#idea-067), narrowed to currencies. Description only: no screen, no trial, no verdict; the
per-currency split counts as one look used (below). Eight CME currency futures against the dollar, 2010-06-07 to 2025-09-30.

Plan (committed before any data): [exploration_plan.md](exploration_plan.md). Calculations: `currency_carry.py`. Page
builder `build_page.py`; page checker `check_page.py`; notebook `eda.ipynb`, with parameters to change (built from
`explore_cells.py` by `python -m knowledge.shared.eda notebook <this folder>`).

**Page (on the owner's computer only):** `2026-12-22_IDEA-067_货币利差_数据探索.html`, in this folder's git-ignored `data/`
and in `~/PA Investment/研究报告/`.

**What is public here.** Numbers computed from CME settles are in no file of this repository: not in this README, the
findings, the card or the saved notebook. CFTC positions and OECD / US Treasury rates are public and appear.

## What the data says (words only for anything computed from CME settles)

Three links of the story, each with its rule written in the plan before the data:

| link | rule | result |
|---|---|---|
| (a) there is a gap to earn | three highest minus three lowest currencies at least 2% a year in half of the months to 2021-12 | holds |
| (b) someone visible is on each side | across currencies, the gap ranks with leveraged funds' CFTC net position and against dealers' | holds |
| (c) it is paid for a risk | on the worst 5% of SPY days the three highest fall more than the three lowest, in both halves | holds |

Against, and to be remembered:

- The order of the eight currencies by their gap hardly changes, so a book on it is close to a fixed position: a test
  mostly reads how a few currencies did in these years.
- For at least one high-gap currency the fall in the exchange rate took back about all the gap received before 2022
  (chart 7). This split was seen. The three high and the three low currencies hardly change, so added up over the standing
  three against three it shows what the trade has made since 2010: that is one look already used, and the years 2022 to
  2025 are no longer unseen for this card. No other return was sorted by the gap.
- The rank is partly close to 12-month momentum (chart 8).
- The OECD rates have no series here for the peso and the New Zealand dollar.

Public numbers: the Australian 3-month rate averaged 1.8 points above the US bill in 2010-2021 and the Swiss one 1.0 below;
from 2022 the Japanese rate was 3.9 points below and the Swiss 3.3. In peso futures dealers were on average net short 32%
of open interest and asset managers net long 31% (2010-2025).

## Ideas for other cards (leads, not results)

1. A position cut when share volatility jumps, studied as a condition on any book that holds high-rate currencies: link (c)
   says when the risk arrives.
2. The yen or franc as a small standing hedge inside a multi-asset book, priced by the gap it costs to hold.
3. The dealers' side of the peso as a flow measure: who is absorbing hedging demand, and whether it is extreme.

Each would need its own card and, where a return is involved, the owner's word for a counted look.

## Limits

- All of 2010-2025 was seen here; there is no untouched out-of-sample stretch for currencies after 2010. Years before 2010
  are reserved (RES-003).
- Events named beside the squeezes were not checked against news.
- The gap from futures also holds the currency basis, not only the two policy rates; this was not decomposed.
