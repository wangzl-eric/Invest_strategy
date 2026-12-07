# CME extension: 29 more futures roots, verified for the owner's sign-off (DATA-3, lead goal G56, 2026-12-07)

**Status: WARN, not signed off.** Two new daily chains from Databento GLBX.MDP3 (statistics and
definition schemas), bought with the account's free credits on the owner's word of 2026-12-07
("现在其实有免费的额度，你可以直接下载最需要的，做一些测试"):

| Dataset | Roots | Contracts held per session | Sessions | Rows | Cost |
|---|---|---|---|---|---|
| `databento/futures_chain/cme_ext/1d` | 29: HO RB BZ PL PA KE ZM ZL ZO ZR LE HE GF 6E 6J 6B 6A 6C 6S 6N 6M ZT ZF ZB UB TN YM EMD NKD | energy 6, metals and grains 4, oats and rice 3, currencies, rates and equity 2 | 2010-06-07 to 2026-10-26 | 357,625 | $5.66 (quote; the portal's credits fell from $110.73 to $105.07) |
| `databento/futures_chain/cme_fx/1d` | 6 currencies: 6E 6J 6B 6A 6C, 6M | 5 (6M 7) | 2010-06-07 to 2026-10-26 | 132,249 | $1.46 (quote; credits fell from $105.07 to $103.61) |

A requested depth of N keeps the N nearest contracts (c.0 to c.N-1); the download fetches one more
for roll days and trims it. Both pulls together used $7.12 of the $110.73 free credits; the balance
due stayed $0.00.

`contracts.yaml` reads each root from the chain its spec names (`lake_universe`): the six currencies
from `cme_fx`, the other 23 from `cme_ext`. The six currencies' files in `cme_ext` stay in the lake,
unused (deleting them is the owner's call).

## cme_ext: what was checked

Validation report: `data/verification/databento/futures_chain/cme_ext/2026-12-07/report.md` (WARN).

- **Delivery.** 394 files (197 statistics, 197 definition), every file's SHA-256 checked, record
  counts equal the jobs' counts; vendor condition 5,147 days available, 32 degraded (listed in the
  report); manifest status success.
- **L1-L4.** No duplicate keys, no sentinels, no weekend sessions, no settle published before its
  session, no roll before expiry. NaN settles: 46 rows over 9 roots (PL 12, PA 10, EMD 8, YM 7,
  TN 4, BZ 2, HE 1, HO 1, LE 1).
- **Moves above 25% in a contract.** Seven. Six are real March-April 2020 moves (palladium +25% on
  2020-03-25 across four months; RBOB -32% on 2020-03-23 and +25% on 2020-04-22). One is a vendor
  error: 6MF7's final settle on 2017-01-13 is 0.004607, a tenth of its prior settle (VA-009). 6M
  holds quarterly months only, so the held series never reads it.
- **Yahoo Finance (front continuous).** Same-day settles within 0.5% on 99.8% or more of 3,013 to
  4,054 days for 28 roots; equal to the last digit on 98.4% or more for all but 6J (64.9% equal,
  100% within 0.5%). EMD: Yahoo has no series, so no comparison.
- **EIA (HO, RB).** The chain's hold-contract-2 returns against EIA's NYMEX nearby history:
  same-calendar match 1.000 (HO) and 0.999 (RB) over 3,461 and 3,466 common sessions.
- **Economics against the definitions** (one file, 2025-09). Every tick and contract size matches
  `contracts.yaml` except palladium: tick 0.50 now (0.05 to 2015, 0.10 in 2019), fixed to 0.50 /
  $50. Prices are in the units the multipliers assume (cents for grains and livestock, dollars per
  hundredweight for rice, points of par for Treasuries).
- **Last-trade rules against every lake expiry.** All 3,398 expired contracts (2010-2026) match
  after five fixes, each pinned by a test in `tests/unit/test_futures_spec.py`:
  - Brent (BZ): ICE's rule, London business days. To the February 2016 contract: the business day
    before the 15th day prior to the delivery month (rolled back to a business day). From March
    2016: the last business day of the second month before, one day earlier when that is the
    business day before New Year's Day (every February contract), and London's August bank holiday
    moves it (2020-08-28, 2026-08-28).
  - Feeder cattle (GF): last Thursday; November: the Thursday before Thanksgiving; a week earlier
    while a holiday (Good Friday, Memorial Day) falls on it or the four weekdays before.
  - Currencies stopping two bank days before the third Wednesday: US bank holidays count, so
    Columbus Day moves October serials to Friday (2019, 2024, 2025).
  - Mexican peso (6M): two bank days before, not one.
  - TN: see FUT-KI-6.
  The platform takes each listed contract's expiry from the lake, so these rules only date contracts
  the lake does not hold; no return or roll in the lake changes.

## Issues found (data tracker)

- **FUT-KI-6.** Rows under TN from 2010-10-04 to 2012-04 are another CBOT product (Feb/May/Aug/Nov
  Wednesday expiries, mostly NaN settles, no open interest). The Ultra 10-Year starts 2016-01-11.
  `contracts.yaml` sets `data_start: 2016-01-11`, which the continuous series and curve features
  honour.
- **FUT-KI-7.** CME lists serial months for 6E 6J 6B 6A 6C since 2017 (6M always). Holding two
  contracts (c.0-c.1), the chain then never holds two quarterly months, so carry between the front
  and next quarterly cannot be computed, and the held contract rolls through a serial month for one
  or two sessions each quarter (returns stay correct: both legs are live at each roll). Measured:
  share of sessions with two quarterlies live 0.411 for the five (1.0 to 2016, 0.14 in 2017, 0
  after) and 0 for 6M. Fixed by the deeper `cme_fx` chain. (The ledger entry first said c.0-c.2;
  corrected by a note of 2026-12-07.)
- **VA-009.** 6MF7 final settle 2017-01-13 (above).

## cme_fx: what was checked

Validation report: `data/verification/databento/futures_chain/cme_fx/2026-12-07/report.md` (WARN).
Pulled because of FUT-KI-7, after the first data check and before any number of the breadth study
(`knowledge/studies/2026-12-07_cme_ext_breadth/`) was computed.

- **Delivery.** 394 files (197 statistics, 197 definition), every file's SHA-256 checked, record
  counts equal the jobs' counts (17,445,073 statistics and 195,573 definition records); manifest
  status success; the same 32 vendor-degraded days as `cme_ext`.
- **L1-L4.** No duplicate keys, no sentinels, no weekend sessions, no settle published before its
  session, no open interest before the session's end, no roll before expiry. NaN settles: 2 (6BX7,
  a serial month, on 2017-07-17 and 2017-07-18). Sessions missing on NYSE open days: 2014-06-12 and
  2014-09-23 to 2014-09-25 (vendor-degraded days, as in `cme_ext`), plus 2013-12-31 for 6M.
