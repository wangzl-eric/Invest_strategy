# Plan: `lead prior` by formula (DX161). No code is changed here

*2026-12-20, researcher session rf-team-g160-bond-state (G186). The build is a goal of its own. Its PR waits for the owner's word, because this command is part of the gate before a trial.*

**Today.** `python -m alpha_research.lead prior <spec> --ic ... --ic-source ...` looks the chance up in tables of made-up markets (`docs/calibration/UP-8`, `UP-26`, `UP-29`) and refuses a typed number for any quick screen.
So since DX155 and DX161 a new prior can only be written in the way the owner has closed. Nothing new can be screened properly until this changes.

## What the new command does

```
python -m alpha_research.lead prior <spec> --effect 0.015 --unit ic --effect-source "paper, table; halved because ..."
       --se 0.0125 --se-periods 127 --se-source "IDEA-058 P7-1, real look"  --test-periods 172
       --turnover 6.5 --cost-bp 5 --book-vol 0.05      (or --gain-a-year / --cost-a-year, or --net when the effect is after costs)
       [--baseline-ic 0.024 --baseline-source "..."]
```

It prints, and writes to `prior.json`:

```
chance 25% to 30%, UPPER BOUND, at or above the 10% line: not stopped (DX161)
counted:     family-adjusted p <= 0.067 (bar z 1.93, n_trials 4, family defensive_vol) · significance after costs (z 1.645 + cost 0.12 to 0.41)
not counted: half-life · non-overlapping t · baselines · 2x cost
still needed: a clear pre-check and the lead's word
```

| rule | why |
|---|---|
| refuses without an effect source, an SE source, or a cost | A: "a number without either check is not valid" |
| the bar comes from the ledger and `n_trials`, never typed | it is the gate as it will run; it decides the side for two of the cards here |
| a range for an input not on record; a line inside the range reads "cannot say" and does not clear | IDEA-068 in this study |
| a real SE below the limit of full independence prints a warning | IDEA-058 here |
| the saved chance is the low end | the side must not rest on the kind end of a guess |
| "upper bound" is printed whenever a gate was not counted, and the gates are named | DX161 |
| a book (pool manifest, `design.yaml`) is refused for now | the algebra reads 67% for G127 where the cause of the gap is the method, not the idea |
| a book switch in crisis months uses the noncentral t (IDEA-086) | it already is a formula |

`prior.json` goes to `schema_version: 2`: `source: "formula"`, the effect, SE, cost, bar, `gates_counted`, `gates_not_counted`, `upper_bound`, chance low and high. Files of version 1 stay readable and unchanged. Writing one from a table is refused from DX161 on.

## Blast radius

| what | why it is touched |
|---|---|
| `alpha_research/lead/prior.py` (544 lines) | the writer, the model, the line. `pass_probability()` and the table readers stay importable: the finished EDAs of IDEA-058, 083 and 084 call them in their `checks.py` |
| `alpha_research/lead/__main__.py` | options of `prior`; `power` prints the formula, and the old tables only with `--old-table`, marked as made-up |
| `alpha_research/lead/deliverables.py` | the card check looks for the text `lead power ... → **0.xx**`; the spec check reads `prior.json` |
| `alpha_research/lead/plan.py` | an error text that tells the writer to run `lead power` |
| `alpha_research/lead/scoreboard.py` | reads `pass_probability` and `source`. It sums the chances of a week: an upper bound must not be added to a point estimate, so version 2 rows get their own column |
| `.claude/skills/spec-check/SKILL.md` item 4, `quick-screen/SKILL.md` | both send the reader to the tables |
| `docs/guides/strategy_pool_workflow.md`, `CLAUDE.md`, `docs/plans/2026-11-30_research_lead_design.md`, the team charter (the lead's file) | text |
| tests: `test_research_lead.py`, `test_up26_gate_rules.py`, `test_up29_rule_set_3.py`, `test_lead_deliverables.py` | the table stays tested as a code check; new tests pin IDEA-058, 075 and 105 from this study and from G177 |
| not touched | the screen, the review, every gate and `factory_config.yaml`, the ledger, recorded priors, `alpha_research/planted/` |

**What can go wrong.** (1) A looser line by accident: the test pins that a missing cost is refused and that the low end decides. (2) A wrong bar when the family moves between the prior and the run: the bar is printed with its date and the pre-check recomputes it.
(3) An SE borrowed from a kinder pool: `--se-source` is shown in the first lines and the pre-check reads it.

## To settle before the build

1. **Which standard error.** IDEA-058's real 0.0125 is below what full independence would give (0.0152). With the count of separate bets the card reads 9.5% to 11.8%, and IDEA-067, which borrows it, 7.1% instead of 26%.
   I recommend to ask for both when both exist and let the larger one decide. A goal that only takes the real look rewards a quiet stretch of history.
2. **Which significance bar.** This study uses the card's own (the family-adjusted p of the real gate). DX161 does not say. With a plain 5% two more cards land above the line (IDEA-061, 083). I recommend the card's own: it is the gate that will run.
3. **A cost that is not on record:** "cannot say" and not cleared (recommended), or a stated assumption.
4. **Books:** refused until the noise left over the benchmark is measured on real returns of a like book (second moments only).
