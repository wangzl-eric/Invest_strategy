# 2026-12-10 — ETF corporate actions: validation of the symbols added since the 2026-10-24 sign-off (PP-134)

*Research lead, from the checks the `ml-lit-basis` researcher ran in the IDEA-083 EDA (goal G87, PR #259).
Dataset `yfinance/corporate_actions/etf_us/1d`. Sign-off status: see the ledger; this note holds the evidence.*

## Why this note exists

- The dataset was last signed off on 2026-10-24 (WARN, the 37 core symbols).
- Three ingests came after that sign-off, and none was signed off as corporate actions:
  - 2026-11-07: the 11 sector SPDRs. Their bars were signed off; their corporate actions were not.
  - 2026-11-16: the 66 theme-pool ETFs (UP-5, DX38).
  - 2026-11-29: a full re-ingest of all 114 symbols, 9,165 rows. This is the version checked here.
- The research-read guard checks one sign-off per dataset, so reads of these symbols passed it unsigned.
  The IDEA-083 EDA read their distributions. The lead logged this as PP-134 on 2026-12-09.

## Report

```
[DATA VERIFICATION] yfinance/corporate_actions/etf_us/1d   version 2026-11-29 ingest   status: WARN
Golden     split ratios 4/4 (SLV 2008-07-24 10, IWM 2005-06-09 2, UNG 2018-01-05 0.25, USO 2020-04-29 0.125)
Ex-dates   PASS: 8,242 payments of the 104 theme-pool ETFs; the as-traded close falls 0.97x the payment
           on the date and 0.03x the day before
Coverage   all 104 theme-pool ETFs have 12 months of history at 2021-12-31; six commodity funds have no
           action rows (they pay no cash)
Splits     WARN: 11 of 36 splits show a per-share payment jump over 50% across the split → ETF-KI-5
Income     WARN: 0 capital-gains rows; capital-gains distributions sit inside dividends; return of capital
           is not marked → ETF-KI-4
Open items ETF-KI-4, ETF-KI-5 (and ETF-KI-6 on the ETF bars: ret_total on those ex-dates)
```

Sources:

- The golden split ratios are from the ETF bars verification of 2026-11-29
  (`data/verification/yfinance/bars/etf_us/2026-11-29/report.json`, status WARN, 0 FAIL).
- Every other line is from the IDEA-083 EDA:
  [`eda.md`](../../../knowledge/studies/2026-12-09_eda_etf_yield_carry/eda.md) and
  [`eda_results.json`](../../../knowledge/studies/2026-12-09_eda_etf_yield_carry/eda_results.json).
  The checks are `pit_ex_date`, `coverage_by_year_class`, `split_check`, `posthoc_split_basis` and
  `posthoc_capital_gains_in_dividends`.

## The checks in plain words

### Ex-dates

- **The check.** On each payment, regress the close-to-close return on the payment over the prior close.
  This uses 8,242 payments.
- **The result.** The slope is −0.97 on the recorded date and −0.03 the day before.
- **Intuition.** A fund that pays 0.36% of its price (the median payment) should open about 0.36% lower that
  morning. A slope near −1 on the date and near 0 the day before means the recorded date is the day the
  payment leaves the price, and the amount is about right on average.

### Splits (ETF-KI-5)

- **How payments are stored.** Payments are per as-traded share. SCHD paid 0.755 before its 3-for-1 split and
  0.265 after.
- **The check.** `split_check` restates each payment before a split by the split ratio. It then compares the
  median of the four payments after the split with the four before.
- **The flagged splits.** Eleven split events in ten funds jump by more than 50%. The number is the
  after-over-before ratio:

  | fund | split | ratio | after / before |
  |---|---|---|---|
  | COPX | 2015-11-18 | 1-for-3 | 0.32 |
  | EEM | 2005-06-09 | 3-for-1 | 6.76 |
  | EFA | 2005-06-09 | 3-for-1 | 2.47 |
  | EWT | 2016-11-07 | 1-for-2 | 1.79 |
  | GDXJ | 2013-07-01 | 1-for-4 | 0.02 |
  | IHI | 2021-07-19 | 6-for-1 | 0.42 |
  | LIT | 2015-11-18 | 1-for-2 | 3.74 |
  | OIH | 2012-02-14 | 3-for-1 | 24.48 |
  | OIH | 2020-04-15 | 1-for-20 | 0.31 |
  | URA | 2013-05-16 | 1-for-3 | 0.49 |
  | XBI | 2015-09-11 | 3-for-1 | 0.35 |

- **Data error or real change.** A jump can be a real change in what the fund paid, or an amount stored on the
  wrong per-share basis. Possible real changes are a fund restructure (OIH was a HOLDRS trust before an ETF took
  the ticker around 2011–12) or a cut in payouts (gold miners in 2013). Neither is checked here.
  - The post-hoc test asks whether the close still falls by about the recorded payment before each split.
  - It could not tell the two apart. 19 of 37 pre-split windows have a slope outside [−1.5, −0.5].
  - It is noisy, because one fund has only a few payments in a window, and a day's return is several times a
    payment.
- **What is uncertain.** The 12-month payment sum for these ten funds in the year after each flagged split.
- **It reaches the ETF total returns.** The connector builds the bars' total return from these payments,
  $r_t = (\text{close}_t + \text{dividend}_t + \text{capital gain}_t) / \text{close}_{t-1} - 1$
  (`connectors/yfinance_etf.py`). So if a flagged payment is wrong, `ret_total` of that fund is wrong on that
  ex-date by the same amount over the prior close. EEM and EFA are among the ten.
- **A possible mechanism, not checked.** Yahoo serves dividends split-adjusted to today's share count, and the
  connector undoes that with the split factor. If Yahoo adjusted some old payments differently, the undo step
  would put exactly these windows on the wrong basis.

### Income (ETF-KI-4)

- **No capital gains.** The vendor returns no capital-gains rows. Capital-gains distributions are inside the
  dividends.
- **Specials.** 249 payments are more than three times the fund's recent median. 55% of them are in December,
  when funds pay out capital gains.
- **Over the warning line.** The share of fund-months whose 12-month window holds such a payment is 12.1% in
  international, 11.9% in credit, and 11.1% in sectors and themes. All three are over the EDA plan's 10% line.
- **Return of capital.** It is not marked, and stays unmeasured.
- **Who it affects.** Any card that uses distribution yield. No free source separates the parts (PP-135).

## Known issues opened with this note

- **ETF-KI-4.** Capital gains are inside dividends, and return of capital is not marked.
  - Workaround: read distribution yield with this warning.
  - A card that needs a clean income yield names a paid or issuer source on its `blocked by:` line.
- **ETF-KI-5.** The per-share payments of the eleven splits above are unresolved.
  - Workaround: a card that scores these ten funds' payments in the 12 months after a flagged split checks
    those payments against the issuer's distribution history first, or leaves those fund-months out.
  - Fix: compare the eleven windows with the issuers' distribution files, and record each as a real change or a
    data error.
- **ETF-KI-6** (on `yfinance/bars/etf_us/1d`). `ret_total` on the ex-dates of the ETF-KI-5 windows is built from
  those payments.
  - Workaround: as for ETF-KI-5. A result that leans on these funds' total return on those days names it.
  - Fix: resolved with ETF-KI-5.

## Sign-off

- Signed off WARN by the owner on 2026-12-11 at 01:36 SGT, with the three known issues above. The ledger stamps
  events in UTC, so the tracker shows the sign-off as 2026-12-10.
- The owner's words: "QIANSHOU" (pinyin of 签收), answering "带上这三条已知问题，按 WARN 签收吗？（推荐：签收）".
- An earlier answer on 2026-12-10, "听你的", was not recorded as a sign-off: the question it answered said the dates
  and amounts were right and left out the split finding.
