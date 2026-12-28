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
   `alpha_research/quant_data/dividend_calendar.py`. On the lake of 2026-12-28 (ingest of 2026-12-21) it names 92
   places, 82 missing and 10 paid twice, in 46 funds. 15 funds have fewer than 6 payments and are not judged.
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
to 0.4779 and a conditional test 0.1320 to 0.1335; all others by at most 0.0012. Of today's rules on rebuilt data
(20 screens) no check changes. IDEA-017, 051, 067 and 070 start from saved data and were not rebuilt; a first-order
estimate for them is at most 0.0015.

## The check from now on

The 92 places are in `docs/data/known/etf_us_dividend_gaps.csv`: 27 `vendor_error`, 4 `real` (KWEB 2022-12 and MBB
2021-11 and 2021-12 did not pay; EWW 2015-12-29 is a real second payment), 61 `open`.

- `verify_etf`: a place not in the file is FAIL `dividend_gap_new`; a listed one is WARN `dividend_gap_known`; a
  listed one that no longer shows is WARN `dividend_gap_gone` (the vendor repaired its list, so the lake's numbers
  moved, or the calendar around it changed).
- `ingest_etf_bars`: prints the new places of the funds just written and counts them in its ledger event. It informs
  only; its exit code is the same.

## Open

- 61 places are not settled, among them TIP's months without a payment, CWB 2011-02 and the December rows of the
  country funds in 1999 and 2001.
- **The end of the list is checked for few funds today.** A payment of the last year is judged only for a fund whose
  last price is at most 7 days before the newest of the whole list. On 2026-12-28, 114 of the 120 funds end on
  2026-11-27 and the six credit funds of G225 on 2026-12-18, so the 114 are not judged there. With each fund judged to
  its own last price the rule would also name ITA 2025-12-17, TIP 2026-04-01, 2026-09-02 and 2026-10-01 and XBI
  2026-09-22. They are not in the known file; expect them as new at the next full ingest, unless the vendor has
  filled them by then.
- The rule cannot see a payment that is missing every year, or one the calendar does not expect (INDA 2012-12-18 was
  seen absent in passing and is not named).
- `benchmark_etf` (QQQ, DIA) keeps its own schedule check; this one does not run there.
