# Findings log — crude curve sign and the next month's rolled return

## 2026-11-18 — the one run of `replicate.py` (research autopilot run 19 pm)

The design and written prior in [README.md](README.md) were committed and pushed (commit `8bd9293`,
branch `claude/rf-auto-20261118-pm`) before the script was run. It was run once; nothing was changed
after the numbers were seen. Sample: 470 month pairs, state at the end of 1985-01 … 2024-02, return
over the following month. Excess returns, gross of costs.

### The eight pre-declared variants

| State | Outcome | Backwardated mean | Contango mean | Difference / slope | NW $t$ |
|---|---|---:|---:|---:|---:|
| front pair, sign | rolled return | +2.15% | −0.32% | **+2.46% a month** | **3.15** |
| front pair, continuous | rolled return | | | $\beta = 0.13$ | 0.36 |
| front pair, sign | spot proxy | +0.16% | +0.32% | −0.16% | −0.19 |
| front pair, continuous | spot proxy | | | $\beta = -0.83$ | −2.70 |
| $C_1$ vs $C_4$, sign | rolled return | +2.02% | −0.54% | **+2.56% a month** | **2.75** |
| $C_1$ vs $C_4$, continuous | rolled return | | | $\beta = 0.02$ | 0.10 |
| $C_1$ vs $C_4$, sign | spot proxy | +0.34% | +0.13% | +0.22% | 0.23 |
| $C_1$ vs $C_4$, continuous | spot proxy | | | $\beta = -0.38$ | −2.79 |

Share of month-ends backwardated: 47% (front pair), 54% ($C_1$ vs $C_4$); 66 and 54 sign changes.

### For reading only (not tests)

- **Sub-periods, rolled return, sign:** front pair +2.98% a month ($t$ 2.98, 1985–2009, 300 months)
  and +1.13% ($t$ 0.83, 2010–2024, 170 months); $C_1$ vs $C_4$ +3.20% ($t$ 2.47) and +1.18% ($t$ 0.84).
- **The gate, in sample, gross:** hold rolled crude only after a backwardated month-end, otherwise
  hold nothing (zero excess return): Sharpe 0.54 (front) / 0.59 ($C_1$ vs $C_4$) against 0.29 for
  always holding; annual vol 22–23% against 36%; annual excess return 12.2% / 13.2% against 10.2%.
  This uses the same sample that produced the table above and no costs; it is not an estimate of
  what a book would earn.
- **Roll-day check:** on the 172 detected roll days with a curve wider than 1.5%, 62% look rolled
  (today's contract 1 is closer to yesterday's contract 2 than to yesterday's contract 1), against 45%
  and 29% on the days before and after. Some roll days may be one session off; a one-day slip puts
  the spread into one day's return and takes it out the next, both inside the same calendar month,
  so the monthly returns are not affected.

### What it says

1. **The sign separates; the size does not.** Both sign tests clear $t = 2.7$ (about the Bonferroni
   bar for eight variants), above the prior's central $t$ of 1.1 and above the "stronger than the
   literature" mark of 2% a month. The continuous slope predicts nothing ($t$ 0.1–0.4).
2. **The gap is the roll, not the price.** The spot proxy does not differ by state ($t$ −0.2 / 0.2),
   so the 2.5% a month is about the roll yield that the backwardated curve shows in advance, and the
   price does not move to take it back on average. This is the link of the IDEA-060 chain that says
   the holder is paid in backwardation and pays in contango.
3. **Deep backwardation is followed by falling prices.** The spot proxy falls after steeper
   backwardation ($t$ −2.7 / −2.8): the scarcity that makes the curve steep tends to end, which
   offsets the larger roll and is why the continuous slope fails. This is the card's first failure
   condition (scarcity ends in a glut) seen in the data.
4. **The effect is smaller in the ETF era.** 2010–2024 shows about 1.1% a month at $t$ 0.8; at that
   sample's standard error (about 1.4%) the full-sample effect would have given $t \approx 1.8$, so
   the later period is weaker than the full sample but does not reject it.

### Consequence for IDEA-060 (no trial run here)

- The mechanism the card rests on is present in 40 years of crude: the curve sign separates the
  months in which a rolled long position is paid from those in which it pays.
- This sample is now **seen**. Any later spec on crude 1985–2024 is not independent evidence, and the
  eight variants above count in its `n_trials`.
- Untouched evidence that could test the same chain: the EIA heating-oil and gasoline histories in
  the same dataset (not opened here), and other commodity roots once UP-6 lands. Natural gas is left
  out (its front pair is seasonal, IDEA-053 triage).
- A conditional screen of the card's ETF form (USO/GSG gated within a book) lives in the weaker
  2010–2025 period, with the energy sleeve a small share of the book; its written prior must start
  from the 2010–2024 figure, not the full-sample one.
