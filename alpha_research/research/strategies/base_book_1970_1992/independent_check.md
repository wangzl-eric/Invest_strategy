# Independent check of the 1970 to 1992 base-book test (G173)

<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G173). A check of the design frozen in
86e0398e. No frozen file was changed. The numbers are in independent_check.json. -->

**Verdict: `hold`.** The frozen code is sound and nothing in it has to change. Two things outside it are not in place:

1. **The stock data are not signed off on `main`.** The owner signed them off as WARN on 2026-12-13 (DX135), but the record
   is only on PR #298, which is still open. The plan says nobody reads these files for this study before that (`plan.md:281-283`).
2. **"Nobody here has read these years" is no longer true.** It was one of the reasons given for counting from 1
   (`plan.md:180`). Since the freeze, nine studies here have read US Treasury returns from before 1993, and five of them
   US stocks as well. Their main finding is that the Treasury trend paid, and that is part of this book.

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
| what other studies saw before 1993 | read from their saved results | 2026-12-20 | as listed in section 6 |

I read no price, yield or return of 1970 to 1992 for this check. **I am not a blank reader, though:** in G160 and G168 I
read US stock and Treasury returns from 1963 on.

| item | result |
|---|---|
| 1. Look-ahead | ok, one note |
| 2. Count and tier | count ok as decided, but see item 6; tier: **novel** |
| 3. Test against thesis, gates | ok, two notes |
| 4. Prior | ok, above 10% on both tiers |
| 5. Data status | **finding: stock returns and bill rate not signed off on `main`** |
| 6. Untouched years | **finding: nine studies since the freeze** |
| 7. Mechanics | ok, four things to do with the run |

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

## 6. Untouched years: no longer untouched

**The script does not check this.** `check_untouched_years.py` simulates the chance of passing. It reproduces its printed
numbers (0.569 / 0.730 / 0.851 and 0.073 / 0.156 / 0.276), but it never looks at which years anyone read. I went through the studies by hand.

**Before the freeze the plan's claim holds.** I found no study, signal or notebook with US stock or Treasury returns from
before 1993. One read crude oil from 1985, as the plan says.

**Since the freeze** (2026-12-13 11:03 SGT):

| study | read before 1993 | what it showed |
|---|---|---|
| IDEA-092, PR #303, 12-13 | Treasury 1963 to 2002 | being out of bonds after a jump in yields paid: $t$ 3.78 |
| G148, IDEA-097, 12-16 | Treasury 2- and 10-year from 1976 | steepener −21% in 1976-79, +40% in the 1980s |
| G155, window scan, 12-16 | same, from 1977 | all seven lookbacks positive, no plateau |
| G156, IDEA-101, 12-16 | Treasury 1962 to 2007 | **trend Sharpe 0.68, always long −0.05;** trend +71% in 1977-81 |
| G157, IDEA-103, 12-16 | Treasury and stocks 1963 to 2021 | **12-month and 1-month trend predicts the Treasury: $t$ 3.2, 2.7, 2.1** (three counted looks); always long lost 87% from 1963 to 1984 at 10% volatility |
| G164, 12-17 | same, daily | 60/40 fell 41% in 1968-74, 37% with the trend overlay |
| G160, 12-19 (mine) | same | the same fall, 37% with my state rule |
| G165, 12-19 | same | filters on the trend keep 37% |
| G168, IDEA-104, 12-19 (mine) | same, as description | four markets pooled, US among them: the trend predicts bonds to 1981 ($t$ 1.81), not after |

**Did my own work read DGS10 returns from before 1993? Yes,** in G160 and G168, with US stocks beside them. G164 was another
session's study; I used its series.

**No commodity return from before 1993 has been read since the freeze.** G163 (IDEA-105) starts in 1993 on purpose and G171 only
computes power. G170, IDEA-089 (#309) and IDEA-091 (#306) do not reach these years either; IDEA-091 read start dates.

**What this means.**

- *The design is clean.* It was fixed before every one of these reads, and its fingerprints still match.
- *The surprise is smaller.* We now know the Treasury trend paid in these years and that holding the Treasury did not until the
  early 1980s. A pass is less of a discovery than it was on 2026-12-13.
- *The choice to run is no longer blind.* The run was planned before these results, which helps. The page should still say
  it. The prior should not be raised because of them.

## 7. Mechanics: ok

- **Refusals work.** No `go.yaml`, empty fields, a changed file, changed thresholds, uncommitted files in the folder, or an
  existing result: each stops the run (`run.py:79-135`).
- **The rehearsal passes** on this branch and on a scratch merge of `main`, #301 and #298: first trade 1971-02-05, no empty figure,
  second run refused. All 21 tests of the design pass there.
- **The verdict is written before the 1993 to 2005 side run** (`run.py:329-330`), so a failure there cannot cost the one run.
- **Weekly series stay out of git** (`.gitignore:133`).

Four things to do with the run, none of them in a frozen file:

1. **Run from a clean checkout and note the input files' hashes in `go.yaml`** (extra keys are kept in the result). The guard
   looks at this folder only (`run.py:133`), so the plan's "if anything is uncommitted" (`plan.md:292`) promises too much.
   The data loaders are not fingerprinted either. What they return has not changed since the freeze.
2. **Commit and push `result.json` before anything else.** The one-run guard is that file. A second checkout without it would run again.
3. **Enter the trial by hand.** `run.py` writes no ledger row, so the scoreboard and the audit will not see it.
4. **The saved curve comes from the side run** (`run.py:330-338`), which applies the 60% rule to 2005 and does not report what it
   drops. No market moves more than 33% in a week in 1993 to 2005, so it is the same book as the verdict's.
