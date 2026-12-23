# G56 — Does the CME extension give cross-sectional futures research enough breadth?

*2026-12-07 · research lead · plan: [plan.md](plan.md), written and pushed before any of the new data
was read (amendments at 01:44 to 01:46 SGT, also before the data) · one run, 04:03 SGT, commit
b2ec6ce, [breadth.py](breadth.py) → [results.json](results.json) · descriptive only, **0 predictive
looks**, no trial · page: [report/index.html](report/index.html)*

> **2026-12-23 补注：** 10.49 的宽度线和 0.175 的通过概率已在 2026-12-21 作废（DX165），只算历史；独立下注的个数仍然有效。

> **数据未签收.** The 29 extension roots come from two chains the owner has not signed off:
> `databento/futures_chain/cme_ext/1d` (23 roots) and `databento/futures_chain/cme_fx/1d` (the six
> currencies with serial months). Validation reports:
> `data/verification/databento/futures_chain/{cme_ext,cme_fx}/2026-12-07/report.md`, both WARN;
> details in `docs/data/history/2026-12-07_cme_extension_verification.md`.

**In one paragraph.** The extension makes the futures cross-section about half as broad again, but
not broad enough by the rule fixed before the data. On weekly returns to 2021-12-31, the 12
signed-off roots with full history hold **6.77** independent cross-sectional bets; adding the
extension (39 roots with full history) gives **10.37**. The line was the 104-ETF theme pool's
**10.49**, which reads a pass probability of 0.250 for IDEA-067's prior (IC 0.020, 9 trials). The
extension falls 0.12 short, so the read stays **0.175**, under 0.20: **no improvement** (commodities
alone: 9.46 bets, also 0.175). The new bets come from currencies, grains and livestock. The five
equity-index roots act as 1.4 bets and the six rates roots (five Treasury futures and fed funds) as
1.8, so the new rates and equity roots add little. Carry spreads out more (median cross-sectional s.d. 9.3% → 14.6% a year) and is
now mostly a within-class ranking (between-class share 54% → 28%).

**一段话.** 新数据让期货横截面的独立下注数多了约一半（6.77 → 10.37），但按事先定的线（104 只
ETF 主题池的 10.49）还差 0.12，所以 IDEA-067 先验下的通过概率读数仍是 0.175，没到 0.20：没有提升。
新增的独立性主要来自外汇、谷物和畜产品；5 个股指期货只算 1.4 个下注，6 个利率期货只算 1.8 个。

## 1. Verdict (the rule in plan.md, fixed before the data)

| Set | Roots read | Weekly cross-sectional bets | If every root were independent | Nearest studied universe (bets) | Pass probability read |
|---|---|---|---|---|---|
| (a) IDEA-065's 8 commodity roots | 8 | 4.94 | 6.93 | track_a 4.96, below the smallest | 0.175 |
| (b) signed-off chain, full history | 12 | 6.77 | 10.82 | between equity12 5.14 and theme104 10.49 | 0.175 |
| (c) all commodity roots, full history | 20 | 9.46 | 18.44 | between equity12 and theme104 | 0.175 |
| (d) all roots, full history | 39 | 10.37 | 35.80 | between equity12 and theme104 | 0.175 |

- **Cross-asset:** improvement needs (d) at 0.20 or more while (b) is under 0.20. (d) reads 0.175:
  **no improvement**. The ratio of bets (d)/(b) is **1.53**.
- **Commodities (basis momentum):** (c) against (a), 0.175 against 0.175: **no improvement**.
- The gap at the line is 0.12 bets, about 1% of 10.49. The plan did not ask how precise the 10.37
  is, and no second read was run; the rule's reading stands.
- **Read by raw names** (R4.1, reported beside it, not the decision): 44 names sit nearest theme104
  (104 names) on a log scale and would read 0.250; 15 signed-off names read 0.175 (track_a). The raw
  count counts ES, YM and NQ as three bets; the bets read does not.

## 2. Effective independent bets (R2)

For a panel of standardised returns with correlation eigenvalues $\lambda_i$,

$$N_{\text{eff}} = \frac{\left(\sum_i \lambda_i\right)^2}{\sum_i \lambda_i^2}.$$

*Intuition:* if 39 roots moved in 10 equal, unrelated groups, $N_{\text{eff}}$ would read 10; one
factor driving everything pulls it toward 1. The **cross-sectional** version first removes each
week's average across roots, which a rank IC cannot see. With 601 weeks, 39 fully independent roots
would read 35.8 (the shuffle yardstick); the real panel reads 10.37.

| Set | Roots | Weekly raw | Weekly cross-sectional | Monthly raw | Monthly cross-sectional | Mean pair correlation (weekly) |
|---|---|---|---|---|---|---|
| (a) IDEA-065's 8 | 8 | 4.67 | 4.94 | 4.64 | 4.71 | 0.25 |
| (b) signed-off, full history | 12 | 6.33 | 6.77 | 6.16 | 6.22 | 0.155 |
| (c) commodities | 20 | 7.01 | 9.46 | 6.98 | 8.58 | 0.235 |
| (d) all | 39 | 8.66 | 10.37 | 7.49 | 8.76 | 0.167 |

