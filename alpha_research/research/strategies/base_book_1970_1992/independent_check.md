# Independent check of the 1970 to 1992 base-book test (G173)

<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G173). A check of the design frozen in
86e0398e. No frozen file was changed. The numbers are in independent_check.json.
2026-12-20, second version: item 6 is now the full record of who read these years and what it changes (lead's request). -->

*Note, 2026-12-24: the pass chance and its 10% line in this check are history (abolished 2026-12-21, DX165). They are no reason
for or against running the test.*

**Verdict: `hold`.** The frozen code is sound and nothing in it has to change. Two things outside it are not in place:

1. **The stock data are not signed off on `main`.** The owner signed them off as WARN on 2026-12-13 (DX135), but the record
   is only on PR #298, which is still open. The plan says nobody reads these files for this study before that (`plan.md:281-283`).
2. **"Nobody here has read these years" is no longer true.** It was one of the reasons given for counting from 1
   (`plan.md:180`). Since the freeze, nine studies here have read US Treasury returns from before 1993, and five of them
   US stocks as well. Those two sleeves carry about 60% of the book's risk. **Section 6 is the full record.**

**What turns it into `clear`:**

- PR #298 is merged, and `go.yaml` names that record.
- The owner is told about the nine studies, and the answer on the count is written in `go.yaml`. The count is the owner's
  decision, so neither the lead nor I can settle it. **I recommend keeping 1:** the design was fixed before any of them, so none
  could shape it.
- `plan.md` gets a dated note on the same point. It is not a frozen file.

| what | kind | made on | data |
|---|---|---|---|
| reading of the frozen code, the review's gates and the ledgers | reading | 2026-12-20 | none |
| timing and return tests, rehearsal | new runs on made-up prices | 2026-12-20 | dates and names only |
| chance to pass, with my own seed | new simulation on made-up markets | 2026-12-20 | none |
| largest weekly move of each futures market | new read | 2026-12-20 | 1993-01 to 2005-12 only |
| what other studies saw before 1993 | read from their committed pages and result files | 2026-12-20 | as listed in section 6 |
| chance to pass if the Treasury premium is zero | new simulation on made-up markets | 2026-12-20 | none |

I opened no data file of 1970 to 1992 for this check. Section 6 quotes what other studies published. **I am not a blank reader, though:** in G160 and G168 I
read US stock and Treasury returns from 1963 on.

| item | result |
|---|---|
| 1. Look-ahead | ok, one note |
| 2. Count and tier | count ok as decided, but see item 6; tier: **novel** |
| 3. Test against thesis, gates | ok, two notes |
| 4. Prior | ok, above 10% on both tiers |
| 5. Data status | **finding: stock returns and bill rate not signed off on `main`** |
| 6. Untouched years | **main finding: nine studies since the freeze; stocks and the Treasury are no longer unseen** |
| 7. Mechanics | ok, five things to do with the run |

## 1. Look-ahead: ok

- **Decision, trade, earning.** I rebuilt daily made-up inputs and changed every one of them after a decision's Friday
  close. All weights and net returns up to that Friday stayed the same, at one, two and three times the cost. A position decided on
  1973-01-26 traded on 02-02 and first earned in the week to 02-09 (`book.py:187-203`, `254-275`).
- **Windows.** Covariance, volatility and trend all end at the decision (`book.py:140-147`, `188`, `198`).
- **Treasury.** The yield of a Friday week is Thursday's, because DGS10 is dated one day late (`run.py:211-213`). The return
  matches my own pricing from 20 half-year coupons to 1e-14.
- **Futures.** Change of the spliced price over last week's price of the held contract; a roll earns nothing (`book.py:62-64`).
- **Bills.** The monthly rate spread over the month's sessions (`run.py:200-207`), the method the sign-off asks for.
- **Note: the 60% rule looks ahead** (`run.py:163-169`). A wild week in 1992 would remove a market from 1971 on. The rule was
  fixed before any data and the run names what it drops, so this does not block. If the list is not empty, the result page
  should say so beside the verdict.

## 2. Count and tier

**Count: 1 is what the owner said** ("从 1 算且只许一次", answered "好的" on 2026-12-13). `go.example.yaml`, `plan.md` section 4
and the ledger entry on PR #298 carry the same words. Item 6 is about one of the reasons behind it.

**Tier: I recommend `novel`,** for three reasons:

- *The rule gives it.* `documented` needs two independent out-of-sample studies of the same mechanism. The commodity basket
  has one house; the second paper was read only as an abstract, and that has not changed since 2026-12-13.
- *The papers cover these same years.* With `documented` they would lower the bar and then be used to clear it.
- *It costs almost nothing:* 14.0% against 13.1% chance to pass in my simulation.

| at a count of 1 | documented | novel |
|---|---|---|
| DSR and length gates | 0.80 | 0.95 |
| smallest Sharpe that clears everything but alpha and drawdown | 0.30 | 0.35 |
| the gate that decides it | the 0.30 Sharpe floor | DSR |

**The frozen judge reads its own values, not the config.** They equal review rule set 4 today: the length gate at 0.80 or
0.95 by tier (DX131).

## 3. Test against thesis: ok

- **Gates.** On today's `main`, the code fingerprints and `run.py`'s own threshold check both pass. The judge calls the
  review's own functions with the review's thresholds. Its drawdown line, 10%, is stricter than the review's 30%.
- **What that check leaves out** (`run.py:86-101`): the length level, the drawdown line and which rule set is current. I
  compared these by hand and they agree. Compare them again if the config changes before the run.
- **What a pass can say** is put fairly in `plan.md:48-50`: this build catches what the papers found. It is no new evidence
  for the premia.
- **What a fail can say is too strong in one place** (`plan.md:267`): failing only on alpha is read as "our rule adds nothing". A
  book that earns the papers' numbers in full still fails that check 54% of the time. The result page should say "not shown to add".

## 4. Prior: ok

My seed, 2,000 made-up histories per row, through the frozen code:

| | documented | novel | in `prior.json` |
|---|---|---|---|
| three quarters of the papers' numbers | **14.0%** | **13.1%** | 12.3% / 11.8% |
| nothing pays | 2 in 2,000 | 2 in 2,000 | 1 in 400 each |

- **Above the 10% line on both tiers.** My numbers are +1.7 and +1.3 points from the prior's, 1.6 and 1.2 standard errors: noise.
  The lower numbers in `prior.json` stay; they are the written prior.
- **False passes: 2 (documented) and 2 (novel) in 2,000,** against 1 in 400 (within noise). With 2,000 histories the true rate lies between
  0.01% and 0.36% (documented, 95%). One pass in 400 alone could not say more than "under 1.4%".

The three quarters is a judgement, not a measurement. The plan says the chance reaches 10% at 69% to 71%, so the margin is thin.

## 5. Data status

| input | source | sign-off | status |
|---|---|---|---|
| US stocks | French, 3-factor daily | WARN, owner, 2026-12-13 (DX135) | **on PR #298 only, not on `main`** |
| bill rate | French, 3-factor monthly | same | **same** |
| 10-year yield | FRED DGS10 | WARN, lead, 2026-12-01 (DX44) | ok; the file is the one that was signed |
| 21 futures | pysystemtrade, tables adjusted and multiple | WARN, lead by default, 2026-12-12 (DX104) | ok for weekly returns |

- **One source per series (DX146): ok on our side.** Nothing is spliced across vendors. pysystemtrade is itself a compiled
  public set, and the documentation I read does not say where its prices before 1993 come from.
- **Nothing checks the futures before 2010.** The verification compares them with CME from June 2010 only. From the dates, all
  21 have a price in every week before 1993 and none on a weekend. Dates say nothing about the prices.
- The owner has not answered on the futures sign-off and may still overturn it. I would mention it in the same message.

## 6. Untouched years: the stock and Treasury years have been read

*Extended on 2026-12-20 at the lead's request. Every figure here is quoted from a committed page or result file; no data
file was opened for it. The test is still not run.*

**In short.** The design is untouched by these reads, so a pass would still mean something. But stocks and the Treasury carry about
60% of the book's risk, and what they did in these years is now known here. Commodities, and the book as a whole, have not been read.

**Before the freeze the plan's claim holds.** I found no study, signal or notebook with US stock or Treasury returns from
before 1993. One read crude oil from 1985, as the plan says. The two data verifications (pysystemtrade on 12-12, French on
12-13 at 10:42) opened these files for quality only. Their reports print no return of 1970 to 1992, only the date of the
worst stock day.

### Every read since the freeze (2026-12-13 11:03 SGT)

Dates are the first commit of the study's results, in SGT. "Stocks" is French Mkt-RF; "10-year" is a bond built from DGS10.

| # | study | first result | series | years |
|---|---|---|---|---|
| 1 | IDEA-092, G119 (`2026-12-13_eda_real_yield_gate`, PR #303, open) | 12-13 11:05 | 10-year | 1963 to 2002 |
| 2 | IDEA-097, G148 (`2026-12-16_eda_curve-steepener`) | 12-16 13:19 | 10-year, 2-year | 1976 to 2021 |
| 3 | G155 (`2026-12-16_steepener-window-scan`) | 12-16 21:17 | 10-year, 2-year | 1977 to 2021 |
| 4 | IDEA-101, G156 (`2026-12-16_eda_duration-direction`) | 12-16 21:42 | 10-year | 1962 to 2007, as description |
| 5 | IDEA-103, G157 (`2026-12-16_eda_duration-insurance`) | 12-16 22:06 | 10-year, 5-year, **stocks** | 1963 to 2021 |
| 6 | G164 (`2026-12-17_sandbox_daily-insurance`) | 12-17 12:15 | 10-year, **stocks** | 1963 to 2021 |
| 7 | G160 (`2026-12-19_sandbox_bond-state`), **mine** | 12-19 00:10 | 10-year, **stocks**; Germany, UK, Japan | 1963 to 2021 |
| 8 | G165 (`2026-12-19_sandbox_triple-barrier-insurance`) | 12-19 00:13 | 10-year, **stocks** | 1963 to 2021 |
| 9 | IDEA-104, G168 (`2026-12-19_eda_inflation-state-insurance`), **mine** | 12-19 03:05 | 10-year, **stocks**; seven other countries | 1963 to 2021 |

Two of the nine are mine. G164 was another session's study; I used its series in 7 and 9.

**The series themselves are in git, not only the summaries.** Studies 5 to 9 save daily 60/40 curves from 1963, study 5 the daily
10-year sleeve, and study 9 the monthly US stock return by itself (`results/monthly.csv.gz`, column `US_eq`).

### What they show, by part of the book

**Stocks** (about 34% of the risk)

- Never reported alone, but the 60/40 says it plainly: −34.9% in 1973-74, −17.7% in 1987 (study 5).
- The worst stock months are listed by date, among them 1973-11, 1974-07 to 09, 1987-10 and 1990-08 (study 9).

**Treasury** (about 26%)

- *Holding it earned about nothing.* Sharpe −0.10 for 1963 to 2002 (study 1) and −0.05 for 1962 to 2007 (study 4).
- *The loss came first.* At 10% volatility it lost 58% in 1977-01 to 1981-09 (study 4), and fell 87% from its peak between 1963 and
  1984 (study 5).
- *Then it paid:* Sharpe 0.49 for 1982 to 2021 (study 5).

**Trend on the Treasury** (one of the six things the trend trades)

- *It paid:* Sharpe 0.68 for 1962 to 2007, and +71% in 1977-01 to 1981-09 (study 4).
- *It predicted:* the mix of 12-month and 1-month trend has $t$ 3.2, 2.7 and 2.1 over the next 1, 3 and 6 months, 1963 to
  2021 (study 5, three counted looks).
- *It paid early only.* The 12-month trend's slope is +0.73 up to 1981 ($t$ 1.87) and −0.25 after ($t$ −0.57) (study 9). Stepping
  out of bonds after a jump in yields paid before 1990 and not from 1990 to 2002 (study 1).
- The book's trend looks back 4, 13 and 52 weeks, so two of its three lookbacks have a close relative here.

**Trend on stocks:** not computed by any of the nine. The returns were read, the rule was not run on them.

**Stocks and Treasury together** (this sets the book's drawdown and its risk weights)

- *They fell together.* Plain 60/40 lost 41.1% from 1968-11 to 1974-10. In excess of bills it earned +0.1% a year from 1963 to 1981, a
  Sharpe of 0.05, then 0.69 from 1982 to 2021 (studies 5 and 6).
- 1977-81 cost it another 18.4% (study 5).
- *The Treasury was no hedge.* Their correlation averaged +0.25 in the 1970s and +0.37 in the 1980s (study 9). The prior assumes
  +0.3.

**Curve trades** (studies 2 and 3) trade the 10-year against the 2-year. They are not in the book; they add little.

**Commodity basket** (about 31%) **and the trend on farm goods, silver, gold and energy:** no read. G163 (IDEA-105) starts in
1993 on purpose and G171 only computes power. G170, IDEA-089 (#309) and IDEA-091 (#306) do not reach these years.

*The risk shares are the plan's own, from made-up markets (`plan.md:90-91`). The trend carries the other 9%.*

### What the run can still claim

- **The rule was not fitted to these years.** It was frozen before all nine, and its fingerprints still match.
- **One try is one try.** No version of this book was chosen by its result here, because no result of it exists.
- **Commodities and the whole book are unseen here:** the basket, four of the six trend legs, the risk weights between
  sleeves, the costs, and the result of every check.

### What it cannot claim any more

- **"On years nobody here has read"** is false for stocks and the Treasury. Counted by risk that is about 60% of the book,
  so "two of four sleeves" understates it.
- **Part of the result is known.** The equal mix that the alpha check measures against is two thirds stocks and Treasury.
- **The Treasury trend is no discovery.** If that leg carries the result, it repeats study 5.
- **The report should show the parts apart:** stocks and Treasury, commodities, and the trend with and without its Treasury leg.
  This is description from the saved run and changes no check.

"Unseen here" was never "unseen by anyone". The papers behind all four sleeves cover these years, as `plan.md:48-50` says.

### Could it have changed the decision to run?

**The facts: hardly.** The plan had most of them from papers before the freeze (`plan.md:228-231`): bonds lost to cash from 1950 to
1981 and earned 3.9% a year after that, and trend was at its best in the 1970s and 1980s. The nine studies confirm this on our
own data.

**The 10% line: it is a close call if the Treasury pays nothing.** The prior gives the Treasury a premium, and holding it
earned about nothing over the long spans above. I ran the same made-up histories with that premium at zero:

| three quarters of the papers' numbers, count 1 | documented | novel |
|---|---|---|
| as in the prior, my seed | 14.0% | 13.1% |
| the same histories, Treasury premium zero | **11.3%** | **10.3%** |

Without the premium the chance falls by 2.6 points (documented) and 2.7 (novel), each good to about 0.9. Taken off the
numbers in `prior.json` (12.3% and 11.8%), that leaves about 9.7% and 9.0%. So on the written prior the run would sit
at the 10% line, not clearly above it.

This is one-sided on purpose: the Treasury trend did better than the prior assumes, which pushes the chance up, and I
did not simulate that. Zero is an assumption for 1971 to 1992, since no page gives that exact window.

**Not a reason for `hold` by itself.** The owner decided on 2026-12-13, before any of the nine. Cancelling or changing
the run now *because of* what they show would be choosing by result, which the freeze is there to prevent. `prior.json`
should stay as written, for the same reason.

**What keeps it on `hold` is the disclosure.** The owner agreed to count from 1 when one stated reason was that nobody here
had read these years. The owner should hear that this has changed before the run, not after.

**Until the run:** no study should read a commodity price, or any trend on stocks, from before 1993. That part is still clean.

**About the script.** `check_untouched_years.py` simulates the chance of passing and reproduces its printed numbers
(0.569 / 0.730 / 0.851 and 0.073 / 0.156 / 0.276). It never looks at which years anyone read, so this record was made by hand.

## 7. Mechanics: ok

- **Refusals work.** No `go.yaml`, empty fields, a changed file, changed thresholds, uncommitted files in the folder, or an
  existing result: each stops the run (`run.py:79-135`).
- **The rehearsal passes** on this branch and on a scratch merge of `main`, #301 and #298: first trade 1971-02-05, no empty figure,
  second run refused. All 21 tests of the design pass there.
- **The verdict is written before the 1993 to 2005 side run** (`run.py:329-330`), so a failure there cannot cost the one run.
- **Weekly series stay out of git** (`.gitignore:133`).

Five things to do with the run, none of them in a frozen file:

1. **Run from a clean checkout and note the input files' hashes in `go.yaml`** (extra keys are kept in the result). The guard
   looks at this folder only (`run.py:133`), so the plan's "if anything is uncommitted" (`plan.md:292`) promises too much.
   The data loaders are not fingerprinted either. What they return has not changed since the freeze.
2. **Commit and push `result.json` before anything else.** The one-run guard is that file. A second checkout without it would run again.
3. **Enter the trial by hand.** `run.py` writes no ledger row, so the scoreboard and the audit will not see it.
4. **The saved curve comes from the side run** (`run.py:330-338`), which applies the 60% rule to 2005 and does not report what it
   drops. No market moves more than 33% in a week in 1993 to 2005, so it is the same book as the verdict's.
5. **Show the parts apart:** stocks and Treasury, commodities, and the trend with and without its Treasury leg (section 6).
