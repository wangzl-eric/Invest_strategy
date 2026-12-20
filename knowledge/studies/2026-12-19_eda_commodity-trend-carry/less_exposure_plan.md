# Plan — is IDEA-105 a hedge, or only less exposure? (G178)

*Written 2026-12-20 (researcher session spare-4), committed before the first number of this analysis. Goal from the
research lead. A train-sandbox read of data G163 already read: no trial, no spec, no counted look, no simulated
return. Nothing from 2022 on. Anything added after the run is marked post hoc in `less_exposure.md`, never added here.*

## 1. Question

G163 found that trend plus carry (TC) beat long-only (LO) by 1.15% a month in the 60/40 proxy's down months. LO falls
with stocks, so anything that holds less of it wins in those months. **Does TC beat simply holding less of LO?**

## 2. Data (declared as RESERVATIONS.yaml asks, although this folder predates the rule)

| dataset | series | read from | read to | use |
|---|---|---|---|---|
| `pysystemtrade/futures_chain/pst/native` | the 19 commodity roots of `eda.md` §3, SP500, US10 | 1993-01-01 | 2011-05-31 | every return |
| `databento/futures_chain/cme/1d`, `cme_ext/1d` | the matching CME roots | 2010-06-01 | 2010-12-31 | cost units only, never a return (G163's `unit_factor`) |

RES-001 ends 1992-12-31, RES-002 in 1962, RES-003 holds currencies, RES-004 starts 2022-01: none is touched. The
engine is G163's `pst.py`, unchanged. Months: 1994-03..2011-05 (207), G163's. **Gate:** the rebuilt TC and LO must
match `results/daily.csv.gz`, and G163's rule must come out as recorded (+1.147%, p 0.006), or nothing is reported.

## 3. Already known, so not evidence

From G163: TC earns +0.86% a month over all months, LO +0.71%; correlation with the 60/40 is −0.13 for TC and +0.22
for LO; in the proxy's 21 worst months TC made +1.44% and LO −1.12%. Two things follow before any new number:

- **TC's beta to the 60/40 is negative, LO's is positive.** Holding less of LO can bring the beta down to zero (all
  bills), not below. Matching TC's beta takes a *short* LO of roughly half its size. Both versions are run.
- **A win in the mean is likely**, because TC's average return is known to be positive. The open questions are the
  shape, the placebo and the book.

## 4. Definitions

Monthly returns over bills (futures, so each sleeve's cash earns the same bill rate and cancels). $M$ is the 60/40
proxy, "down" is $M < 0$, as in G163. LO-less is LO at a constant size $s$, the rest in bills:

$$L_m(s) = s\,G_m - |s|\,C_m$$

with $G$ LO's gross return and $C$ its cost, so a short also pays costs.

| version | size $s$ | why |
|---|---|---|
| **A, beta-matched** | TC's beta to $M$ over LO's, all months | same linear exposure; may be negative |
| **B, bills** | 0 | the limit of "holding less" |
| C, gross-matched | average gross notional of TC over LO's (scaled arms, daily) | the lead's second version; may exceed 1 |
| D, net-matched | average net notional of TC over LO's | the plain sense of "holding less": TC's average long position |
| E, down-beta-matched | ratio of the two slopes on $M$ inside the down months | harder match, reported |

$T(s)$ is the mean of $TC - L(s)$ in the down months. In a window other than the full one, $s$ is estimated again inside it.

**Split of G163's number:** $\bar D_{down} = T(s) + (s-1)\bar L_{down}$. The second term is the part that is only exposure.

**Split of T:** T = (mean of $TC - L$ in all months) + (T minus that mean). The first part is "it earns more always",
the second is "it earns more when stocks and bonds fall, beyond its beta": the shape part.

**Test:** G163's bootstrap, unchanged (circular, 6-month blocks, 2,000 draws, seed 20261219, down months taken again in
each draw). For A, D and E the size is estimated again in every draw, because it is an estimate; the p-value with the
size fixed is shown beside it and does not decide.

## 5. What is run

1. Betas of TC and LO to $M$, all months and inside the down months (Newey-West, 3 lags), and TC's beta to LO.
2. For each version: T and p on the full window, without 2008, and on 1994-2005; mean in all months; Sharpe, max
   drawdown and Calmar of TC and of LO-less.
3. Base-book proxy of G163 (SP500, US10 and the commodity sleeve, then the book scaled to 10%) with TC, with LO, and
   with each LO-less: Sharpe, max drawdown, Calmar. The share of bootstrap draws in which the TC book is better on both
   max drawdown and Calmar.
4. Convexity: mean of TC, LO-less and the difference by quintile of $M$, and the curvature $c$ in

$$TC_m - L_m = a + b\,M_m + c\,\max(-M_m, 0) + e_m$$

   $c > 0$ means it pays more the deeper the fall. One-sided p from the same bootstrap.
5. Placebo on real data, 500 offsets drawn without replacement (seed 20261220), each at least 252 sessions from zero
   either way: the trend forecast of every root is moved in time by the same offset, circularly inside the root's live
   span; prices, volatility, costs and the carry forecast stay real.
   - **P-trend:** only the trend forecast is shifted (the lead's version).
   - **P-all:** trend and carry are shifted together, so no timing information is left.
   - Each placebo goes through the whole procedure, with its own beta match.
   - Reported: the share that pass G163's rule (both legs), the share that pass version A's rule, and TC's rank.
   - Neighbouring offsets give similar books, so 500 offsets are far fewer independent ones (about 30 to 40 half-years
     in 17 years). The shares are rough.
6. Known fake hedges through G163's rule: bills instead of LO (any constant size below 1 gives the same p), and a short
   of the 60/40 at TC's beta.

## 6. What each result means (fixed now)

**Conditions**

- **(a) beats less exposure:** T > 0 with p ≤ 0.10 on the full window and without 2008, against version A and against version B.
- **(b) not luck of the recipe:** TC's T against A is in the top 10% of the P-trend placebos, and of the P-all placebos.
- **(c) helps the book:** the book with TC has a shallower max drawdown and a higher Calmar than the book with version A and
  than the book with version B.
- **(d) protective shape:** the shape part is positive with p ≤ 0.10, or $c$ is positive with p ≤ 0.10 and the worst
  quintile's mean of $TC - L$ is above the second quintile's. Both against version A.

**Verdicts, in this order**

| verdict | when |
|---|---|
| **A hedge beyond less exposure** | (a), (b), (c) and (d) |
| **Better than holding less, but as a source of return, not as a hedge** | (a), (b) and (c), not (d) |
| **Only less exposure** | T against A is ≤ 0, or the top of its 90% interval is below +0.5% a month (G163's planning size) |
| **Cannot tell** | anything else; the failed condition is named |

The second row is my addition to the lead's three: G176 showed a gain can come from a higher mean alone, and that is
worth something different from protection. The three windows of (a) and the five versions are not separate chances: only
A and B decide.

**What this cannot do.** The same 207 months picked the idea, so a good result confirms nothing. It can only rule the
"less exposure" reading in or out. The betas are estimated on the whole window, which a trader could not have known.
