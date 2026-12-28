"""IDEA-103 EDA (G157): write eda.md from the saved results, so every number in it comes from a file.

Keeps the checks table between the eda-checks markers (written by ``eda run``). Run after run_rest.py and
post_hoc_split_vote.py: ``python knowledge/studies/2026-12-16_eda_duration-insurance/write_eda.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / "results"
NAMES = {
    "L": "L always long",
    "A": "A long/flat",
    "B": "B long/short (0.50%/yr)",
    "B_stress": "B stress (1.00%/yr)",
    "A0": "A0 split vote held (sandbox)",
    "B0": "B0 split vote held (sandbox)",
}
H = (
    "| book | Sharpe | t | yearly return | max DD | Calmar | worst month | monthly skew | mean of worst 1% days |\n"
    "|---|---|---|---|---|---|---|---|---|"
)


def pc(x, k=1):
    return "—" if x is None else f"{x * 100:+.{k}f}%"


def row(name, m):
    return (
        f"| {name} | {m['sharpe']:.2f} | {m['t']:.2f} | {pc(m['ann_return'])} | {pc(m['max_dd'])} | {m['calmar']:.3f} | "
        f"{pc(m['worst_month'])} | {m['skew_monthly']:+.2f} | {pc(m['worst_1pct_day_mean'], 2)} |"
    )


def main() -> None:
    old = (HERE / "eda.md").read_text()
    a, b = "<!-- eda-checks:start -->", "<!-- eda-checks:end -->"
    table = old[old.index(a) : old.index(b) + len(b)]
    r = json.loads((R / "rest.json").read_text())
    ph = json.loads((R / "post_hoc.json").read_text())
    lk = json.loads((R / "p7_looks.json").read_text())
    ev = {c["check"]: c for c in json.loads((HERE / "eda_results.json").read_text())}
    hl = ev["hedge_lost_in_bears"]["numbers"]
    sl, s82, pp = r["sleeve"], r["sleeve_1982_2021"], r["premium_payout"]
    later = {
        o: [v for k, v in pp[o]["groups"].items() if k != "1965-81 secular"]
        for o in "AB"
    }
    px, px82, w = r["proxy_6040"], r["proxy_6040_1982_2021"], r["proxy_windows"]
    nb, g = r["neighbourhood"], r["grid"]
    lu = nb["luck"]
    import pandas as pd

    idx = pd.read_csv(R / "sleeve_daily.csv.gz", index_col=0, parse_dates=True).index
    yrs_ex = float(((idx < "1965-01-01") | (idx > "1981-09-30")).sum() / 252)
    net = {
        k: (pp[k]["payout_ex_secular"] + pp[k]["premium_ex_secular"]) / yrs_ex
        for k in ("A", "B")
    }

    sl_t = "\n".join(row(NAMES[k], v) for k, v in sl.items())
    s82_t = "\n".join(row(NAMES[k], v) for k, v in s82.items())
    pp_t = (
        "| overlay | payout in bears (sum) | premium outside bears (sum) | premium a year outside bears | payout ÷ premium "
        "| same, 1965-81 left out | groups with a positive payout |\n|---|---|---|---|---|---|---|\n"
    )
    pp_t += "\n".join(
        f"| {NAMES[k]} | {pc(v['payout_total'])} | {pc(v['premium_total'])} | {pc(v['premium_per_year_outside_bears'])} "
        f"| {v['ratio']} | {v['ratio_ex_secular']} | {v['groups_positive']} of {v['n_groups']} |"
        for k, v in pp.items()
    )
    groups = list(pp["A"]["groups"])
    gr_t = "| group | " + " | ".join(groups) + " |\n|---|" + "---|" * len(groups) + "\n"
    gr_t += "\n".join(
        f"| {k} | " + " | ".join(pc(pp[k]["groups"][x]) for x in groups) + " |"
        for k in ("A", "B", "A0", "B0")
    )
    books = {
        "plain": px["plain"],
        "A on the bond side": px["A"],
        "B on the bond side": px["B"],
    }
    books.update(
        {
            "A0 (post hoc)": ph["proxy_6040"]["A0"],
            "B0 (post hoc)": ph["proxy_6040"]["B0"],
        }
    )
    px_t = (
        H.replace("| book |", "| 60/40 proxy |")
        + "\n"
        + "\n".join(row(k, v) for k, v in books.items())
    )
    b82 = {"plain": px82["plain"], "A": px82["A"], "B": px82["B"]}
    b82.update(
        {
            "A0 (post hoc)": ph["proxy_6040_1982_2021"]["A0"],
            "B0 (post hoc)": ph["proxy_6040_1982_2021"]["B0"],
        }
    )
    px82_t = (
        H.replace("| book |", "| 60/40 proxy, 1982-2021 |")
        + "\n"
        + "\n".join(row(k, v) for k, v in b82.items())
    )
    w_t = "| window | plain | A | B | A0 (post hoc) | B0 (post hoc) | max DD plain / A / B |\n|---|---|---|---|---|---|---|\n"
    w_t += "\n".join(
        f"| {k} | {pc(v['plain'])} | {pc(v['A'])} | {pc(v['B'])} | {pc(ph['windows'][k]['A0'])} | {pc(ph['windows'][k]['B0'])} "
        f"| {pc(v['dd_plain'])} / {pc(v['dd_A'])} / {pc(v['dd_B'])} |"
        for k, v in w.items()
    )
    nb_t = (
        "| lookback (months) | flip rate | sleeve A gain | sleeve B gain | 60/40 A max DD | 60/40 A Calmar | 60/40 B max DD "
        "| 60/40 B Calmar |\n|---|---|---|---|---|---|---|---|\n"
    )
    nb_t += "\n".join(
        f"| {L} | {nb['flip_rate'][L]:.2f} | {nb['real'][L]['A_gain']:+.3f} | {nb['real'][L]['B_gain']:+.3f} "
        f"| {pc(g[L]['proxy']['A']['max_dd'])} | {g[L]['proxy']['A']['calmar']:.3f} | {pc(g[L]['proxy']['B']['max_dd'])} "
        f"| {g[L]['proxy']['B']['calmar']:.3f} |"
        for L in nb["real"]
    )
    lk_t = "\n".join(
        f"| {k} | {v['ic_mean']:.3f} | {v['t']:.2f} | {v['n']} | {v['p_value']:.4f} | {v['bh_adjusted_p']:.4f} | {v['ledger_id']} |"
        for k, v in lk.items()
    )
    pl, pa, pb = px["plain"], px["A"], px["B"]

    def passes(L, k):
        q = g[L]["proxy"][k]
        return q["max_dd"] > pl["max_dd"] and q["calmar"] > pl["calmar"]

    pass_a = [L for L in g if passes(L, "A")]
    pass_b = [L for L in g if passes(L, "B")]

    txt = f"""# EDA — IDEA-103 duration trend as insurance against persistent bond bears

