# ETF dividend list: gaps and doubled rows (G313, 2026-12-28)

Dataset: `yfinance/bars/etf_us/1d` with its payments in `yfinance/corporate_actions/etf_us/1d`. Known issue
`dividend-gaps`. **The lake is not changed; a correction is the owner's word.**

## What

Yahoo's dividend list loses a payment here and there and sometimes carries one twice. The total return in the lake is
built from that list, so the price checks do not see it. 27 rows in 23 funds are proven errors of the vendor:
22 payments missing (12 of them on 2012-11-01, the first ex-date after the exchange was closed for the storm) and
5 rows too many.

## How found

1. By the fund's own payment calendar, from the lake alone: the rule of
   `alpha_research/quant_data/dividend_calendar.py`. On the lake of 2026-12-28 (ingest of 2026-12-21) it names 99
   places in 47 funds: 87 missing, 10 paid twice and 2 funds that stopped paying (INDA, SKYY). 15 funds have fewer
   than 6 payments and are not judged.
   A second program, written by a second agent from the same words without seeing this one, finds the same places
   among the missing and paid-twice ones (the rule for stopped funds came later and it does not have it). Its first
   run had joined two pairs of lost payments that lie at most 24 days apart into one row each (TIP December 2008,
   VNM December 2024), and it named none of the five of the last year, having the condition on the newest price that
   is described below. A copy of it without these two differences names the same 97 places, all 27 proven rows among
   them.
2. 27 of them were read against public pages (web search and page reader, two pages a row). For TLT, IEI, IGSB, SHY
   and CWB the fund's annual report on sec.gov agrees; LQD's report differs from the pages on the size, not on the
   gap. The other rows rest on public dividend pages only, which may share one data supplier. For CWB 2016-05 the
   choice between the two dates rests on one page.

## The 27 rows

