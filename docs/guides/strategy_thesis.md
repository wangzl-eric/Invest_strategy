# Strategy thesis: why it works, what it earns, when it fails

*2026-11-08 — owner decision DX16 (WP-2.9).*

Every strategy we test answers three questions before it is run, and every report shows the
answers first:

1. **Economic rationale (信号的经济学原理).** Why should the signal predict returns? Name the
   behaviour, constraint or risk behind it: who has to trade, who is forced, who is paid.
2. **What it earns (信号赚的是什么钱).** Exactly one of:
   - **mispricing** — someone misprices an exposure. Say which exposure is over- or
     under-priced, by whom, and why it is not arbitraged away (a mandate, a constraint, a
     behavioural bias, limits to arbitrage);
   - **risk premium** — the holder bears a specific risk. Say which risk (crash, duration,
     liquidity, inflation, funding) and who pays to shed it;
   - **both** — when the story honestly has both parts; say which part is which.
3. **When it fails (信号什么情况下会失效).** The conditions under which the edge should
   disappear or reverse. A risk premium fails when the risk is realised; a mispricing fails
   when the mispricers stop, the constraint is lifted, or arbitrage capital crowds in. Each
   condition names a measurable regime proxy, or says why none can measure it.

The answers are a pre-registered prediction. The fail test checks them against the data.

## Where the thesis lives

| Place | Form | Enforced by |
|---|---|---|
| IDEAS card (`knowledge/reports/IDEAS.md`), roles `alpha` / `conditioner` / `risk` | a `**Thesis.**` block right after the *Statement* | `scripts/check_ideas_integrity.py` (pre-commit) |
| `signal.yaml`, `condition.yaml`, pool `manifest.yaml` | a `thesis:` block | `scripts/check_strategy_thesis.py` (pre-commit); `signals screen`, `signals condition` and `review run` refuse to record a trial without one; a recorded screen also needs a `clear` pre-check (below) |
| `report.md` of every test (research pack) and the research browser | a **Thesis** section under the hypothesis | generated |
| `proposal.md` (adversarial review) | the three answers, restated, plus the fail test | `/adversarial-review` |

`method` cards (a way of doing research, never traded) carry no thesis.

The thesis is prose about the economics, not the computation. It is **outside every spec
hash**: writing or sharpening it never creates a new trial, and recorded runs keep their
fingerprints.

## The card block

```
**Thesis.**
- *Economic rationale:* Price-insensitive buyers (LDI, reserve managers, the Fed under QE) hold
  duration for reasons other than its return, so the term premium is set by the marginal
  price-sensitive investor, who must be paid to bear rate risk.
- *What it earns:* **risk premium** — the term premium for bearing rate and inflation risk;
  borrowers who want long fixed-rate funding pay it.
- *When it fails:*
  - bonds stop hedging equities, so duration loses its insurance value · proxy `stock_bond_corr_positive`
  - an inflation shock: rates rise faster than carry can absorb · proxy `rates_rising`
  - central-bank purchases pin the premium near zero · proxy `qe_expanding`
```

## The spec block

```yaml
thesis:
  rationale: >
    Price-insensitive buyers hold duration for reasons other than its return, so the term
    premium is set by the marginal price-sensitive investor, who must be paid to bear rate risk.
  earns:
    source: risk_premium          # mispricing | risk_premium | both
    detail: >
      The term premium for bearing rate and inflation risk; borrowers who want long
      fixed-rate funding pay it.
  fails_when:
    - when: Bonds stop hedging equities, so duration loses its insurance value
      proxy: stock_bond_corr_positive
    - when: An inflation shock moves rates faster than carry can absorb
      proxy: rates_rising
    - when: The Treasury changes its issuance mix towards bills
      unmeasured: no issuance-mix series in the lake yet
```

A spec copies its card's thesis and sharpens it for the specific expression. A gate states
what the gate adds to the book; a pool strategy states the thesis of the whole book.

## Regime proxies

Each proxy is a daily 1/0 series built only from data available that day: FRED by
availability date, ETF closes on the SPY calendar, cut at the research clock. The thresholds
are fixed in `alpha_research/signals/regimes.py`. You may add a proxy there; never change a
threshold after a fail test has used it.