- Windows: weeks Wednesday to Wednesday, 2010-07-07 to 2022-01-05 (the last week holds the sessions
  of 2021-12-30 and 2021-12-31 only), 601 weeks; months 2010-07 to 2021-12, 138 months.
- **Method check:** (a) monthly raw reads **4.64** against IDEA-065's 4.67 (tolerance 0.3): pass.
- Monthly reads sit below weekly ones, as the plan expected: 138 months are too few for 39 roots
  (the monthly yardstick for 39 independent roots is 29.9, not 39).
- Late starters (first return after 2011-01-31), left out of every set as the plan says: **KE**
  (first return 2013-12-17), **SDA** (2015-11-17), **TN** (2016-01-12; FUT-KI-6), **RTY**
  (2017-07-11), **SR3** (2018-05-07). R1 found KE; the rule was fixed before the data.

**Inside each asset class** (weekly, raw):

| Class | Roots | Bets | Mean pair correlation |
|---|---|---|---|
| equity (ES NQ YM EMD NKD) | 5 | 1.37 | 0.81 |
| rates (ZN ZQ ZT ZF ZB UB) | 6 | 1.76 | 0.62 |
| energy (CL NG HO RB BZ) | 5 | 1.76 | 0.58 |
| metals (GC SI HG PL PA) | 5 | 2.19 | 0.55 |
| livestock (LE HE GF) | 3 | 1.91 | 0.46 |
| agriculture (ZC ZS ZW ZM ZL ZO ZR) | 7 | 3.26 | 0.40 |
| fx (6E 6J 6B 6A 6C 6S 6N 6M) | 8 | 3.36 | 0.39 |

*Reading:* five equity-index futures are about one bet, six rates futures under two. Breadth in
futures comes from different classes and, inside a class, from currencies and grains.

## 3. Carry dispersion (R3; month-ends to 2021-12, a description of the score, never set against returns)

Annualised carry per root in the platform's log form,
$\text{carry} = (\ln F_{\text{front}} - \ln F_{\text{next}}) \times 365 / (T_{\text{next}} - T_{\text{front}})$.

| Set | Months | Median roots with carry | Median cross-sectional s.d. | Between-class share of the variance |
|---|---|---|---|---|
| (b) signed-off, full history | 139 | 12 | 0.093 | 0.54 |
| (d) all, full history | 139 | 39 | 0.146 | 0.28 |

*Intuition:* a between-class share of 0.28 means that knowing a root's asset class explains 28% of
how far its carry sits from the month's average; the other 72% is spread inside the classes. On the
signed-off chain a carry ranking was half an asset-class bet; on the extended set it is mostly a
ranking within classes.

## 4. Coverage (R1; data to 2025-09-30)

Full table: `R1_coverage` in [results.json](results.json) and on the page. What matters:

- All 44 roots have returns; 39 start on 2010-06-08 and five are late starters (above).
- Carry is computable on 0.95 or more of sessions for most roots. Exceptions: platinum and
  palladium 0.64, silver and copper 0.81 (a second active month is often missing), Treasuries 0.61
  to 0.73 (two contracts held), equity indices 0.92 to 0.94, soybeans 0.94.
- Thin held contracts (median open interest): oats 4,479, rice 7,695, feeder cattle 18,904,
  palladium 19,914, CME Brent 22,362, Nikkei (USD) 29,046. They count as bets here; at any real size
  they would cost more to trade.
- Rolls per year follow the active months: 12 for energy and fed funds, 8 for soybean meal and oil,
  hogs and feeder cattle, 4 to 6 elsewhere, 1 for SDA.

## 5. What this means

- **The futures theme does not reopen on this data alone.** A cross-sectional futures card at the
  IDEA-067 prior still reads 0.175 by the rule. The extension does bring futures to the theme
  pool's breadth (10.37 against 10.49), so a card here is no weaker than one on the 104 ETFs.
- **What could move the read** (not run; each needs its own plan, and spending is the owner's):
  roots that are not copies of what we hold, such as softs (coffee, sugar, cocoa, cotton) and
  non-US rates and equity indices on other exchanges; a window that starts later so the five late
  starters count; or a prior above IC 0.020.
- **Unchanged by the data:** any card on these roots still needs its own EDA (DX42), and promotion
  still needs a live source for the settles (DX27).

## 6. What could make this misleading

- The studied universes' bets (4.96, 5.14, 10.49) come from the harness's correlation model with
  proxies, so they are approximate; the decision sits 0.12 bets from one of them.
- The power tables were simulated over a different number of months from this history (2010-07 to
  2021-12).
- Everything from the 29 extension roots is from chains not yet signed off.

## Added after the data

Nothing was computed after the 04:03 run. Choices made after the first data check and before any
R1-R4 number:

- The six currencies with serial months were re-pulled at depth 5 (6M 7) into `cme_fx` (FUT-KI-7),
  and `contracts.yaml` reads them from there.
- Spec fixes from the cme_ext verification: last-trade rules (Brent, feeder cattle, currencies
  with US bank holidays, peso), palladium tick 0.50, TN `data_start` 2016-01-11 (FUT-KI-6).

Interpretation in sections 1 to 5 (the per-class reading, what this means, what could move the
read) was written after the run.