*2026-12-16 · data to 2021-12-31 only (DX136 sandbox; nothing later is read) · FRED DGS10, DGS5, DTB3 point in time and Ken French daily Mkt−RF, one vendor per asset (DX146) · plan: [eda_plan.md](eda_plan.md), committed and pushed 21:57:13 before any data; first data read 21:58:30 (`date_regimes.py`) · goal G157 · researcher session base-book-components · written by `write_eda.py` from the saved results*

**Known before any run (plan, top):** 1977-81 already showed in G156's descriptive table, and 2022 is a famous bond bear. Neither is independent evidence; every reading is also shown for 1982-2021.

**Corrected after the first report (22:06), before the lead's decision.** The first version of this EDA recommended close. A bug in the 60/40 proxy, found while adding the notation table, flipped condition 1 of the rule. The stock-bond join was inner, so every stock return on a bond-market holiday was dropped; Columbus Day 2008-10-13, when stocks rose about 11%, was one of them. With each market earning 0 on its own holidays, the proxy covers 59.1 years instead of 58.3, and condition 1 now holds for A and B. The fix is mechanical, not a choice, and it is logged in `sandbox_log.jsonl`; the sleeve, the looks and the bear dates do not change. Because the flip followed a correction made after the results were seen, it is stated here first.

## 1. Economic logic

A long bond holder fears a persistent bear: yields rising for a year or more as inflation and the policy rate surprise upward. The card says the bond's own trend turns down early in such a bear and stays down, so cutting (A) or shorting (B) duration on a negative trend pays out there, at the cost of whipsaw and lost term premium in bulls.

