# Free live source for CME commodity settlements (RF-TEAM G9, 2026-12-02)

**Result: no source qualifies.** Nothing found gives daily settlements by contract month for the 8
commodity roots, is free, needs no account and allows automated collection. One candidate is left,
the broker API (IBKR). It needs the owner's account, so it was **not tried** and has no verdict.
No price was fetched from any source, and nothing was written to the lake. The signed chain
(`databento/futures_chain/cme/1d`, history to 2026-10-23, WARN, signed off 2026-10-28) is unchanged.

## What a live source has to give

The daily **settlement** of the front and the second contract month of CL, NG, GC, SI, HG, ZC, ZS and
ZW, every session after 2026-10-23, available before the next session's trade. A continuous front
series is not enough: curve and basis signals need the second month and the roll dates.

## Verdicts

"FAIL" here means the source cannot be used as the live source, because of its terms or because it
lacks the data. It says nothing about price accuracy: no price comparison was run.

| Source | Contract months? | History and publish time | Automated use | Account or payment | How it fails | Verdict | Read from |
|---|---|---|---|---|---|---|---|
| CME website, daily settlements | all listed months | recent days only (reported: seven); finals about 18:30 Chicago time; reported: from 2027-01-01 public website display of finals waits until 07:00 the next day | website and data terms limit use to personal, non-commercial and bar automated scraping and harvesting | none to view | terms; 5 pages timed out for our fetcher (one try each) | **FAIL** | search excerpts only, pages not read |
| CME public FTP (settlement and SPAN files) | yes | SPAN files retired from FTP 2025-09-15; settlement files moved to DataMine | DataMine licence | registration and subscription | no longer public | **FAIL** | search excerpts |
| Yahoo Finance (`yfinance`) | continuous front (`CL=F` and so on); single-month tickers not checked | not checked | terms §2(d)(ix) bar collecting data by automated means without Yahoo's prior express permission | none | terms | **FAIL** | terms page read, §2 |
| EIA | nearby 1–4, energy only (CL, NG; HO, RB) | ends 2024-04-05 | US government publication; its reuse statement was not read | none | no data after 2024-04-05; no metals or grains | **FAIL** | EIA page read (release 2026-11-25); repo record |
| East Money (`akshare.futures_global_hist_em`) | contract-month symbols in the function's example | not checked | user agreement (2025-07-18) §6.2 bars copying quote data without the exchange's written consent; §6.1 requires permission to use site content; no crawler clause found | §4.1 asks for registration | terms; the function returns a last price and no settlement column | **FAIL** | agreement read; function source read |
| Sina Finance (`akshare.futures_foreign_hist`) | no: one symbol per product | not checked | user agreement (2020-09-23; a newer one not looked for) §10.1 bars copying or downloading by robots without permission | none stated for browsing | terms; no contract months | **FAIL** | agreement read; function source read |
| Barchart | not checked | not checked | terms (2025-07-01) bar data-mining and robot tools | — | terms | **FAIL** | search excerpts |
| Stooq | not checked | not checked | browser-verification challenge on scripted downloads (since 2026-10) | — | blocked; not bypassed | **FAIL** | repo record (SOP L5.6) |
| USDA AMS Market News | no exchange settlement report found (grain cash bids) | not checked | API issues keys on registration | account for a key | not a settlement source; no metals or energy | not a source | search excerpts |
| Third-party APIs (Apify actors, OilPriceAPI, API Ninjas, Massive) | various | not checked | not read | key or payment | excluded by the rules of this check; right to resell exchange data not shown | excluded | search excerpts |
| **IBKR TWS API** | yes | expired contracts kept for 2 years after expiry; a daily bar's close "can be the settlement price if provided" (which `whatToShow` is not said); official settlement hours after the close, Friday's possibly Saturday | an API offered to clients; licence terms for this use not read | **owner's account**, logged-in TWS or Gateway; subscription need and fees not confirmed | not tried | **not rated** | API docs read (pages marked deprecated); pricing pages refused the fetcher |

IBKR fees, unconfirmed: a search excerpt of an old copy of the pricing page gives non-professional
top-of-book data at USD 1.55 per exchange per month, waived above USD 5 of commissions. Whether
historical futures bars need that subscription was not established.

## Yahoo agreement on record (no new fetch)

The chain verification of 2026-10-26 (`data/verification/databento/futures_chain/cme/2026-10-26/`,
check L5.3, run before this note) compared the nearest listed contract with Yahoo's continuous close
on non-roll days, 2010 to 2026-10. Share of days exactly equal: CL 99.95%, NG 99.92%, GC 61.9%
(85.5% within 0.5%), SI, HG, ZC, ZS and ZW 100%. This covers one continuous series only and does
not change the verdict above. The same verifier and the ETF lake collect from Yahoo by script; what
the terms mean for them is outside this check and is raised with the research lead.

## The signed chain's own limit

The chain holds the nearest **4 listed expiries** for GC, SI, HG, ZC, ZS and ZW (6 for CL and NG).
Metals list serial months, so the second **active** month is often not among the four. Over
2026-07-23 to 2026-10-23 (`--targets-only`), where "next" is the second leg of `curve_features`:

| root | sessions with a front | sessions with a next leg | next leg is a serial month |
|---|---|---|---|
| CL, NG, ZC, ZS, ZW | 66 | 66 | 0 |
| GC | 66 | 64 | 40 |
| SI | 65 | 44 | 44 (all) |
| HG | 65 | 44 | 44 (all) |

So in this window silver and copper never had a second active month in the chain, and a live source
cannot be checked against it for that leg. A signal defined on the first two active months (the
wording of IDEA-065) differs from one defined on the `curve_features` legs for the metals, and
IDEA-065's EDA plan names both. The full history was not counted.

Contracts a source must have for this window (front, then next):

| root | front | next |
|---|---|---|
| CL | U26 V26 X26 Z26 | V26 X26 Z26 F27 |
| NG | Q26 U26 V26 X26 | U26 V26 X26 Z26 |
| GC | Q26 V26 Z26 | V26 X26 Z26 F27 |
| SI | U26 Z26 | V26 F27 |
| HG | U26 Z26 | V26 F27 |
| ZC | U26 Z26 | Z26 H27 |
| ZS | X26 | F27 |
| ZW | U26 Z26 | Z26 H27 |

## Comparison script, ready for a candidate

`scripts/compare_futures_live_source.py` reads a candidate file (`session_date, root, contract,
settle`) and reports, per root and leg: sessions present, sessions within half a tick, largest
difference in ticks, missing sessions, agreement on the sessions where the leg changed contract,
sessions the chain does not have, and the price-unit ratio. It prints numbers and gives no pass or
fail. Checked on 2026-12-02 against a copy of the chain itself (16 legs, every session present and
equal) and a copy with two planted faults (one CL price moved 3 ticks, one ZS session removed; both
reported). The candidate file stays outside git.

## What would change the result (for the research lead and the owner)

1. A read-only IBKR historical pull, like the ETF cross-check L5.6: owner logs in to TWS or Gateway;
   daily bars for the contracts above; compare with this script. Pass criteria are fixed before the
   run. The contracts of the window are inside the 2-year limit for expired futures. To settle in the
   same run: is the daily close the settlement for all 8 roots, at what time does it appear, what do
   the subscriptions cost.
2. A licensed or paid feed (owner purchase, DX30).
3. Neither: the futures theme has no live source, and cards on these roots stay `frozen`.

## Limits of this check

Web search and single page reads, about one hour. CME's own pages were not read. No robots.txt was
read. Terms change; none of this is legal advice.