| fund | our list | ex-date | sources |
|---|---|---|---|
| TLT | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/TLT) · [2](https://www.dividendvision.com/dividends/tlt-dividend-history) |
| LQD | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/LQD) · [2](https://www.dividendvision.com/dividends/lqd-dividend-history) |
| HYG | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/HYG) · [2](https://www.dividendvision.com/dividends/hyg-dividend-history) |
| EMB | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/EMB) · [2](https://www.dividendvision.com/dividends/emb-dividend-history) |
| PFF | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/PFF) · [2](https://dividendhistory.org/payout/PFF/) |
| MUB | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/MUB) · [2](https://www.dividendvision.com/dividends/mub-dividend-history) |
| IEI | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/IEI) · [2](https://www.dividendvision.com/dividends/iei-dividend-history) |
| IGSB | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/IGSB) · [2](https://www.dividendvision.com/dividends/igsb-dividend-history) |
| MBB | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/MBB) · [2](https://www.dividendvision.com/dividends/mbb-dividend-history) |
| SHY | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/SHY) · [2](https://www.dividendvision.com/dividends/shy-dividend-history) |
| FLOT | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/FLOT) · [2](https://assetsanalyzer.com/etf/FLOT/dividends) |
| CWB | lacks the payment | 2012-11-01 | [1](https://www.digrin.com/stocks/detail/CWB) · [2](https://assetsanalyzer.com/etf/CWB/dividends) |
| VOX | lacks the payment | 2014-12-18 | [1](https://www.digrin.com/stocks/detail/VOX/) · [2](https://www.etfreplay.com/etf/vox) |
| AMLP | lacks the payment | 2015-11-10 | [1](https://www.digrin.com/stocks/detail/AMLP/) · [2](https://dividendhistory.org/payout/AMLP/) |
| SHYG | lacks the payment | 2016-03-01 | [1](https://www.digrin.com/stocks/detail/SHYG/) · [2](https://www.etfreplay.com/etf/shyg) |
| SHYG | lacks the payment | 2016-04-01 | [1](https://www.digrin.com/stocks/detail/SHYG/) · [2](https://www.etfreplay.com/etf/shyg) |
| QUAL | lacks the payment | 2014-12-24 | [1](https://www.digrin.com/stocks/detail/QUAL/) · [2](https://www.etfreplay.com/etf/qual) |
| QUAL | lacks the payment | 2016-03-23 | [1](https://www.digrin.com/stocks/detail/QUAL/) · [2](https://www.etfreplay.com/etf/qual) |
| ZROZ | lacks the payment | 2016-04-01 | [1](https://www.digrin.com/stocks/detail/ZROZ/) · [2](https://www.etfreplay.com/etf/zroz) |
| MBB | lacks the payment | 2016-03-01 | [1](https://www.digrin.com/stocks/detail/MBB/) · [2](https://www.etfreplay.com/etf/mbb) |
| VCSH | lacks the payment | 2015-11-02 | [1](https://www.digrin.com/stocks/detail/VCSH/) · [2](https://www.etfreplay.com/etf/vcsh) |
| INDA | lacks the payment | 2013-06-27 | [1](https://www.digrin.com/stocks/detail/INDA) · [2](https://dividendhistory.org/payout/INDA/) |
| VGK | has a row too many | 2020-12-18 | [1](https://www.digrin.com/stocks/detail/VGK/) · [2](https://www.etfreplay.com/etf/vgk) |
| CWB | has a row too many | 2016-05-03 | [1](https://www.digrin.com/stocks/detail/CWB) · [2](https://www.etfreplay.com/etf/cwb) |
| IWD | has a row too many | 2003-12-16 | [1](https://www.digrin.com/stocks/detail/IWD/) · [2](https://www.etfreplay.com/etf/iwd) |
| EWH | has a row too many | 2003-12-16 | [1](https://www.digrin.com/stocks/detail/EWH/) · [2](https://www.etfreplay.com/etf/ewh) |
| TIP | has a row too many | 2008-04-03 | [1](https://www.digrin.com/stocks/detail/TIP/) · [2](https://www.etfreplay.com/etf/tip) |

## Effect on results

From the research lead's run of 2026-12-28 on a scratch copy of the lake with the 27 rows put right (the control
without a change reproduced all 37 tests): 15 tests the same, 22 move, **no verdict, gate, outcome or reason of a
recorded check changes**. The largest change of a review is the old base book's Sharpe, 0.520 to 0.526; then 0.4754
to 0.4779 and a conditional test 0.1320 to 0.1335; all others by at most 0.0012. These Sharpe ratios are above cash and
after costs (the review of June 2026 alone had no cash rate saved). Of today's rules on rebuilt data
(20 screens) no check changes. IDEA-017, 051, 067 and 070 start from saved data and were not rebuilt; a first-order
estimate for them is at most 0.0015.

## The check from now on

`docs/data/known/etf_us_dividend_gaps.csv` holds 103 places (91 missing, 10 paid twice, 2 stopped funds) in 48
funds: 27 `vendor_error`, 4 `real` (KWEB 2022-12 and MBB 2021-11 and 2021-12 did not pay; EWW 2015-12-29 is a real
second payment), 72 `open`. It also holds 15 `short` rows, without a date or a class: BNO, CORN, CPER, GLD, GSG, IAU,
PALL, PPLT, SLV, SOYB, UNG, USL, USO and WEAT have no payment in the lake, FDN has 5.

Four listed places are not found by the rule today and are only carried on:

| place | why the rule does not name it today |
|---|---|
| BOTZ 2024-12-28 | no payment near that day in December 2022; named once a payment near 2026-12-28 is in the lake |
| XBI 2026-03-24 | no payment near that day in March 2024; named only in March 2028 |
| CIBR 2021-03-26 | no payment near that day two years before or after (2023-03 is itself listed) |
| TIP 2014-10-01 | no payment near that day two years before or after (both are listed) |

- `verify_etf`: a finding not in the file, a too short fund without its row included, is FAIL `dividend_gap_new`; a
  listed gap is WARN `dividend_gap_known`; a listed row whose place in the vendor's list has changed (a payment stands
  there now, a double's two payments are no longer both there, a stopped fund's last payment is another one, a short
  fund has 6 payments) is WARN `dividend_gap_gone`: the lake's numbers moved. A listed row that the rule merely stops
  finding stays known.
- `ingest_etf_bars`: prints the new findings of the funds just written and counts them in its ledger event. It informs
  only; its exit code is the same.

**When a lost payment rings:** 24 days after its usual day if the fund also paid near that day one and two years
before; otherwise only when the payment two years after has arrived (and the one a year after is there). When nothing
is paid for 400 days after the last payment in the list, the next one rings as `stopped`, also where the condition two
years before would keep a `missing` row back (INDA). A fund that stops monthly or quarterly rings month by month first
and as `stopped` after that. One lost payment can be two rows (VNM 2024-12-18 and 2024-12-27 come from two payments
of December 2023).

## Tried on errors put in on purpose

The second agent damaged copies of real lists in ten ways (a payment taken out in the middle, in the last twelve
months, the newest one, two in a row, a whole year; one entered twice; one moved by 20 days) and wrote down before
running anything what should ring. The check then answered all ten as written down and stayed silent on five untouched
copies. Its first version was silent about the last year of 114 of the 120 funds, because it asked whether a fund's
prices reach the newest price of the whole list, and six funds had prices three weeks newer; that condition is gone.

With the `stopped` kind added, eight of the ten are answered word for word and the five untouched copies stay silent.
The other two ring at the same dates under the new word: SMH's newest yearly payment taken out, and the last of SPY's
four payments of a whole year taken out.

A third person then tried to break it (2026-12-28). From that came the four carried places, the `stopped` and `short`
rows, the check of the list file and the exact words on when a loss rings. Replayed on month ends from 2008-01 to
2026-11, 67 `missing` places and 12 `stopped` places that are not listed rang at some month end; none of them is a
finding today. Three of the 12 are BIL, in years of near-zero rates.

## Open

- 72 places are not settled, among them TIP's months without a payment, CWB 2011-02 and the December rows of the
  country funds in 1999 and 2001. Seven are dated after 2025-09-30, where exploratory data stop: ITA 2025-12-17, TIP
  2026-04-01, 2026-09-02 and 2026-10-01, XBI 2026-03-24 and 2026-09-22, and INDA (stopped, 2025-12-17).
- INDA has no payment after 2024-12-17 and SKYY none after 2022-09-23. Whether the funds stopped or the vendor lost
  the rows is not known. SKYY's months lie inside the years tests read; which tests use SKYY was not looked up.
- When a stopped fund pays again its `stopped` row is gone, and a hole behind it can ring later under its own name:
  if INDA pays each December from 2026, `missing 2025-12-17` rings as new about December 2027.
- What the rule cannot see: a wrong amount on the right day; a day wrong by less than 24 days; a lost special
  payment; one of two payments within 24 days of each other (many monthly funds pay twice in December); a loss in a
  fund's first year (INDA 2012-12-18 is absent and not named); the second of the same payment lost two years running
  (IGV has no payment from June 2023 to June 2026 and XBI none from March 2021 to June 2023: cause not known; both paid
  again later, and the list names neither stretch).
- `benchmark_etf` (QQQ, DIA) keeps its own schedule check; this one does not run there.