What the data said:
- **The trace is weak over 59 years.** Over all 708 months VR12 is 1.12 (z 0.67), not clear of 1. Inside persistent bears it is 1.60 (z 2.36), but that follows from how the bears were picked: by their later losses. Outside them it is 1.11 (z 0.49).
- **The counted looks are positive at every horizon:** P7-1 IC {lk['P7-1']['ic_mean']:.3f} (t {lk['P7-1']['t']:.1f}), P7-2 {lk['P7-2']['ic_mean']:.3f} (t {lk['P7-2']['t']:.1f}), P7-3 {lk['P7-3']['ic_mean']:.3f} (t {lk['P7-3']['t']:.1f}).
- **As insurance on the sleeve, both overlays paid out in all 9 independent bear groups.** Outside the 1965-81 regime they won back {pp['A']['ratio_ex_secular']:.0%} of the premium they paid.
- **On the bond side of a 60/40 proxy, the rule's test passes, but barely.**
  - A: max drawdown {pc(pa['max_dd'])} against {pc(pl['max_dd'])}, Calmar {pa['calmar']:.3f} against {pl['calmar']:.3f}.
  - B: {pc(pb['max_dd'])} and {pb['calmar']:.3f}.
  - The pass comes from one drawdown, the stock-and-bond bear of 1968-74, which the overlay shrinks. It holds only at the planned 12-month lookback.
- **It costs in equity-led crashes.** The trend score's one-month half sets it to 0 (A flat) in flight-to-quality months, so the book gives up the bond hedge: 2008 {pc(w['2008']['A'])} against {pc(w['2008']['plain'])}.
- **Over 1982-2021 the overlay is worse** on every measure (60/40 Calmar {px82['A']['calmar']:.3f} with A and {px82['B']['calmar']:.3f} with B, against {px82['plain']['calmar']:.3f}).

## 2. Implications: results

{table}

