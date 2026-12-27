---
name: spec-check
description: >
  Pre-trial check of one screen spec by a second agent with a fresh context ("Check A" of UP-15,
  decision DX29). Reads only files — the `signal.yaml` or `condition.yaml`, the signal function it
  names and the IDEAS card — works through a fixed seven-item checklist (look-ahead, honest n_trials,
  test matches the thesis, the economic case, live-source status of each input,
  spec committed and pushed, the card's EDA done first — DX42) and writes `precheck.json` beside the spec with `clear` or `hold`. A
  recorded `signals screen` / `signals condition` refuses to run without a `clear` for the spec's
  current hash. Use whenever a spec is about to be screened, or the user says "pre-check <spec>",
  "spec-check <spec>", "check this spec before the trial". Authority is hold, never rewrite: it never
  edits a spec, card or code, never runs a screen, condition test or review, never changes a verdict.
---

# /spec-check — a second pair of eyes before a trial is spent

Every recorded screen is a counted trial (≤ 3 a week, DX23). The author wrote the card, the spec and
the code, so the author is the worst person to catch their own slip. This check is run by a **fresh
agent that sees only the files**, never the author's reasoning. Its single output is
`precheck.json` beside the spec. Design: `docs/plans/2026-11-10_research_hub_uplift_plan.md` §8.6.

## 0. How it is invoked (for the author)

Commit and push the spec first, then start a **fresh** subagent (Agent tool, a general-purpose
agent — not a fork, which would inherit your reasoning) with file paths only, for example:

> Run the spec-check skill (`.claude/skills/spec-check/SKILL.md`).
> Spec: `alpha_research/research/signals/<signal_id>/signal.yaml`.
> Signal function: `alpha_research/signals/library/<module>.py:<function>`.
> Card: `IDEA-0NN` in `knowledge/reports/IDEAS.md`.
> Checker session id: `<a fresh id, e.g. spec-check-<uuid>>`.

Do not paste results, arguments or "it's fine because…" into the prompt. On `hold`, the trial is not
spent: fix the spec as a **new** spec (new hash; the discarded variant counts in `n_trials`), commit,
push and ask for a new check. Commit `precheck.json` with the run.

## 1. Rules for the checker

- **Hold, never rewrite.** Do not edit the spec, the card, the signal code, tests or config. Do not
  run `signals screen`, `signals condition` (not even `--no-ledger`), `review run` or
  `research_pack rerun`; do not open `data/signal_runs/` for this spec. The only file you write is
  `precheck.json`, through the CLI in §3 (plus a findings file in your scratchpad).
- Read-only commands are fine: `git log/show/status/branch -r`, `python -m alpha_research.signals
  list`, `python -m alpha_research.signals ledger --family <f>`, `python -m alpha_research.ideas
  show IDEA-0NN`, and the unit test `pytest tests/unit/test_signals_truncation.py -k <name>` (a code
  test, not a trial).
- Judge what is written, not what the author probably meant. Missing is a finding.
- `factory_config.yaml` is read-only and owner-only; never suggest changing a gate.

## 2. The checklist — answer every item

Each item gets at least one finding `{item, result, detail}` with `result` one of `ok`, `note`
(worth the owner's eye, does not stop the trial) or `hold` (stops it). `detail` says what you checked
and what you found, with file:line where it helps.

1. **`look_ahead`** — read the signal function and every feature it calls.
   - Inputs come through the bundle (availability-dated, truncated at the research clock). Every FRED
     id in `inputs` has a publication-lag entry in `alpha_research/quant_data/pit.py`; no input is
     loaded around the bundle (direct lake / API reads).
   - Nothing uses the future: no `shift(-k)`, centred windows, `bfill` across dates, full-sample
     means / z-scores / quantiles / fits, or labels that peek at forward returns.
   - Nothing is **pre-shifted**: the score at *t* is returned unshifted (the evaluator trades at the
     t+1 open). A trailing `.shift(1)` "to be safe" is a hold.
   - The truncation-invariance test covers the function: a registered `@signal` is covered
     automatically by `tests/unit/test_signals_truncation.py` (check it is listed by
     `signals list` and its `example_params` exercise the params the spec uses; run the test for it);
     a `module:function` path not registered is a hold unless a test covers it.
   - Conditions: the gate is row-wise (row *t* uses rows ≤ *t*) and the conditioner's inputs obey the
     same rules.
2. **`n_trials`** — the declared floor is honest.
   - The header names the variants considered and the arithmetic (e.g. `2 × 2 × 2 = 8`); the declared
     `n_trials` is at least that product.
   - Specs of the same idea, and forks (`derived_from`, `ideas fork`), already in the ledger
     (`signals ledger --family <family>`) are counted or explicitly excluded with a reason; a fork
     stays in the parent's family.
   - Hold when the arithmetic is missing, the product exceeds `n_trials`, or earlier specs of the
     idea are silently left out.
3. **`thesis_match`** — the test asks the thesis's question.
   - Horizon: `primary_horizon` matches the clock the thesis / card gives the mechanism.
   - Scope: a claim about *which* market wins is `cross_sectional`; a claim about *when* to hold is
     `time_series`. A mismatch is a hold.
   - Universe: the markets the thesis names, tradable under the version the spec declares
     (`universe_rules`, the config's current one for a new spec: the core pool, and the products
     and futures roots in `config/universe/signed_off_products.yaml` that the spec names; G184). A
     leveraged or inverse product declares its `friction`; `in_price` is right only when the returns
     come from the product's own prices, otherwise hold. See also the card's *tradable via*.
   - Baseline: name the `quick_screen.must_beat_baselines` the spec must beat and say whether the
     score could beat them by drift alone (VERDICT-014 in `knowledge/brain/VERDICTS.md`); a
     time-series score on long-only ETFs with no drift control is a `note`. (Since rule set 2 a
     time-series spec is judged on its spanning α against the baseline books together, t > 1.645:
     that is the screen's drift control. Say which rule set the spec declares.)
   - Switch (rule set 4, owner decisions DX195 and DX212): four questions the code cannot answer.
     (1) `switch:` declared: is `ungated` really the same method without the switch, on the same
     universe? (2) Does the declared switch exist, or was it declared to change how the baselines are
     judged? (3) None declared: is a time-series score an older score times a state? (4) Is the switch on
     in one stretch only, or off for good from some day on, so that its empty days look like a warm-up or
     an input that ends? A wrong or missing declaration is a hold. A day on which every fund honestly
     scores zero is not a switch: hold, and name it as a case for the owner.
   - One-sign check: a higher score must mean what the thesis predicts (higher forward return for
     signals; a positive primary delta for gates). Check `params` such as `sign`, the order of a
     difference, and the gate's `direction`. A sign that contradicts the thesis is a hold.
4. **`economic_case`** — does the idea make economic sense? (Owner decision DX165, 2026-12-21. It
   replaces the written prior with a power estimate: no pass chance is asked for, computed or
   judged, and `lead prior` / `lead power` refuse.)
   - **Specific enough to be wrong.** The `thesis:` block (DX16) says who pays or who bears the
     risk, why that lasts, and when it fails. "The market is inefficient", or a story that any
     result would fit, is a hold.
   - **The chain is written.** who → pressure → trace → returns, on the card or in the EDA plan,
     each link something the data could contradict. A missing link is a hold.
   - **One line, in these words:** `Economically supported: yes` or `Economically supported: no`,
     followed by the reason: would an informed sceptic, who knows the literature and has seen no
     result of ours, say someone has a reason to keep paying for this? `no` is a hold. The CLI
     refuses a finding without this line or without a reason after it, and a `no` that is not a hold.
   - Judge the reasoning, not the size. A missing paper is not a hold, and neither is a small
     expected effect. If trading costs plainly exceed what the named payer could pay, that is an
     economic argument: say it.
5. **`live_sources`** — the status of each input today.
   - For each dataset the inputs resolve to, read `docs/data/DATA_TRACKER.md`: last ingest, last
     verification, sign-off, open issues. Say `live` (still ingested on its cadence), `frozen`
     (history stops at a date, e.g. a cancelled vendor plan) or `provisional` (awaiting sign-off).
   - List every input that is frozen or provisional (`note`: a frozen input can be screened, but a
     strategy built on it cannot reach paper, UP-13). An input never ingested or verified is a hold.
6. **`committed`** — the spec is the pre-registration record.
   - `git status --porcelain <spec>` is empty; `git log -1 -- <spec>` gives its commit;
     `git branch -r --contains <commit>` shows a remote branch (pushed). For a condition, the base
     `signal.yaml` too. The signal function's file is committed and unmodified.
   - Not committed, modified, or not pushed is a hold (the CLI refuses a `clear` in that case anyway).
   - Rule set (`signal.yaml` only; a `condition.yaml` has none): `gate_rules` equals
     `gate_rules.screen.current` in `factory_config.yaml` (4 since the G300 PR, owner decisions DX195 and
     DX212; 3 from DX95's config PR; 2 from DX51, 2026-12-01). A missing field means rule set 1. Any other value than the current set is a
     hold: the recorded screen would refuse the spec, and the fix (`gate_rules: 4`) changes its
     hash, so it needs a new check.

7. **`eda`** — the card's EDA came first (DX42, UP-21; design `docs/plans/2026-11-19_eda_step_design.md`).
   - Run `python -m knowledge.shared.eda check IDEA-0NN --spec <spec>` (read-only: it reads the
     card, the EDA folder, git history and the ledger). Copy each `hold` line as a `hold` finding;
     "not required" (cards before IDEA-063, method cards) is one `ok` finding.
   - Then judge what the script cannot: read `eda.md`. A refuted chain link (who / pressure / trace
     / returns) that the spec ignores is a `hold`; a spec choice (horizon, scope, universe) that
     contradicts the EDA's §5 without a reason is a `hold`. Every P7 look the EDA spent counts in `n_trials` (the script checks
     the arithmetic; item 2 checks the family).
   - Two windows (owner decision DX52): the descriptive panels read to the exploratory cutoff
     2025-09-30; a P7 look reads the training period only, to 2021-12-31. The script holds a
     ledger look whose clock is later or missing. A predictive statistic in `eda.md` that pairs
     the signal with returns after 2021-12-31 and is not a ledger look is a `hold` too: it is an
     uncounted look at the data the screen is judged on.
   - Post-hoc analyses in `eda.md` are not evidence for the mechanism: a spec that leans on one is
     a `note`.

## 3. Write the result

Write the findings as a JSON list in your scratchpad, then let the CLI compute the hash, sha256 and
commit (never type them yourself):

```bash
python -m alpha_research.signals precheck write <spec> --findings <scratch>/findings.json \
    --checker-session <your session id>
python -m alpha_research.signals precheck show <spec>     # CLEAR / NOT CLEAR for the spec as it is now
```

The status is `hold` if any finding holds, otherwise `clear`. `precheck.json` holds the spec hash,
the spec file's sha256, `n_trials`, the commit, whether it is pushed, your session id, the time and
the findings. A recorded screen then checks that the hash, `n_trials` and file bytes still match: any
later edit to the spec needs a new check.

## 4. Report back

Reply in a few lines: `clear` or `hold`, the spec hash (12 chars), each `hold` with its reason, and
the `note`s the owner should see. No suggested rewrites beyond naming what is wrong.

Out of scope here: the audit of a PASS before adversarial review ("Check B", `result-check`,
`postcheck.json`) is a separate, not-yet-built step of UP-15.
