# A simplified base book on 1970 to 1992: plan (G127)

<!-- 2026-12-13: written by researcher ml-lit-basis (lead goal G127, theme base-book, after DX132). Design only. -->
<!-- 2026-12-13, later: what the frozen code does to the equal risk (section 2); the owner's decision on the count (DX135)
and the prior measured on 2,000 histories (sections 4 and 5, prior.json). No frozen file changed. -->
<!-- 2026-12-13, later still (the lead's message on DX135): the owner's question and answer word for word (section 4), the
frozen commit is not changed any more (sections 2 and 3), what the run still needs (section 7). -->
<!-- 2026-12-20: disclosure of what other studies here read of 1963 to 1992 after the freeze (one bullet in "In short", one
section after section 1), written on the lead's word in G172. No frozen file changed, nothing run. -->

**Not run.** The design was frozen and pushed in commit `86e0398e` on 2026-12-13, before any price, yield or return of
1970 to 1992 was read. On the same day the owner decided that the count of trials starts at 1 with one run only, and signed
off the stock returns (DX135, word for word in section 4). The run is a recorded trial. It needs a prior (written), an
independent check that says `clear`, and a slot from the lead. With all three in place it waits for the lead's word.

**In short**

- **The stock and Treasury years are no longer unread (2026-12-20).** After the freeze, nine studies here read the Treasury
  before 1993, and five of them US stocks as well. The design is older than all of them, so it was not fitted to what they
  found. The commodity futures and the whole book are still unread. See "What was read after the freeze" below.
- **The book** holds four things, meant to carry equal risk: US stocks, the 10-year Treasury, a basket of up to 21
  commodity futures, and the trend of six markets. It is sized to 2.1% volatility and changed once a month.
- **Equal risk is the aim, not what the frozen code delivers.** Found after the freeze, before any data was read: the trend
  carries about 9% of the risk, not 25%, because the shrunk covariance overstates the calmest sleeve. Every chance in
  this plan is the frozen code's own, so none of them changes. The design stays as it was frozen (section 2).
- **A pass would say a lot, a fail little.** If nothing pays, the book passes 1 in 400 made-up histories counted from 1 and
  0 in 400 counted from 29. If the papers' numbers hold in full it passes 38% and 24% of the time (documented tier).
  So the test seldom lets an empty book through, and it misses most good ones.
- **My estimate is that three quarters of those numbers hold.** Then the chance is 12.3% as a documented book and 11.8%
  as a novel one, counted from 1. That was above the line for a run at the time, 10% (DX130; abolished on 2026-12-21, DX165). This is the written prior
  ([`prior.json`](prior.json)).
- **The count is not the tightest check.** Even counted from 1, 62% of the full-size books fail, most of them on the
  alpha check: the book has to beat the same three markets held in equal parts.
- **It is above all a test of the trend sleeve.** Take the trends out of the made-up markets and the chance falls from
  38% to 1 in 200. Take out any one of the three premia and about 30% is left.
- **The count starts at 1, with one run only:** the owner's decision of 2026-12-13 (DX135). Section 4 keeps both answers
  side by side, as they stood before it.

| what | kind | made on | data to |
|---|---|---|---|
| the book on 1970 to 1992 | design only, **not run** | frozen 2026-12-13 | will read to 1992-12-31 |
| the chances of passing (sections 4 to 6) | simulation on made-up markets, no market data | 2026-12-13 | none |
| the published Sharpe ratios | read from papers | 2026-12-13 | 1880 to 2016 |
| names, first dates and number of contract changes of the 21 futures | read from the files, no prices | 2026-12-13 | 1992 |

## 1. The question

`base_book_v1` cannot be judged on 2005 to 2025. Its parts have been seen there, and its chance of passing was put at under 0.1%
(DX126; history: a pass chance is no ground since DX165), and the owner decided not to run it there (DX132). The years 1970 to 1992 are different: our signal ledger, EDAs and studies were searched
on 2026-12-13, and none of them used a stock or a Treasury return from before 1993. One read crude oil from 1985, so crude
is left out.

**What a pass can say.** The papers behind the four sleeves were written on these same years. A pass is therefore no new
evidence that the premia exist. It says that *our build* (weekly data, 21 markets, equal risk, a 2.1% target, our costs)
catches what the papers found, on years we did not use to build it.

**What a fail can say.** Either the build loses what the papers found, or 22 years were unlucky. Section 6 says how to tell
the two apart by the check that failed.

## What was read after the freeze (disclosure of 2026-12-20)

The design was frozen in `86e0398e` on 2026-12-13 at 11:03 SGT. Section 1 was true that day. Since then nine studies here
have read part of these years. The cause: the lead approved them without applying the reservation of 1970 to 1992. Only G163
was held to it.

| study | read before 1993 |
|---|---|
| `2026-12-16_eda_duration-insurance` (G157) | US stocks and the 10-year Treasury, from 1963 |
| `2026-12-17_sandbox_daily-insurance` (G164) | the same |
| `2026-12-19_sandbox_bond-state` (G160) | the same |
| `2026-12-19_eda_inflation-state-insurance` (G168) | the same |
| `2026-12-19_sandbox_triple-barrier-insurance` (G165) | the same |
| `2026-12-16_eda_duration-direction` (G156) | the Treasury only, from 1962 |
| `2026-12-16_eda_curve-steepener` (G148) | the Treasury only, 2-year and 10-year, from 1976 |
| `2026-12-16_steepener-window-scan` (G155) | the same two, from 1977 |
| IDEA-092 (G119) | the Treasury only, 1963 to 2002; already disclosed in section 2 |

The first five use the same two series as this book: the French market return and a 10-year note built from DGS10. Their
pages show a plain 60/40 of the two from 1963, with statistics for stretches inside 1970 to 1992.

**What is still unread.** No study has read a return of a commodity futures market from before 1993, except crude oil from
1985, which this book leaves out. The check of the futures files read them for data quality only. So four parts are unseen:
the commodity basket, the trends of farm goods, silver, gold and energy, the trend sleeve as a whole, and the book of four
sleeves.

**What a pass can still say.** The rule was fixed before every one of these reads, so it was not fitted to these years. The
run still tests that.

**What a pass can no longer say.** For the stock and Treasury sleeves, and for the trend of those two, this is not a test on
years nobody here has looked at. We know part of what happened to them, so a pass would surprise us less than it would have
on 2026-12-13. For the same reason the prior is not raised.

**The count.** "Nobody here has read these years" is one of the reasons for counting from 1 in section 4. It was true when
the owner answered, and it no longer holds for stocks and the Treasury. The count is the owner's decision.

The record study by study is in [`independent_check.md`](independent_check.md), section 6 (G173).

## 2. What the book holds

| sleeve | here | who pays, and for what | in a crash |
|---|---|---|---|
| stocks | the US market over bills (French library) | whoever cannot bear losing wealth and income in the same recession | loses |
| Treasury | a 10-year note, renewed every week at 10 years (from the yield DGS10) | savers who want bills and leave the rate risk to others | usually gains; loses when yields rise, as in the 1970s |
| commodities | equal amounts of every US futures market on file, 9 at the start and 21 by 1990, gold and silver included | producers who sell ahead to fix their price | loses in a recession, gains in an inflation shock |
| trend | long what has risen and short what has fallen, in six things: stocks, Treasury, farm goods, silver, gold, energy | investors who react slowly, so prices take months to take in news | gains in long falls, loses in sudden turns |

**The trend position** of one thing $i$ in week $t$ is

$$u_{i,t} = \frac{1}{6} \cdot \frac{0.10}{\sigma_{i,t}} \cdot \frac{1}{3}\sum_{L \in \lbrace 4, 13, 52 \rbrace} \mathrm{sign}\big(R_{i,t}(L)\big)$$

where $R_{i,t}(L)$ is its return over bills in the last $L$ weeks and $\sigma_{i,t}$ its recent volatility. *In plain words:*
ask three questions, did it beat cash over one month, one quarter and one year, and average the three answers. Three times
yes is a full long position, three times no a full short one, two against one a third of a position. A market that moves
twice as much gets half the money.

**Four sleeves into one book.** The sleeve weights $x$ are set so that, by the estimate $\Sigma$, every sleeve has the same
share of the risk:

$$x_j (\Sigma x)_j = \tfrac{1}{4} x^\top \Sigma x \quad \text{for each sleeve } j$$

with $\Sigma$ the covariance of the last 52 weeks, shrunk (Ledoit and Wolf 2004). The whole is then scaled to a volatility
of 2.1% a year, with at most 1.5 of gross exposure. *In plain words:* stocks move about twice as much as the note, so they
get about half the money, and no single bad year of one sleeve can decide the result. The 2.1% comes from the owner's 10%
drawdown line (DX108, `base_book_v1` section 5).

**What the shrinkage does to the equal risk** (found on 2026-12-13, after the freeze; made-up markets, no data). The
estimator moves every sleeve's variance toward the average of the four. A calm sleeve then looks wilder than it is and gets
too little money. The trend moves 3.8% a year and the estimate says 6.4%. *In plain words:* four people are weighed, and
each reading is pulled toward the group's average. The lightest one always reads too heavy.

| | aimed at | the frozen code | each sleeve's own variance, only the correlations shrunk |
|---|---|---|---|
| share of the book's risk: trend | 25% | **9%** | 21% |
| stocks / Treasury / commodity basket | 25% each | 34% / 26% / 31% | 28% / 27% / 24% |
| volatility a year, target 2.1% | | 2.0% | 2.3% |
| Sharpe after costs, the papers' numbers in full / three quarters of them | | 0.63 / 0.42 | 0.69 / 0.44 |
| chance to pass at three quarters (my estimate), counted from 1 / from 29 | | 13% / 5% | 19% / 6% |
| the same with the numbers in full | | 38% / 24% | 47% / 32% |
| the same when nothing pays | | 1 in 400 / 0 in 400 | 0 in 400 / 0 in 400 |

(Shares from 60 histories, good to half a point; chances from 400, documented tier, good to about 2 points. All from
[`chances.py`](chances.py), options `--estimate own` and `--risk-shares 60`.)

**The frozen design stays.** The lead's word of 2026-12-13 is that commit 86e0398e is not changed any more. It was written
before this finding was reported. I recommend the same, for three reasons:

- *The two versions are nearly one book.* Their weekly returns have a correlation of 0.98. The other one passes more often
  and swings more, but it does not move my estimate across the 10% line: both are above it counted from 1 and below it
  counted from 29.
- *A new freeze would be harder to defend now.* I know from Hurst, Ooi and Pedersen that the trend did best in these very
  years, and this change gives the trend more money. And since the freeze another study here has read the Treasury's returns
  of 1963 to 2002 (IDEA-092): its code kept those years shut until commit 86e0398e was filled in, and it looked at 11:05
  SGT, a minute after the push. I have not read what that look found. When I checked the order of the two I printed, by
  mistake, that study's descriptive checks. Their numbers start in 2003; for the years before they give only the dates the
  series cover.
- *`base_book_v1` uses the same estimator,* so the frozen design does test our book as it stands.

**Timing.** Decided on the close of the month's last Friday, traded at the close a week later, earning from the week after
that. No weight uses a price it could not have known.

**How the returns are made from the data** (all four were in the frozen code; the data session G130 asked to have them
written down before anything is read):

- *Treasury:* a par note bought at last week's 10-year yield and priced at this week's, plus the week's interest. The
  roll-down is **not counted** (section 8 says what that costs).
- *Futures:* the week's change of the spliced price, divided by last week's price of the contract really held. The spliced
  price itself is no real price, so a percentage of it would be wrong.
- *Bills:* the French library's monthly rate spread over the month's sessions. The daily file is printed too coarsely.
- *Wrong prices:* no price is corrected by hand. A market that moves more than 60% in a week is left out for the whole
  window and named, before any return of the book is computed.

**Costs.** 0.10% of everything traded, one way, and every futures roll counts as two trades. Rolls alone cost about 1% a
year on the money in the basket.

Every number and market is in [`design.yaml`](design.yaml); the code is [`book.py`](book.py) and [`run.py`](run.py); the
hashes are in [`FROZEN.json`](FROZEN.json).

## 3. Why the trend trades six things

The number of things the trend trades changes the chance more than any other choice in the design. On made-up markets with
the papers' numbers in full (documented tier):

| the trend trades | Sharpe of the trend sleeve, before costs | chance to pass every check, counted from 1 | from 29 |
|---|---|---|---|
| the three classes (the first draft) | 0.70 | 12% | 6% |
| **six things: stocks, Treasury, farm goods, silver, gold, energy** | 0.87 | **38%** | **24%** |
| every market on its own, up to 23 | 1.34 | 80% | 47% |

(200 histories for the first and the last row, so each is good to about 3 points.)

*In plain words:* one trend is a weak bet. Many weak bets that fail at different times make a strong one, and the trend is
the sleeve that sets this book apart from an equal mix.

**Six was chosen because it is our book's rule, not for its chance.** `base_book_v1` gives one vote to each fund it trades;
farm goods, silver, gold and energy are the counterparts of DBA, SLV, GLD and USO. Twenty-three votes would pass about twice
as often, but they would test a book we could not hold in funds. Its 80% is also more likely too high than too low: the
trend earns 1.34 before costs in that world, and the papers report 0.76 after costs and fees on up to 67 markets. The
choice was made on simulated markets, before the freeze and before any data.

**Six stays.** A version with every market would have been a new design with its own freeze, in this one's place: running
both would be two tries on the same years. The lead closed that on 2026-12-13: commit 86e0398e is not changed any more.

## 4. Where the count of trials starts: at 1 (the owner's decision)

**Decided on 2026-12-13, after this section was written: from 1, with one run only (DX135).** The lead asked, and the owner
typed the answer at about 15:35 SGT:

> "你说的“都”也包括这四件吗：VIX 数据按 WARN 签收（VXZ 排除）、French 数据按 WARN 签收、1970–1992 年试验从 1 算且只许一次、采用一个标准并撤掉规则 A？"
>
> "好的"

In English: "Does your 'all' also cover these four: the VIX data signed off as WARN (VXZ left out), the French data signed
off as WARN, the trials on 1970 to 1992 counted from 1 with only one allowed, and one standard adopted with rule A
withdrawn?" "Yes."

The rest of this section stays as it was, so that a reader can see what was known about both answers.

**What the count does.** Toss 29 coins ten times each and the best one will look like a lucky coin. The count tells the
test how many coins were tossed, and the bar rises by the luck of the best of them.

| | the count starts at **1** | the count starts at **29** |
|---|---|---|
| the case for it | Nobody here has read these years, so none of our earlier tries can have been kept because it did well on them. | This book descends from 29 earlier tries. The idea of holding these sleeves this way was chosen by looking, even if on other years. |
| the case against it | We chose the sleeves from papers that had read these years. That selection is real, and a count of 1 does not see it. | 22 years cannot clear that bar unless the book is very good. A true Sharpe of 0.5 fails about four times in five, so a fail would teach little. |
| Sharpe the run must show, documented / novel tier | **0.30** / 0.35 | **0.66** / 0.83 |
| *chance to pass every check, documented / novel* | | |
| the papers' numbers hold in full | 38% / 37% | 24% / 14% |
| three quarters of them hold (**my estimate**) | **12.3% / 11.8%** | **4.8% / 2.1%** |
| half of them hold | 2% / 2% | 0 in 400 / 0 in 400 |
| nothing pays | 1 in 400 / 1 in 400 | 0 in 400 / 0 in 400 |
| share of the numbers that must hold for a 10% chance | 69% / 71% | 82% / 92% |

*How to read it:* 400 made-up histories per row, each run through the frozen code and its own checks, so a number like
30% carries an error of about 2 points. My estimate decides whether the run may happen, so that row was measured again on
2,000 histories once the count was decided, and the new numbers stand whatever they said (error 0.7 points; the
first 400 gave 13.2% / 12.5% and 4.8% / 2.5%). The last row is read off a straight line between the rows above it.

**What the answer means for the run** (history: the line was abolished on 2026-12-21, DX165). The line for a run was 10% (DX130). Counted from 1, the chance at my estimate is
above it. It would be at the line if 69% of the papers' numbers held (documented) or 71% (novel), so the margin rests on
my three quarters, which is a judgement and not a measurement. Counted from 29 the run would not have gone ahead on my
estimate.

Three facts that hold for both answers:

- **29, not 30.** The 29 already include `base_book_v1` itself as one try. It is not run, and this run takes its place.
- **Neither count includes the tries of the papers' authors.** The evidence tier is meant to cover that. `documented` asks
  less (0.80 instead of 0.95) because others have confirmed the effect. Here the same years would then be used twice, once
  to earn the easier bar and once to clear it. Which tier applies is the lead's to say; stocks, the Treasury and trend meet
  our definition, a commodity basket is one study short ([`evidence_by_sleeve.md`](../base_book_v1/evidence_by_sleeve.md)).
- **One run.** The owner allowed one (DX135). A second design on these years would need a new decision and would be one more
  on the count.

## 5. What we expect, written down before the run

**Sharpe after costs: about 0.44, with nine chances in ten that it lands between −0.02 and 0.88.** That is three
quarters of what the papers report. The quarter off is a round number for what our smaller build loses. It is not the usual
discount for new data, because these years are the papers' own.

| | in the papers | in the simulation at full size |
|---|---|---|
| stocks | 0.38 (1959 to 2004) | 0.36 |
| Treasury | 0.26 (1959 to 2004) | 0.27 |
| commodity basket | 0.43 (1959 to 2004) | 0.44 |
| trend | 0.76 after costs and fees (1880 to 2016, up to 67 markets) | 0.87 before costs, on six |
| the book | none | **0.63** after costs |
| 60/40 on the same markets | none | 0.39 |
| the three markets in equal parts | none | 0.52 |

The first three are Gorton and Rouwenhorst (2006), the fourth Hurst, Ooi and Pedersen (2017); our notes are in
`knowledge/papers/`.

**What I knew about these decades when I wrote the design.** Hurst, Ooi and Pedersen give trend by decade: 1.70 in the 1970s
and 0.96 in the 1980s, more than the simulation assumes. Government bonds lost 0.3% a year to cash from 1950 to 1981 and
earned 3.9% a year over it after that (Baltussen, Martens and Penninga 2021, several countries). So I expect trend to carry
the first half and the Treasury the second. No rule was set to fit that, but a reader should know that I knew.

## 6. The checks, and what a pass or a fail leads to

The checks are the review's own, unchanged, plus the owner's 10% drawdown line. The last column is for the papers' numbers
in full.

| check | asks | in plain words | holds |
|---|---|---|---|
| alpha over the equal mix and stocks | $t \ge 1.96$ | Owning the three markets in equal parts needs no skill. What is left after that must be more than luck gives one time in forty. | 46% |
| drawdown | at most 10% | the owner's line | 84% |
| PSR | $\ge 0.90$ | at most one chance in ten that the true Sharpe is zero or less | 88% |
| Sharpe | $\ge 0.30$ | below that it is not worth the work | 86% |
| DSR and length, count 1, documented | $\ge 0.80$ | the same question after allowing for the number of tries, and whether 22 years are enough to ask it | 94% |
| DSR and length, count 29, documented | $\ge 0.80$ | the same | 44%, PSR included |
| Sharpe at twice the cost, at three times | $> 0$, $\ge 0$ | the result must not hang on cheap trading | 96%, 94% |

A book has to hold every one of them, which is why 38% pass and not 46%.

Three of the review's checks cannot be applied: correlation with the pool (nothing in it has returns before 1993), the
years since 2021 against the years before (no year here was used to build anything), and the whole-share replay (there was
no fund to buy).

**Which sleeve carries the result.** Take one thing away from the full-size world and the chance (count 1, documented, 200
histories) falls from 38% to 31% without the Treasury premium, 30% without the commodity premium, 29% without the
stock premium, and 1 in 200 without trends. *In plain words:* the book and the equal mix earn the same three premia, so these
cancel when one is measured against the other. What can set the book apart is the trend. Equal risk alone does not.

**If it passes.** We have one build of the base book confirmed on years it never saw. No gate changes, nothing is promoted:
a version in funds and paper trading remain the owner's decision. I would propose that version next, with the sleeves that
carried the result.

**If it fails, the failed check says why.** A fail is the likelier outcome even if the build is right, so a fail alone closes
nothing:

- *only the alpha check:* the premia are there and our rule adds nothing to equal parts. Then hold equal parts, which is
  simpler and cheaper.
- *only the drawdown:* the size rule is wrong, not the book.
- *Sharpe or PSR:* the build did not catch the premia on these years. The base book goes back to the question of what to
  hold at all.
- *only DSR or length at 29:* 22 years cannot decide. That is "not proven", not "does not work".

The result page follows the report style: the return curve beside stocks and 60/40, both common scales, the three worst
stretches week by week (the futures file is signed off for weekly returns only), and the verdict at both counts and both
tiers, whichever decides. The years 1993 to 2005 are run by the same code and shown beside it. They decide nothing.

## 7. How it is run

1. *Done:* the French daily stock returns are ingested (G130), and the owner signed them off as WARN on 2026-12-13 (DX135).
   The sign-off asks two things, and the frozen `run.py` does both: the market comes from the three-factor files only, and
   the daily bill rate is rebuilt from the monthly file. PR 298 records it in the data ledger. **Until that is on main,
   nobody reads the files for this study.**
2. *Done:* the frozen run was rehearsed from start to finish on a stand-in lake ([`rehearse.py`](rehearse.py)): the real
   file names, columns, dates and contract codes, with made-up prices. It finds every input, trades first on 1971-02-05,
   leaves no figure empty and refuses a second run.
3. **Three things come before the run,** because it is a recorded trial. The prior is written ([`prior.json`](prior.json)).
   An independent check, by someone who did not write this design, has to say `clear`. The lead gives a slot and sets the
   tier. When all three are there the lead is told, and the run waits for the lead's word.
4. [`go.yaml`](go.example.yaml) is filled in and committed, with the owner's words as they were said.
5. `python alpha_research/research/strategies/base_book_1970_1992/run.py --go`, once. It refuses if a frozen file or a
   shared function has changed, if the review's thresholds have moved, if anything is uncommitted, or if a result exists.
6. `result.json` is committed as it comes out, before a sentence is written about it. The weekly series go to
   `data/base_book_1970_1992/`, which git ignores: they are made from the lake's files, and the repo is public.

## 8. Known weak points

- **The note's roll-down is not counted.** A real note grows shorter every week. When short yields are below long ones its
  yield falls a little with age and its price gains; on an inverted curve, as at times in the 1970s and around 1980, it
  loses. G130 measured the size against the fund IEF from August 2002 to September 2025: our way earns 0.48 points a year
  less than the fund, the same note with roll-down 0.51 points more, both with a correlation of 0.99. Half a point a year is
  about 0.06 of the note's Sharpe, and the note is about a quarter of the book's risk, so the choice moves the book little.
  G130 would count it, since whoever holds a note gets it. I keep the frozen choice: it errs on the careful side while the
  curve slopes up, it needs one yield instead of two, and a frozen design should not move for a small effect.
- **Weekly closes hide the deepest point of a fall.** October 1987 will look milder than it was inside the week.
- **The 10% drawdown line is harder than the review's own** (30%). A fall of 10% is nearly five times a normal
  year's movement, yet 16% of the full-size books reach it at least once in 22 years: small losses add up over a long
  bad stretch.
- **Costs.** 0.10% is a cost of today. Hurst, Ooi and Pedersen put the cost of 1880 to 1992 at 0.34% for stocks, 0.06% for
  bonds and 0.58% for commodities. At those costs, rolls included, the simulated book keeps 0.29 of its 0.63. The
  run shows this line; it does not decide, because the question is whether the rule would work for us.
- **Only markets that still trade are on file.** Gorton and Rouwenhorst's basket includes contracts that died; ours cannot.
- **Corn, wheat, soybeans, cattle and hogs change contract about twice a year on file,** so their series hold more distant
  contracts than a fund would.
- **An index is not a fund.** No one could buy these sleeves in 1971 at 0.10%.
- **A market with a weekly move beyond 60% is left out whole and named.** That guards against typing errors in old files
  and could drop a real move.

## 9. Files

| file | what it is |
|---|---|
| [`design.yaml`](design.yaml) | every choice, with its reason (frozen) |
| [`book.py`](book.py), [`run.py`](run.py) | the book and its one run (frozen) |
| [`FROZEN.json`](FROZEN.json) | hashes of the three files above and of the nine shared functions they call |
| [`chances.py`](chances.py), [`chances.json`](chances.json) | the simulation behind sections 2 to 6 |
| [`prior.json`](prior.json) | the chance to pass, written before the run |
| [`rehearse.py`](rehearse.py) | the frozen run, start to finish, on made-up prices |
| [`go.example.yaml`](go.example.yaml) | what the lead fills in before the run |
| `tests/unit/test_g127_base_book_1970_1992.py` | 20 tests on made-up data |