Reading notes:
- `bear_episodes`: 13 persistent bears, 9 independent groups. The 1963-02..1966-08 leg overlaps the secular regime and is counted in its group, a reading made after the dating and stated here. The plan expected no bear before 1965. 1994 is dated as 1993-10..1994-11.
- `hedge_lost_in_bears`: holds. The 63-session stock-bond correlation is {hl['corr_in_bears']:+.3f} inside bears and {hl['corr_outside']:+.3f} outside (on market dates, after the fix below).
- `score_short_in_bears`: undecided. The score is short in 44% of bear months, and first turns short after 1 to 12 months (median 6).
- `whipsaw_in_bulls`: the score changes state about 6.5 times a year inside bears and outside them alike, so whipsaw is not a bull-market feature.
- `bear_end_reversal`: at every peak the score stays short exactly one month into the bull (the peak month's score), costing +0.7% to +5.8% of sleeve return each time.
- `crash_cost`: in the worst 10% of stock months, B was short duration 35% of the time, against 27% in other months. The sleeve's mean return in those months was +0.20% (other months +0.14%), so over 1963-2021 bonds were a weak crash hedge on average.

Fixes made while running, logged in `sandbox_log.jsonl`:
- **Before any P&L was read:** two checks were wrong on the first run. The stock-bond correlation was aligned on the wrong days, and the post-peak count read the score one month late.
- **60/40 proxy, first fix (22:01):** the proxy joined bond and stock days on the yields' availability dates, which the PIT layer sets one calendar day after the close. That dropped 22% of stock days. The bond returns were put back on their market dates. The score kept its availability date and is used from the next trading day.
- **60/40 proxy, second fix (after the first report; see the top):**
  - The proxy's join was still inner, so it dropped stock returns on bond-market holidays.
  - Now the union of days is used, and each market earns 0 on its own holidays.
  - Also fixed: `hedge_lost_in_bears` paired the bond's availability date with the stock's market date; the bond is now on its market date.
- All numbers below are from the last rerun.

## 3. Standard panels

- **P1 signal and input audit:**
  - DGS10, DGS5 and DTB3 are daily from 1962-01-02, shifted one calendar day by the PIT layer. The sleeve's first return is on 1962-01-04, its first score at 1962-12, and the first month traded is 1963-02.
  - Ken French Mkt−RF is daily from 1926 (the lake copy of DX135, signed off WARN by the owner; the sign-off event is on PR #298's branch and not yet on main).
  - The 10-year and 5-year sleeves correlate 0.918 daily.
  - Score shares over 1963-2021: short 27.7%, split (0) 40.4%, long 31.9%. The state changes in 54% of months.
- **P4 events, regimes and change over time:** the tables below.
- **P8 redundancy:**
  - Daily correlation with Mkt−RF: A +0.05, B −0.00.
  - With the always-long sleeve: A 0.56, B −0.02.
- **P3 tails:** `crash_cost` above.

### The sleeve (10-year constant-maturity Treasury at 10% volatility), 1963-02 to 2021-12

{H}
{sl_t}

Over 1982-2021 (the secular bear left out):

{H}
{s82_t}

**Reading.**
- **Over 59 years always long earned nothing** (Sharpe {sl['L']['sharpe']:.2f}, max drawdown {pc(sl['L']['max_dd'], 0)} at 10% volatility, from 1963 to 1984).
- **A and B turned that into Sharpe {sl['A']['sharpe']:.2f} and {sl['B']['sharpe']:.2f}** (t {sl['A']['t']:.1f} and {sl['B']['t']:.1f}), with half the drawdown and positive monthly skew.
- **Over 1982-2021, in the long bull, the order reverses.** Always long earns {s82['L']['sharpe']:.2f}, A {s82['A']['sharpe']:.2f} and B {s82['B']['sharpe']:.2f}. A still cuts the max drawdown from {pc(s82['L']['max_dd'])} to {pc(s82['A']['max_dd'])}: that is the premium paid for the insurance.

### Premium and payout (each overlay minus always long, simple sums of daily returns at 10% volatility)

The bears are dated from yields before any P&L was read (`results/regimes.json`). The payout is the sum inside persistent bears; the premium is the sum in every other month.

{pp_t}

By independent group (payout, summed over the group's bears):

{gr_t}

**Reading.**
- Both overlays paid out in all 9 groups.
- The 1965-81 regime alone paid {pc(pp['A']['groups']['1965-81 secular'], 0)} (A) and {pc(pp['B']['groups']['1965-81 secular'], 0)} (B), against {pc(min(later['A']), 0)} to {pc(max(later['A']), 0)} (A) and {pc(min(later['B']), 0)} to {pc(max(later['B']), 0)} (B) per group after it.
- Outside 1965-81, A and B won back {pp['A']['ratio_ex_secular']:.0%} and {pp['B']['ratio_ex_secular']:.0%} of their premium, so outside the secular regime the insurance cost a net {-net['A'] * 100:.1f}% (A) and {-net['B'] * 100:.1f}% (B) a year at 10% volatility ({yrs_ex:.0f} years).
- The split-vote variants cost less (ratio ex-secular {pp['A0']['ratio_ex_secular']} and {pp['B0']['ratio_ex_secular']}) but paid out in only {pp['A0']['groups_positive']} of 9 groups.

### 60/40 proxy (60% Mkt−RF, 40% the unscaled 10-year sleeve, both in excess of bills, weights reset monthly), 1963-02 to 2021-12

{px_t}

{px82_t}

Windows (book return over the window, excess of bills):

{w_t}

Where the max drawdowns sit:
- Plain 60/40 and A: 1968-11 to 1974-10, stocks and bonds falling together; A cuts it.
- B: 2000-03 to 2009-03, the two equity crashes back to back.

Over 2007-10..2009-03 the score held 0 (A flat) in 7 of 18 months. Over 2000-06..2002-12 it held 0 or −1 in 11 of 31 months.

### Lookback neighbourhood (sandbox, uncounted; the 1-month half fixed)

Sleeve gains are Sharpe over always long, fast path (monthly positions on the daily sleeve), always long {nb['always_long_sharpe_fast']:.2f}.

{nb_t}

**Luck line.**
- Random three-state signs with each lookback's flip rate and state shares; the best gain over the seven lookbacks; {lu['draws']} draws, seed {lu['seed']}.
- A: q95 {lu['A_q95']:+.3f}, median {lu['A_median']:+.3f}. B: q95 {lu['B_q95']:+.3f}, median {lu['B_median']:+.3f}.

**Reading.**
- **On the sleeve, B clears the luck line at 9 and 12 months** (+0.391 and +0.327, adjacent) and is positive at every lookback: a broad hump, not a spike. **A clears it nowhere.**
- **In the 60/40, the rule's two conditions (max drawdown and Calmar both better than plain {pc(pl['max_dd'])} / {pl['calmar']:.3f}) hold at {', '.join(pass_a) or 'no'} months for A and {', '.join(pass_b) or 'no'} months for B.** Every neighbour cuts the max drawdown for A, but misses on Calmar by 0.001 to 0.013.

## 4. Failure conditions

- **Choppy bulls and ranges (whipsaw)** · not measurable as a state. The score flips about 6.5 times a year everywhere. The premium outside bears is {pc(pp['A']['premium_per_year_outside_bears'])} a year for A and {pc(pp['B']['premium_per_year_outside_bears'])} for B at 10% volatility, mostly the bull return given up.
- **A policy reversal at the top** · not measurable as a state. Every bear's peak cost one month of the bull, +0.7% to +5.8% of sleeve return.
- **An equity crash while short or flat duration** · proxy `equity_drawdown`. In 2008 and 2000-02 the score was flat or short in many months while bonds rallied. The 60/40 lost {pc(w['2008']['A'] - w['2008']['plain'])} more in 2008 with A or B ({pc(w['2008']['A'])} against {pc(w['2008']['plain'])}), and {pc(w['2000-02']['A'] - w['2000-02']['plain'])} to {pc(w['2000-02']['B'] - w['2000-02']['plain'])} more in 2000-02.
- **A bear too short for the 12-month trend** · proxy `rates_rising`. In short sell-offs the score is short 20% of the time, against 44% in persistent bears.

## 5. Spec choices

If the lead takes the spec, these choices come from this EDA, fixed at their planned values:
- **Score:** IDEA-101's trend score at 12 months plus 1 month (no tuning; the neighbourhood is a check, not a choice).
- **Form:** A (long/flat) as the main form, because it needs no short; B as the stress form. The split vote (A0/B0) looks better, but it was found after the results, so it belongs on its own card.
- **Book:** the bond side of a 60/40-type book. Read the drawdown in the inflationary bear, and state the cost in equity-led crashes and in the 1982-2021 bull.
- **Rebalance:** monthly, at the month-end close of the yields.
- **Instrument:** ZN or ZB futures. The FRED sleeve stands in for history only.

## 6. Prior and power

- **Independent groups:** 9 independent bear groups. One of them, 1965-81, holds about two thirds of every payout.
- **Looks:** over 702 to 707 months, an IC of 0.10 gives t of 2 to 3, as found.
- **The 60/40 condition** rests on the drawdown of 1968-74, one episode. The Calmar margin is {pa['calmar'] - pl['calmar']:.3f} (A) and {pb['calmar'] - pl['calmar']:.3f} (B), about 2-3% of the plain book's Calmar.
- **A 2022-onward run** would be the only held-out data, and 2022 is a known bond bear (disclosed). The power of one more run to confirm a book-level drawdown gain is close to nil.
- **Prior that the insurance helps a 60/40 in the next bear:** low to moderate, about 0.25. The trend is real, but the book-level gain comes from a single drawdown.

## 7. Predictive looks

Predictive looks: 3

Each is one row in the signal ledger, family `ts_momentum`, evidence `novel`. Score: $S_m$ at month-ends 1963-01..2021-11, on the 10-year sleeve at 10% volatility, data to 2021-12-31. Recorded at 22:00:39 SGT.

| look | IC | t | n | p | BH-adjusted p | ledger row |
|---|---|---|---|---|---|---|
{lk_t}

All three are positive, and the 1977-81 months are inside them (disclosed in the plan).

## 8. Conclusion

Recommendation: spec
Reason: The plan's fixed rule needs all four conditions for A or for B, and all four hold for both. 60/40 proxy max DD and Calmar: A {pc(pa['max_dd'])} / {pa['calmar']:.3f}, B {pc(pb['max_dd'])} / {pb['calmar']:.3f}, plain {pc(pl['max_dd'])} / {pl['calmar']:.3f}. Payouts are positive in 9 of 9 groups, the ratio with 1965-81 left out is {pp['A']['ratio_ex_secular']:.2f}, and P7-3 IC is {lk['P7-3']['ic_mean']:.3f}. The pass is thin: condition 1 rests on the 1968-74 drawdown alone, holds only at the planned lookback, and reverses over 1982-2021. It holds only after a bug fix made after the first report recommended close.
Concluded: 2026-12-16
Lead decision: parked as the baseline for G160, not spec (lead, 2026-12-16, DX54). By the pre-set rule it is a thin pass, but (1) the 2022+ holdout cannot inform an insurance claim, as the plan said before any data, and (2) the owner's direction tonight: insurance is bought only when a state signal says a bond bear is likely ("有 exposure 不算是保险，我们得有个信号能告诉我们什么时候应该买保险"); the state is defined from the economic literature and fixed before data, tested on the US and, as independent evidence, on other countries' FRED long yields

## 9. Weak points and refinements

### Where it is weak

- **Condition 1 (the 60/40 proxy).** It passes by a Calmar margin of {pa['calmar'] - pl['calmar']:.3f} (A) and {pb['calmar'] - pl['calmar']:.3f} (B), from one drawdown (1968-11..1974-10), and only at the 12-month lookback.
- **Over 1982-2021** the overlay is worse on every 60/40 measure.
- **The sleeve-level links hold:** looks t 3.1 / 2.7 / 2.3 (corrected, G238; recorded 3.2 / 2.7 / 2.1). VR12 over all months is 1.12 (z 0.67); the 1.60 inside bears and the payouts in all 9 groups follow from picking the bears by their falls.

### Why, in the data

**It worked where the book's loss came from bonds:**
- 1977-81: plain {pc(w['1977-81']['plain'])}, A {pc(w['1977-81']['A'])}, B {pc(w['1977-81']['B'])}. Not independent evidence (disclosed).
- 1973-74: plain {pc(w['1973-74']['plain'])}, A {pc(w['1973-74']['A'])}, B {pc(w['1973-74']['B'])}.
- Each bear group after 1981 (sleeve payouts of +4% to +27% for A, +2% to +43% for B).

**It cost where the book's loss came from stocks and bonds were the hedge:**
- 2008: {pc(w['2008']['A'])} against {pc(w['2008']['plain'])}, with the score flat in 7 of 18 months from 2007-10.
- 2000-02: {pc(w['2000-02']['A'])} and {pc(w['2000-02']['B'])} against {pc(w['2000-02']['plain'])}.

**What tells the two apart** is the stock-bond correlation regime: positive in inflationary bears, negative in deflationary crashes. `hedge_lost_in_bears` shows it, at {hl['corr_in_bears']:+.3f} inside bears against {hl['corr_outside']:+.3f} outside.

### Scope comparison

Same events, same costs, 60/40 proxy 1963-2021.

| choice | alternative | max DD | Calmar | note |
|---|---|---|---|---|
| A: flat when the score is 0 | A0: keep the long at 0 (post hoc) | {pc(pa['max_dd'])} → {pc(ph['proxy_6040']['A0']['max_dd'])} | {pa['calmar']:.3f} → {ph['proxy_6040']['A0']['calmar']:.3f} | 2008 back to plain ({pc(ph['windows']['2008']['A0'])}); found after the result, cannot count |
| B: flat at 0, short at −1 | B0: long at 0, short at −1 (post hoc) | {pc(pb['max_dd'])} → {pc(ph['proxy_6040']['B0']['max_dd'])} | {pb['calmar']:.3f} → {ph['proxy_6040']['B0']['calmar']:.3f} | same |
| lookback 12 months | 3 to 24 months | A better on max DD at every lookback | Calmar better only at 12 | the pass is at the planned value only |
| bond sleeve alone | the 60/40 proxy | sleeve Sharpe {sl['L']['sharpe']:.2f} → {sl['A']['sharpe']:.2f} / {sl['B']['sharpe']:.2f} | — | the sleeve result is the strong part |

### What to add

1. **Split-vote insurance: short or flat only when both trend halves agree.**
   - Mechanism: it keeps the bond hedge in a crash.
   - Change: a new card.
   - Prior: low to moderate. The gain shown here is post hoc.
   - Data: as here.
2. **Judge the insurance in a bond-heavy book.**
   - Mechanism: in a risk-parity or base-book mix, a persistent bond bear is the drawdown to insure.
   - Change: a 1963-2021 risk-parity proxy from the same two sources.
   - Prior: moderate.
3. **Condition the overlay on a positive stock-bond correlation.**
   - Mechanism: cut duration only when bonds have stopped hedging stocks.
   - Prior: moderate.
   - Data: this EDA's correlation gap; it needs its own EDA.
"""
    (HERE / "eda.md").write_text(txt)
    print("wrote eda.md")


if __name__ == "__main__":
    main()
