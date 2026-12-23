### 2026-12-23 — G286: the dollar index, exchange rates and the Fed's balance sheet are dated by their release day (agent of the research lead)
- Why: audit finding A09-6. `pit.py` showed every daily exchange rate and dollar index (Fed release H.10) one day after its own
  date. The Fed publishes a whole week together on the next Monday at 16:15 New York, after the close, so the old date was 3 to
  8 calendar days too early on every row. The Fed's balance sheet (H.4.1, Thursday 16:30) was one day early in weeks with a
  Thursday holiday, 2.9% of weeks.
- What changed: one release rule per release in `pit.py` (`WeeklyRelease`, `H10`, `H41`), with its source in the comment. A value
  is usable the day after its release, and a federal holiday moves the release to the next business day. H.10 covers `DTWEXBGS`,
  `DEXUSEU`, `DEXJPUS` and any other `DEX*` or `DTWEX*` id; H.4.1 covers `WALCL`, `WTREGEN`, `WRESBAL` and the seven `TREAS*`.
  All other series keep their lag.
- What a reader gets, the latest value's own date at that day's close (read from the lake, before and after):

  | Series | Day asked | Before | After |
  |---|---|---|---|
  | DTWEXBGS, ordinary week | Mon 2025-08-25 | Fri 08-22 | Fri 08-15 |
  | DTWEXBGS, ordinary week | Tue 2025-08-26 | Mon 08-25 | Fri 08-22 |
  | DTWEXBGS, ordinary week | Fri 2025-08-29 | Thu 08-28 | Fri 08-22 |
  | DTWEXBGS, Labor Day on Monday 09-01 | Tue 2025-09-02 | Fri 08-29 | Fri 08-22 |
  | DTWEXBGS, Labor Day on Monday 09-01 | Wed 2025-09-03 | Tue 09-02 | Fri 08-29 |
  | WALCL, ordinary week | Fri 2025-06-13 | Wed 06-11 | Wed 06-11 |
  | WALCL, Juneteenth on Thursday 06-19 | Fri 2025-06-20 | Wed 06-18 | Wed 06-11 |
  | WALCL, Juneteenth on Thursday 06-19 | Mon 2025-06-23 | Wed 06-18 | Wed 06-18 |

- Lake files are not rewritten. Their stored `value_available_at` for these 13 series is the old, earlier day; `lake.scan` (so
  `research.load`, `bundle.macro()`, `load_fred`, the reviews and the regimes) returns the later of the stored date and the
  rule's. The other 61 FRED series in the lake read exactly as before (all 74 compared, to 2025-09-30). `verify_fred`
  does not look at these 13 today: it checks only the series of the last ingest manifest (six credit series of 2026-12-22)
  and passes. Their stored dates stay old until they are ingested again.
- A whole H.10 week now shares one availability date, so a frame keyed by availability has one value a week, the latest day's.
  `as_of_series` picks it whatever the row order.
- Check of the rule against ALFRED's first-publication days: DTWEXBGS 99.95% of days (2019-02 on), DEXUSEU and DEXJPUS 98.8%
  (2014-03 on), H.4.1 99.2% to 99.4% of weeks (2010 on). The rest were posted later than the rule, one day earlier.
- Not covered: one-off closures of the government, FRED posting late, and May 2006 to December 2008, when the Fed posted daily
  and the rule is a few sessions late (the safe side). Treasury yields and DTB3 stay at 1 day, which rests on the Treasury's own
  posting the same evening; the Fed's H.15, and FRED's copy, come one business day later.
- Recorded results stay as recorded; nothing was re-run. A future rerun would read later dates in:
  - exchange rate or dollar index as an input: `dollar_trend_idea051`;
  - dollar index in the fail test only (`dollar_rally`): `commodity_carry_xs_idea053`, `lt_reversal_country_idea062`, and the
    draft `holdout_spec.yaml` of IDEA-105, not run;
  - balance sheet as an input, holiday weeks only: `reserve_drain_idea016`, `issuance_mix_xs_idea005`;
  - balance sheet in the fail test only (`qe_expanding`), holiday weeks only: `duration_carry_ts_idea049`,
    `duration_carry_xs_idea049`, `credit_equity_wedge_idea017`, `auction_cycle_ts_idea074`, `auction_cycle_ts_idea074_rs3`,
    `stock_bond_hmm_regime_idea001`, `stock_bond_corr_regime_idea001`, `vol_spike_idea052`, `cond_sbcorr_gate_6040_bond_leg`,
    `cond_vix_term_gate_equity_rp`, `cond_rv_stress_gate_equity_rp`;
  - studies that read these series by availability date: the liquidity gate (IDEA-093, looks 57-58, dollar over ten sessions; a rerun must
    also raise the +5 days in `liq_inputs.described()` to +9, or the last two days of the dollar are missing),
    the ETF meta-label features (`features_g63.py`, yen), the ML feature sets of 2026-12-04 (`feats.py`, `features_e.py`,
    dollar), the triple-barrier sandbox of 2026-12-19 (yen), the monthly dollar in `flat_2014_2018` and the crude-curve
    study, the tail-hedge table by crash type (IDEA-085), and the EDAs that use the two regimes above;
  - **two closed studies take a daily change of an H.10 series by availability date, and today's code would give another
    quantity without an error: one jump a week and four zeros.** They are the check `fail_dollar_rally` of IDEA-083
    (`2026-12-09_eda_etf_yield_carry/checks.py`, daily beta to the dollar) and the yen's 21-day over 252-day volatility in
    `2026-12-04_drawdown_leaders/scan.py` (`DEXJPUS.rvr`). `eda run` refuses the first for its blank-row line (G129), and the
    repair that message offers, `load_fred(..., on=days)`, is not enough here. Before any rerun, compute the daily change on
    `reference_date` and then date the finished number by its release (`pit.available_dates`). Recorded numbers stay.
- Every other reader of these series in the repo was read for the same trap: they use levels, changes over ten sessions or
  more, or month ends, or they read by the value's own date as description.
- `quant_data.api.get_data` does not serve `DTWEXBGS` at all (unknown ticker, before and after). The dollar's new dates reach
  readers through `lake.scan`, `research.load`, `bundle.macro()` and `load_fred`.
- Files: `alpha_research/quant_data/pit.py`, `lake.py`, `connectors/fred_series.py`, `pipelines/ingest_fred.py`, `verify_fred.py`;
  `tests/unit/test_pit.py`, `tests/unit/test_fred_lake.py`; `docs/guides/strategy_pool_workflow.md`; the IDEA-051 card's
  Testability row; docstrings of `signals/bundle.py`, `signals/library/issuance.py`, `signals/library/liquidity.py` and
  `knowledge/shared/eda/data.py`; dated notes in `docs/plans/2026-12-21_g207_check_g206.md`,
  `docs/plans/2026-12-21_g207_pit_lags/measure_pit_lags.py` and
  `scripts/g129_blank_rate_days.py`; `docs/data/ledger.jsonl` and `DATA_TRACKER.md`
- Status: COMPLETE
