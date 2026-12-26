# 结题书 — theme futures-roots-xs (CME futures roots, cross-section)

<!-- 2026-12-02: written by researcher futures-roots-xs, plan G16 (RF-TEAM). Stacked on wangzl-eric/Invest_strategy#178. The lead called stop condition 2 on 2026-12-02 01:58. -->

Outcome: **closed**. No spec, no screen, no recorded trial was spent in this theme. Two cards were written, one EDA was run.

*Note, 2026-12-24: the 0.20 pass-chance line used below is history (abolished 2026-12-21, DX165), so the theme was stopped by a rule no
longer in force. IDEA-067 was reopened on 2026-12-22, narrowed to currencies, and closed on 2026-12-23 after its one recorded run.*

## Question and thesis

Can the CME futures roots, ranked against each other, give a score that earns something the ETF books do not already have? Two routes were tried:

- a **curve-pressure score** (IDEA-065): whoever is bound to a particular contract month (hedgers with delivery dates, index rolls) pays speculators and intermediaries when the funding to take the other side is tight. A risk premium. It fails when that funding leaves, when the roots all move together, when more capital learns the trade, or when one delivery squeeze fills the window.
- a **carry ranking across asset classes** (IDEA-067, Koijen et al. 2018): the holder of the unattractive side of a curve, a hedger or a funding need or a product book, pays the risk taker. A risk premium, paid for bearing recession, liquidity and volatility risk. It fails in a volatility spike, a long equity bear market, a fast hiking cycle for the rate roots, and once the effect is crowded.

## Cards

| Card | Level reached | What stopped it |
|---|---|---|
| IDEA-065 basis-momentum-pays-for-clearing-the-curve | EDA done, researcher recommended `conditioner`, lead decided **close** (2026-12-02) | 8 roots carry 4.81 independent bets and the signed score can be computed on 6; a six-name sort sits below the 0.20 power line the card already misses at eight |
| IDEA-067 high-carry-futures-pay-the-risk-taker | Card with written prior, EDA plan committed before any data run; EDA not run | `lead power` 0.175 (below 0.20); frozen live source |

Stop condition 2 of the theme (no card reached 0.20 lead power after two attempts) holds: IDEA-065 prints 0.212 only at a reading the lead ruled out (too few names for the table), IDEA-067 prints 0.175. Stop condition 1 (no verified free live source by 2026-12-13) was not yet reached, and the live source status is `frozen` for both cards.

## What the data said

IDEA-065 (descriptive EDA, no predictive look, concluded 2026-12-02):

