# OZB options (options on the 30-year T-bond future): verified and signed off (DATA-4, 2026-12-08)

**Status: signed off by the owner on 2026-12-08 as WARN, in the owner's words "签收" (the answer to
the lead's question "OZB 数据按 WARN 签收吗（推荐签收）？"). The verifier reports FAIL on two hard items:
9 unresolved settle conflicts and 1 zero settle in the money. All other checks are within their
lines. Both items and three more are accepted as the exceptions below.**

Pulled with the account's Databento credits on the owner's word of 2026-12-07
("你直接拉数据吧，用到50usd 停止，你需要盘算一下"):

| Dataset | Parent | Sessions | Rows | Cost |
|---|---|---|---|---|
| `databento/options_chain/cme_ozb/1d` | OZB.OPT: quarterly and serial options on ZB, American, premium in points with a 1/64 tick | 4,157, from 2010-06-07 to 2026-12-04 | 3,187,999 | $25.01 (quote $24.72: statistics $10.32, definition $14.40) |

Credits fell from $91.34 to $66.33. The ICE daily bars pulled the same night cost $12.27 (credits
$103.61 to $91.34), so the night's total is $37.28, inside the owner's $50 line. The balance due
stayed $0.00. Jobs: `GLBX-20261207-NWLF8GDKEA` (statistics), `GLBX-20261207-BAREYTDAAC`
(definition).

## What was checked

Validation report: `data/verification/databento/options_chain/cme_ozb/2026-12-08/report.md`.

- **Delivery (L0).** 398 files (199 statistics, 199 definition), every file's SHA-256 checked;
  record counts equal the jobs' counts (statistics 139,064,445; definition 17,792,068). Vendor
  condition: 5,183 days available, 36 degraded (listed in the manifest). Manifest status
  success; code at `origin/main` 9909bfb, clean.
- **Record hygiene (anomaly log).**
  - `final_conflict`: 28 records, 14 contract-sessions. Five belong to instruments without a
    valid definition that session (`unmapped_instrument`, not in the chain). The 9 in the chain
    carry `settle_conflict = True`, and none matters:
    - 7 deep out-of-the-money options, 2017-07 to 2017-10: final 0.007, then 0.001 (both below
      one tick; the later 0.001 is kept);
    - OZBZ6 C2200 on 2016-08-22: 0.001, then 0.0 (kept);
    - OZBZ6 P2200 on 2016-08-22: 0.001, then 49.09375. The kept value equals intrinsic against
      ZBZ6's settle of 170.90625 exactly. 2016-08-22 is also VA-005's event day for ES options.
  - Other kinds, all handled by rule:

    | Kind | Count | Note |
    |---|---|---|
    | `inferred_session` | 1,787,168 | legacy-feed OI and volume |
    | `theoretical_only` | 192,820 | dropped, see notes for research |
    | `missing_ts_ref` | 107,620 | all settlement records, 2010-2017, dropped; the signed-off ES history had 258,862 |
    | `unmapped_instrument` | 31,732 | |
    | `prior_settle_carry` | 11,989 | |
    | `late_revision` | 6,464 | |
    | `zero_pair_placeholder` | 2,018 | |
    | `final_conflict_resolved` | 754 | |
    | `weekend_session` | 8 | |
- **Sessions.** No settle on a weekend or on a day that is neither a CME session nor a ZB
  futures session. No settle after the option's expiry. No settle available before its session.
  - Against the ZB futures chain, the option chain misses 6 sessions:
    - 4 vendor-degraded dates (2014-06-12, 2014-09-23 to 09-25), the same as in the futures
      chain;
    - 2014-03-11 and 2014-03-12, which have no OZB settlement records at all although the vendor
      marks them available (VA-011; the ES options have both days).
  - 11 sessions are outside the CME equity calendar: Good Fridays with rates trading,
    2010-12-24, 2018-12-05 and 2025-01-09. These are the same real sessions already accepted
    for the futures chain.