| proxy | in the regime when |
|---|---|
| `stock_bond_corr_positive` | the 63-day SPY–IEF daily return correlation is above 0 |
| `high_vol` / `low_vol` | VIX is above 25 / below 15 |
| `vol_spike` | VIX is at least 1.5× its 21-day low |
| `equity_drawdown` / `equity_bear` | SPY is more than 10% / 20% below its 252-day high |
| `bear_rebound` | SPY's 12-month return is below 0 and its 1-month return is above +5% (momentum crashes) |
| `rates_rising` / `rates_falling` | the 10-year yield moved more than ±50bp over 63 days |
| `curve_inverted` | 10y–2y is below 0 |
| `high_inflation` | CPI is above 4% year on year |
| `qe_expanding` | the Fed balance sheet grew more than 2% over 13 weeks |
| `hiking_cycle` | Fed funds rose more than 75bp over 126 days |
| `zero_rates` | Fed funds is below 0.25% |
| `dollar_rally` | the broad dollar rose more than 5% over 126 days (2006 on) |
| `post_2021` | the date is 2021 or later (the inflation era; stock–bond correlation turned positive) |

There is no credit-spread proxy: the lake's ICE high-yield spread only goes back to 2023,
FRED's licence window.

## The fail test

```bash
python -m alpha_research.signals failtest alpha_research/research/signals/<id>/signal.yaml
python -m alpha_research.signals failtest alpha_research/research/conditions/<id>/condition.yaml
python -m alpha_research.signals failtest alpha_research/research/pool/<id>/manifest.yaml --run <run>
```

It reads the recorded run's saved stages and splits each measurable condition into "in the
regime" and "the rest". What it compares depends on the test:

- **Quick screen:** the daily primary IC, with Newey-West lag equal to the primary horizon.
- **Gate:** gated minus ungated net return, i.e. what the gate adds.
- **Formal review:** the native replay at design capital.

It also reports each book's annualized return and Sharpe in and out of the regime. Each condition gets one reading:

- **fails there:** no better than zero in the regime, and below the rest of the sample;
- **weaker there:** below the rest, but still positive;
- **holds up there:** the predicted failure does not show. Either the thesis misjudged the
  risk, or the signal earns something other than what the thesis says;
- **too few days:** fewer than 60 days in the regime;
- **(significant):** |NW t| ≥ 1.96 on the in-minus-out difference.

Every `research_pack build` runs it automatically before writing the report, so every recorded test
has one; `research_pack check` (and the pre-commit guard) fails a pack whose report or fail test was
built from an older thesis (each carries the thesis digest), and the fix is
`research_pack build <spec> --no-execute`. The command above re-runs it on demand.

The test writes `failtest.md` and `failtest.json` next to the test's report. The report links
to them, and the research browser shows them in a *Fail test* tab. It is a diagnostic: it
re-runs nothing, adds no trial and never changes a verdict. The adversarial review must
include it and read it against the thesis. Some outcomes are themselves evidence against the
idea:

- a "risk premium" that holds up in the regime where its risk is realised is suspect;
- so is a "mispricing" that only pays in one regime.

## Before a recorded trial: the pre-check (UP-15 Check A)

The thesis is checked a second time before any trial is spent, by a different agent. This agent comes on top of the
scripts and tests and never replaces them (charter P10). Decision DX29 (2026-11-11) adds a pre-trial check by a second agent with a fresh context. It sees only the
files, never the author's reasoning: the spec, the signal function it names and the IDEAS card.
The procedure is the `spec-check` skill (`.claude/skills/spec-check/SKILL.md`). The checklist is
fixed:

1. no look-ahead in the signal code;
2. an honest `n_trials`;
3. the test matches the `thesis:` block (horizon, scope, universe, baseline, sign);
4. the economic case: the thesis is specific enough to be wrong, the chain who → pressure → trace →
   returns is written, and one line says whether an informed sceptic would call it economically
   supported. `no` is a hold (DX165, 2026-12-21; it replaced the prior with a power estimate);
5. the live-source status of each input;
6. the spec committed and pushed.

The checker writes `precheck.json` beside the spec through the CLI. It holds the spec hash, the
spec file's sha256, `n_trials`, the commit, the checker session, `clear` or `hold`, and the findings:

```bash
python -m alpha_research.signals precheck write <spec> --findings findings.json --checker-session <id>
python -m alpha_research.signals precheck show <spec>    # CLEAR / NOT CLEAR for the spec as it is now
```

A recorded `signals screen` or `signals condition` refuses to run, before it touches the signal
ledger, unless a `clear` pre-check matches the spec as it is now. That means the same spec hash,
the same `n_trials` and the same file bytes, so any edit after the check (thesis and comments
included) needs a new check. `--no-ledger` dry runs need no pre-check.

On `hold` the trial is not spent. A corrected spec is a new spec: its variant counts in
`n_trials`, and it needs its own check. The checker's authority is hold, never rewrite. It never
edits a spec, re-runs a test or changes a verdict. (Check B, the audit of a PASS before adversarial
review, is not built yet.)
