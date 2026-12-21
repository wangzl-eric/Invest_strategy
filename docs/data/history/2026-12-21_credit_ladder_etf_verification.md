# Six credit ETFs added to the yfinance ETF lake — verification for the owner's sign-off (G225/G226, 2026-12-21)

Researcher session rf-team-g162-credit-hedge, goal G225 (with G226). Dataset `yfinance/bars/etf_us/1d` (and its
corporate actions). Status asked for: **WARN, the six new symbols only** — the other 114 symbols keep their sign-offs.

## What was done

- `config/universe/etf_lake.yaml`: new group `credit_ladder: [ANGL, FALN, HYBB, SHYG, VCSH, IGSB]`.
- `python -m alpha_research.quant_data.pipelines.ingest_etf_bars --symbols ANGL,FALN,HYBB,SHYG,VCSH,IGSB` (2026-12-21
  14:28 UTC): success, 20,516 sessions and 973 corporate-action rows for the six; the other 114 symbols carried over from
  the last full ingest (ETF-KI-1 rule). Anomalies: 0 revised sessions, 0 deleted sessions, 0 first sessions that differ
  from Yahoo's first trade date.
- `python -m alpha_research.quant_data.verify_etf` (SOP L0-L7): report
  `data/verification/yfinance/bars/etf_us/2026-12-21/report.{json,md}`. Dataset status **WARN**; dataset-level FAIL
  none; golden 6/6. The dataset-level WARN is L5 (the IBKR second source runs separately), as at every sign-off since
  2026-10-18.

## The six symbols

| Symbol | What it holds | Sessions | First session (lake) | Fund inception (issuer) | Last | Zero-volume days | FAIL | WARN |
|---|---|---:|---|---|---|---|---|---|
| ANGL | VanEck fallen-angel high yield | 3,695 | 2012-04-11 | 2012-04-10 | 2026-12-18 | 30 (2012: 9, 2013: 16, 2014: 5) | — | — |
| FALN | iShares fallen-angel high yield | 2,640 | 2016-06-21 | 2016-06-14 | 2026-12-18 | 36 (2016: 29, 2017: 7) | — | — |
| HYBB | iShares BB-rated high yield | 1,557 | 2020-10-08 | 2020-10-06 | 2026-12-18 | 9 (2020) | — | — |
| SHYG | iShares 0-5 year high yield | 3,313 | 2013-10-17 | 2013-10-15 | 2026-12-18 | 1 (2013) | — | — |
| VCSH | Vanguard short-term corporate | 4,294 | 2009-11-23 | 2009-11-19 | 2026-12-18 | 0 | — | — |
| IGSB | iShares 1-5 year investment grade | 5,017 | 2007-01-11 | 2007-01-05 | 2026-12-18 | 0 | — | — |

Every check passed for all six: L0 (snapshot hashes and row counts against the manifest), L1 (schema, one row per
session, no missing prices), L2 (no session off the NYSE calendar, none missing inside the range, first session =
Yahoo's first trade date), L3 (positive prices, open and close inside the day's range, total return against Yahoo's
adjusted close within 1e-4 on plain days and 5e-3 on distribution days, no daily move above 25%, no run of 5 identical
closes), L4 (close available at 16:00 New York), L7 (no revision against a previous snapshot: these are first snapshots).
The issuer inception dates were read on the issuers' pages on 2026-12-21 (VCSH from a search summary of Vanguard's page);
the lake's first session is the first day of exchange trading, 1-7 days after inception.

## What the owner should know before signing

1. **Zero-volume days in the first years.** ANGL 2012-2014, FALN 2016-2017, HYBB 2020, SHYG 2013: on those days the close
   is a quote, not a trade. Monthly returns are barely touched; a daily volatility or a daily signal on these years would
   be. Proposed use: monthly returns for ANGL before 2015 and FALN before 2018.
2. **Index changes inside the history.** ANGL's index changed on 2020-02-28 (unconstrained ICE H0FA to the 10% issuer-capped
   H0CF). IGSB was the iShares 1-3 Year Credit Bond ETF (CSJ) before it became a 1-5 year fund; the date of that change was
   not verified. A study reading IGSB across the change must say so.
3. **Short histories.** HYBB starts after the 2020 downgrade wave; FALN covers one wave (2020), ANGL two (2015-16, 2020).
4. **The other 114 symbols** show `stale_end` (last session 2026-11-27) because this run fetched only the six; that is the
   subset-run rule, not a new issue. The next full re-ingest refreshes them.
5. **Live source:** yfinance daily bars, free and live on 2026-12-21.

## Asked of the owner

Sign off `yfinance/bars/etf_us/1d` at **WARN for the six symbols ANGL, FALN, HYBB, SHYG, VCSH, IGSB**, daily frequency,
with the two notes above (zero-volume years; ANGL's and IGSB's index changes). Until then no study reads them
(IDEA-110's EDA, `knowledge/studies/2026-12-21_eda_fallen-angels/`, declares them `unverified`).