- Calendar demand exists: in 8 of 8 roots the first contract loses 60% to 82% of its open interest in the 20 sessions before the roll.
- The spread is wider in high-volatility months (median ratio 1.61; 1.48 once March to May 2020 is removed, and crude oil falls from 5.04 to 0.81, so crude's support is that one stretch). Open-interest share moves with it (1.29).
- Overlap with other styles is low: rank correlation with momentum 0.26, with carry 0.14; one-month rank autocorrelation 0.87.
- Breadth is the problem: **4.81 effective bets across 8 roots** over 184 months (4.67 to 2021-12). The score is computable only for CL, NG, GC, ZC, ZS, ZW, because the second leg of SI and HG is usable on about 81.5% and 81.4% of days and never reaches the 230 usable days the rule asks for (at most 209). Six scored roots carry 4.20 bets.
- Failure conditions: a bear market was seen (mean correlation 0.36 against 0.21, only 56 sessions); a volatility spike is undecided; "the imbalance shrank after 2021" is refuted (dispersion 1.76 times higher since 2021); a delivery squeeze does not dominate.
- The platform's held-contract series is the card's first leg on only 39% (NG) to 89% (HG) of sessions, so any spec must name which leg it trades.

IDEA-067 (card level, EDA not run): written prior monthly cross-sectional rank IC 0.020 (0.01 to 0.03), converted from the paper's class Sharpe ratios (equity indices 0.91, ten-year bonds 0.52, US Treasuries 0.68, commodities 0.60, all classes 1.20) and cut for a US-only set. Commodity slopes in the paper's Table 4 are weak (0.01 to 0.07, t 0.1 to 0.9), and our nearest earlier card IDEA-053 (commodity carry on five ETFs) failed with IC 0.003. At most 14 roots can be scored; the training period has a median of 11 names (13 to 2025-09). The power table starts at 12 names and 7 trials; at 9 trials and 12 names it prints 0.175, an upper reading.

Free live source (plan G9): none for the eight commodity settles. Checked and failed: the CME site and FTP, Yahoo, EIA (ends 2024-04-05), akshare, Barchart, Stooq. The IBKR API read-only history (owner's account) is the only candidate.

## What is kept

1. **IDEA-065's score as a conditioner candidate** for the ETF commodity sleeve. Lead decision: close (lead, 2026-12-02); the score is kept as a research input there, not a signal of its own, **blocked by** a live futures source (the CME history ends at the 2026-10-23 session). The conditions in the EDA (6 scored roots, the 2020-03 to 05 stretch, the first-leg definition) travel with it. The card's role is `conditioner` with a `*role:*` line, and its `*eda:*` line and the study's `next_step` say the same.
2. **What could raise IDEA-067's power**: more names from non-US index, bond and currency futures (the 18-name table row; paid data, which the owner buys by hand, DX30), or published US-only evidence that supports a prior of 0.025 or more. Neither exists today.
3. **The G9 result**: no free live source for the CME settles. The IBKR read-only history goes on Saturday's data-needs list (DX37). Until a source is verified, any futures spec stays `frozen`.
4. **Two platform findings** (no fix made here):
   - **`futures_returns` raises for every root outside CL, NG, HO and RB** (reviewer finding F3; checked here root by root on 2026-12-02, call `futures_returns(root, start, end)` on a window with data). Of the 15 roots the review accepts: CL and NG work; the other 13 fail. GC, SI, HG, ZC, ZS, ZW, ES, NQ, ZN, ZQ fail with `TypeError: '<' not supported between instances of 'numpy.ndarray' and 'Timestamp'`; RTY, SDA and SR3 fail with the same `TypeError` on 2022 and on 2015 with other errors because those roots have no data yet (`KeyError: 'reference_date'`, `ValueError: no settles to build a continuous series`). HO and RB work (EIA only). Cause: for a root outside the EIA lists `eia_ret` stays an empty float Series, and `splice` in `alpha_research/quant_data/futures/returns.py` compares its empty index with the first CME date. `alpha_research/quant_data/research.py` calls it for every root with no guard; the existing tests cover only HO and CL. So the futures screen path cannot load returns for most of the chain. An empty EIA head in `splice` plus a test on a non-EIA root is the fix; it goes to a temp after a blast-radius check (shared code). Logged as a known issue on `databento/futures_chain/cme/1d` (FUT-KI-5).
   - **Two definitions of a root's first leg** (the card's front contract against the platform's held contract) agree on 39% to 89% of sessions. A future spec must say which one it trades.
5. `lead power` has no table below 12 names or above 7 trials; several readings here are upper readings for that reason.

## Next

- Nothing is queued in this theme. `theme.yaml` is `closed`, outcome `closed`.
- The owner may reopen it if futures data from a verified live source, or the paid non-US roots, arrive: IDEA-067's EDA plan is committed and can run as written (`knowledge/studies/2026-12-02_eda_cross_asset_carry/eda_plan.md`).
- A separate, small work item for the `futures_returns` error on non-EIA roots is proposed to the lead (not started here).
- **2026-12-23 (lead):** IDEA-065 stays closed, now on economic grounds and not on breadth alone: the links of the curve hold,
  but no table shows who is forced to hold the strained side, and silver and copper cannot be scored. It reopens when
  positions show that holder.
