# EDA — IDEA-095 the best book from recorded results, and the futures table as a risk forecast

*2026-12-15 · all data to 2021-12-31 (lake only, training sandbox DX136) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
(filled by `python -m knowledge.shared.eda run <folder>`)
<!-- eda-checks:end -->

## 3. Standard panels

- **P1 signal and input audit:**
- **P4 events, regimes and change over time:**
- **P8 redundancy:**

## 4. Failure conditions

Each failure condition found, with its proxy from `alpha_research/signals/regimes.py` or why it
cannot be measured.

## 5. Spec choices

Scope, main horizon, rebalance, universe, each with the evidence behind it.

## 6. Prior and power

Expected effect, rough power, one-sign check; the spec's `# Prior:` / `# Power:` quote this.

## 7. Predictive looks

Predictive looks: 0

A look reads the training period only, to 2021-12-31 (DX52). For each look: the question, its
clock, the statistic and the ledger row.

## 8. Conclusion

Recommendation: spec | conditioner | narrow | close
Reason: which links of the chain the data supported or refuted, and why that leads here.
Concluded: YYYY-MM-DD
Lead decision: pending

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.

## 9. Failure review

<!-- Needed before `Recommendation: close` (owner, 2026-12-13): `eda check` refuses a close without
it. Steps: .claude/skills/failure-review/SKILL.md. Delete this section for another recommendation. -->

### Where it failed

<!-- The link of the chain that broke, the number, the line it was held against. Name the one that
decided the result. -->

### Why, in the data

<!-- Case by case: what happened when it failed, when it worked, and what tells the two apart. -->

### Scope comparison

<!-- A table: the same events and costs, one row per alternative to each choice the hypothesis fixed
(what is protected, which action), the chosen one included. Or replace this heading by one line:
Scope comparison: not applicable - <why no choice was fixed by assumption>. -->

### What to add

<!-- One to three refined hypotheses, ranked: mechanism, what changes, rough prior, data needed. Or
why none exists, and what data would change that. -->