- **Moves above 25% in a contract.** One: 6MF7 on 2017-01-13, the VA-009 vendor error again (logged
  as a note on this dataset). 6M is held in quarterly months only, so the held series never reads it.
- **Yahoo Finance (front continuous).** Same-day settles within 0.5% on 100% of 3,974 days for 6E,
  6J, 6B, 6A and 6C, equal to the last digit on 100% for all but 6J (64.9%: Yahoo rounds the yen
  contract); 6M within 0.5% on 99.97% of 3,919 days.
- **Last-trade rules against every lake expiry.** All expired contracts match, serial months
  included: 143 for each of the five, 197 for 6M (2010-2026).
- **Depth, the reason for this chain.** Share of sessions with two quarterly months live: 0.979 to
  0.981 for the five (0.411 in `cme_ext`) and 1.000 for 6M (0 in `cme_ext`). To 2025-09-30 the only
  misses are each serial month's last trading day, about 4 sessions a year (carry is missing that
  day; returns are not). In 2026 CME lists more serial months and the five-contract chain misses
  longer stretches (FUT-KI-8).

## Issues found in cme_fx (data tracker)

- **FUT-KI-8.** In 2026, 6E 6J 6B 6A 6C hold one quarterly month on 22-24% of sessions (6E: 6
  sessions in April, 18 from mid-June to mid-July, 25 from mid-September to 2026-10-19). Held
  returns are unaffected; front-next carry is missing on those sessions. History to the 2025-09-30
  exploratory cutoff is unaffected. A run that reads FX carry after 2025-09-30 (the holdout) needs
  the five re-pulled from 2025-10 at depth 7, as 6M.

## Sign-off

- 2026-12-07, about 08:39 SGT, the owner in the research-lead session, verbatim: "两份数据都签收". Both chains
  are signed off at WARN (`databento/futures_chain/cme_ext/1d`, `databento/futures_chain/cme_fx/1d`), recorded
  with `python -m alpha_research.quant_data.tracker signoff` (ledger `kind: signoff`, `by: owner`).
- FUT-KI-7 is resolved by the `cme_fx` sign-off. FUT-KI-8 and VA-009 stay open as known exceptions.
