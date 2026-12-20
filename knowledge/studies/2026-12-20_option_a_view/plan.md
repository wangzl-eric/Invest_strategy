# Plan: what the formula rule (option A, DX161) reads on every card with a written prior (G186)

*2026-12-20, researcher session rf-team-g160-bond-state. Committed with [`cards.json`](cards.json) before `option_a.py` exists and before any number of this study.*

**What it is.** The owner chose option A at about 21:23 SGT (DX161, relayed by the lead): the chance read against the 10% line comes from a formula. This study applies it once to every card with a written
prior, so that the owner can see what the rule does. It reopens no card, runs no trial and recommends no reopening. The lead decides per card.

**What is read.** Committed files and the trial ledger's p-values. No price, no return, no look is run. Nothing reserved (RES-001 to 004) is read. No simulation and no resampling.

**What I already knew (not blind).** The old numbers; IDEA-075's 39% and 0.1%, IDEA-105's 9.7% (G177); IDEA-058's "about 0.33 / 0.40 before costs", written in its own EDA; G127's 12.3%. While collecting inputs I did rough sums
in my head for most cards, so I know which ones are close to the line. The rules below are the general ones I would defend without those sums. Where a side depends on a choice, the page shows both readings.

## 1. Cards

The 13 cards of inventory.md section C; the two priors above the line whose trial ran (IDEA-074 under rule set 3, ledger row 46; IDEA-086, row 48); G127. Every other written prior (looks closed in an EDA, hand formulas) gets one line.
IDEA-074's first spec (rule set 2) was never run and is not a row.

## 2. Formula

With $e$ the effect written on the card and $\mathrm{SE}$ the standard error of its test:

$$E = \frac{e}{\mathrm{SE}}, \qquad P = \Phi\left(E - \max(z_{sig},\; 1.645 + c)\right)$$

$z_{sig}$ is the significance bar, $1.645$ the rule sets' bar for the result after costs (`time_series_spanning_min_tstat`), $c$ the cost in units of $t$. The same data feed both checks and the cost is close to a constant, so passing both means
passing the higher bar. That is the formula for "together".

**$e$:** the central effect written on the card, with the discount it already holds. Not changed.

**SE, first that exists:**
1. the card's own real look: effect over $t$;
2. the same measure on the same pool from another card's real look;
3. the card's recorded count of separate bets: $1/\sqrt{\text{bets} \times \text{periods}}$. Marked rough.

Scaled by $\sqrt{n_{look}/n_{test}}$ when the card records the test's length; by $\sqrt{\text{bets ratio}}$ when both pools have a recorded count. Otherwise the look's own length.

**$z_{sig}$, two readings, both shown.**
- *The card's own bar (main).* The gate is a family-adjusted p of at most 0.067 (Benjamini-Hochberg, declared `n_trials`). It has an exact formula, so option A counts it. I compute the largest raw p that passes, given the family's p-values
  in the ledger when the card was stopped; the rest of `n_trials` counts as p = 1, as `ledger.bh_adjust` does.
- *A plain one-sided 5% ($z$ = 1.645).* This is how IDEA-075 was shown to the owner.

**$c$, the cost:**
- recorded break-even, or recorded gain and cost a year: $c = E \cdot \text{cost}/\text{gain}$;
- else from turnover: $c = \text{turnover} \times \text{cost a side} / \text{book volatility} \times \sqrt{\text{years}}$, where a recorded month-to-month rank correlation $\rho$ gives turnover $12\sqrt{2(1-\rho)}$ a year for a book of gross 1
  (a ranking that stays trades nothing; one redrawn each month gives 17). Book volatility is not recorded for these cards, so it is **bracketed: 3% and 10% a year** for gross 1. Both ends are shown;
- no turnover recorded: turnover from 0 to 24 a year (everything sold and bought each month), same bracket;
- cost a side: rule set 3's, 5 bp for futures, 3.47 bp for equity ETFs (measured median, IDEA-076's EDA), 4.83 bp for the 104-ETF pool. IDEA-077 and 076 also at the flat 5 bp.