- **No-arbitrage (P3a).** 3,149,047 strike pairs: 11 monotonicity, 53 slope and 279 convexity
  violations (0.011%; warn line 0.1%), tolerance one tick per leg.
- **Put-call parity against the ZB futures settle (P3b).**
  - 15,854 regressions; median gap 0.0 bp, 99th percentile 0.33 bp, 99.994% within 10 bp.
  - The worst gap is 67.8 bp on 2015-07-03, the US holiday. ZB's settles that day repeat
    07-02's, and the options on ZBZ5 imply a forward exactly 1 point higher.
  - Forwards implied by different expiries on one future agree: median spread 0.04 bp, 99.98%
    within 10 bp.
  - The implied rate minus EFFR has a median of −15 bp (5-95%: −167 to +82 bp). This is
    information only: American exercise and the 1/64 tick make it noisy.
- **Lower bounds (P3c, American: settle ≥ intrinsic − 2 ticks).** 2,675,463 checked, 152 below
  (0.006%). Example: OZBF2 calls on 2011-11-04 sit 4/64 under intrinsic; that day's parity forward
  sits 2/32 under the futures settle. One zero settle in the money: OZBU5 C0110 on 2015-06-29,
  intrinsic 40.9 (VA-010; the raw record was re-pulled and is a golden test fixture).
- **Coverage of the futures checks.** 14.6% of rows have no ZB settle to compare with. They are
  options on ZB contracts beyond the two the chain holds, plus 25,516 rows after 2026-10-26, where
  the ZB chain ends. A CME top-up of the futures chain would close the second part.
- **Same-day expiries.** 20,220 rows (104 regressions) are excluded from P3b and P3c, as for ES.
  For OZB they match the daily settle (median 0.0 bp), so the exclusion costs nothing.

## The verifier change

`scripts/verify_option_chains.py` now takes `--parents`, `--futures`, `--tick`, `--american` and
`--out`. Its defaults are the E-mini run as before. Before the change, a default run would have
swept `cme_ozb` in with ES's tick (0.25, sixteen OZB ticks) and ES's futures. Run for OZB:

```bash
PYTHONPATH=. python scripts/verify_option_chains.py --parents cme_ozb \
  --futures data_lake/clean/databento/futures_chain/cme_ext/1d/root=ZB/part-000.parquet \
  --tick 0.015625 --american OZB \
  --out data/verification/databento/options_chain/cme_ozb/2026-12-08
```

Tests: `tests/unit/test_verify_option_chains.py` (tick tolerance, default parents) and
`TestGoldenOZBU5ZeroSettle` in `tests/unit/test_databento_options_connector.py`.

## Exceptions accepted at the sign-off (in `config/data_exceptions.yaml`)

- `L1_conflict`: the 9 rows above, all immaterial (below one tick, or equal to intrinsic).
- `P3c_zero_in_the_money`: OZBU5 C0110 on 2015-06-29 (VA-010); research treats it as missing.
- `L2_missing_sessions`: 2014-03-11 and 2014-03-12 (VA-011); 2014-06-12 and 2014-09-23 to 09-25
  (vendor-degraded). All are missing sessions, never filled.
- `P3b_holiday`: 2015-07-03, when ZB settles were carried from 07-02. Treat as a non-session.
- `verifier_parameters`: tick 1/64; American lower bound; ZB from `cme_ext` ranks 0-1; same-day
  expiries excluded as for ES.

## Notes for research

- Identify a contract by (underlying, expiration, strike, option_type), never by instrument_id.
- OZB options are American, so parity is an inequality. Take discount factors from parity
  regressions, not from FRED.
- Contract-sessions with only a theoretical settle are not in the chain: 192,820, about 6% of
  rows. They are mostly far wings and long-dated expiries. Of the 35,366 whose future is in the ZB
  chain, 3,221 are within 3 points of the futures settle, about 200 a year.
- A settle below intrinsic is missing (VA-010). 2014-03-11 and 2014-03-12 are missing sessions
  (VA-011).
- Values of 0.001 to 0.007 are nominal settles of far out-of-the-money options, below one tick.