**Side of the line.** Below if both ends of the bracket are under 10%; at or above if both are at 10% or more; **"cannot say"** if the line is between the ends. That card has no valid number under A, because A wants the cost counted.
Between 8% and 12% the page adds "close to the line".

**A third gate where the record allows it.** A ranking card's mean IC must beat each baseline's. On the equity ETFs the 12-1 momentum baseline has a recorded IC of 0.024. For IDEA-068, 069, 083 and 084 I also compute
$\Phi((e - 0.024)/(\sqrt{2}\,\mathrm{SE}))$, taking the two ICs as unrelated, and keep the smaller of the two chances (the chance of both is never more than the smaller).

**Not counted, named per card:** half-life, the non-overlapping t, the baselines elsewhere, drawdown, 2x and 3x cost. So every number is an upper bound.

**A cost or an effect that already settles it.** IDEA-081's written effect is a loss after costs: under 5% whatever the SE. IDEA-070: the SE of a difference between two sets of months, $0.22\sqrt{1/114 + 1/137}$.
IDEA-086: its prior is already the exact formula on a book after costs (noncentral t); recomputed.

## 3. G127

Frozen assumptions of `base_book_1970_1992`: Sharpe ratios of the papers 0.38, 0.26, 0.43 (plan.md section 5) and 0.76 for the trend after costs, times 0.75; stock-bond correlation +0.3; other correlations 0, as its made-up world had them;
risk shares 34, 26, 31 and 9%; volatilities 14.9%, 8.5% and 12.2% (0.0523/0.43) for stocks, bonds and basket; the basket's rolls cost about 1% a year; $T$ = 22 years. Algebra gives the book's Sharpe ratio and its alpha over the equal mix and
stocks. The gates with a formula, together, from a joint normal: alpha $t \ge 1.96$ and Sharpe $\ge$ 0.30 (documented) or 0.35 (novel), the length and luck lines plan.md section 4 gives for a count of 1; both imply PSR $\ge$ 0.90.
Not counted: drawdown, 2x and 3x cost. $-0.23$ for the stock-bond correlation beside it, never alone. The risk shares were measured on made-up markets: said on the page. **This number does not start the run:** G127 waits for the owner (DX154).

## 4. Output and checks

`option_a.py` writes `results/option_a.json`. A second script recomputes every row by other code (numerical integration or a direct count, not the same functions). The page `option_a.html`, in Chinese: the sentence "how many change side, each way, and which" first;
one table; what "not stopped" allows and what each card still needs; IDEA-058 worked through; what A cannot see; what must change in `lead prior` (plan only, with its blast radius); when and how each number was made.

**Changes after this commit** are listed here with their reason.

1. *After the first run (2026-12-20, 23:5x SGT): the column of old numbers.* For three cards I had typed the raw table value where the card's last word is another number. Now the last number the card records under the rules in force is used,
   and the raw one is named beside it: IDEA-067 0.075 (rule set 3; 0.175 under set 2 when it was stopped), IDEA-068 0.08, IDEA-069 0.04. No formula number depends on this column; which cards "change side" does.
2. *After the first run: IDEA-086's second reading* used the adjusted bar (0.067) for one trial. Now the plain 5% of section 2.
3. *After the first run: G127.* The algebra reads 67% where the made-up markets read 12.3%. That gap is far too large to be the gates left out, so `option_a.py` also records how the two differ on the alpha's expected t (2.63 against 0.96, the latter from the
   committed `chances.json`). No input was changed. The page says the number is not usable as it stands.
4. *After the first run: a second standard error for IDEA-058, 061 and 067.* Their real standard error comes from IDEA-058's look, and 0.0125 over 127 months is smaller than 38 independent futures ranked in four classes would give by pure chance
   ($1/\sqrt{34 \times 127}$ = 0.0152), so it may be a lucky low one. I add the same cards with the standard error counted from their separate bets (rank 3 of section 2), and at that limit of full independence (34 free ranks for IDEA-058; 25 for IDEA-067, 31 futures in six classes), as checks beside the main number. The order of section 2 is not changed.
