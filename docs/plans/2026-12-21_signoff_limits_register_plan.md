# G198: sign-off limits, enforced where a study declares its reads

*2026-12-21 · researcher session spare-1 · plan committed before any code. Lead goal G198, from G197 (PR #380).*

## The problem

A data sign-off can state a limit on use. The pysystemtrade history was signed off on 2026-12-12 with: "Use is limited to weekly and monthly returns and to the
history before our own CME data starts (2010-06); not for daily signals ...". Two studies later read it daily and 12 months past 2010-06, and nothing stopped them.
`RESERVATIONS.yaml` (G175) already stops a new study from reading a reserved window; no register holds a sign-off's own limits.

## 1. What is read, and what is already there

- `knowledge/studies/RESERVATIONS.yaml` is written by the lead only. `knowledge/shared/reservations.py` loads it (a broken entry is reported, never skipped) and
  `check_study(folder, study, reservations)` returns refusals. A study dated 2026-12-20 or later declares, per input, `series` and `read_from` (and optionally
  `read_to`; otherwise the window ends at `data_cutoff`). A cited `reservation_exception: EXC-NNN`, listed in the register for that study, excuses one overlap.
  `study_registry.validate` calls it for every study; `check_all` reads the register once. The hook `check-study-registry` runs `study_registry check` on any change under
  `knowledge/studies/`, and CI runs the same command as a unit test. EDA folders carry a `study.yaml`, so they are covered; an EDA plan has no inputs of its own.
- Sign-offs are `kind: signoff` rows of `docs/data/ledger.jsonl`, written by `alpha_research.quant_data.tracker`: `dataset`, `ts`, `status` (PASS/WARN/FAIL), a free-text
  `summary`. There is no structured limit field; a limit exists only as words in a summary. 111 sign-off rows exist for 37 datasets.
- Only `verify_ken_french` enforces a limit of its own in code.

## 2. The register: `knowledge/studies/SIGNOFF_LIMITS.yaml`

One entry per dataset, written by the research lead only, filled **only** from words already recorded in a sign-off row. Each entry carries the row (`ts`, status, who),
the quoted words (`quote`, and a unit test checks that they appear verbatim in that row), and whichever of these the words state:

| field | meaning | checked against a study |
|---|---|---|
| `frequency` | the return frequencies allowed (daily, weekly, monthly ...) | the input's declared `frequency` |
| `from`, `to` | first and last usable day | the input's window: `read_from` to `read_to` (or `data_cutoff`) |
| `series_allowed`, `series_excluded` | codes that are signed off / not signed off | the input's declared `series` (`all` is refused when either exists) |
| `uses` | allowed and forbidden uses, in words | not checked; shown in a refusal |

Where a sign-off states no limit, no entry exists. I read all 111 rows. The limits they state:

| dataset | quoted words | recorded as |
|---|---|---|
| `pysystemtrade/futures_chain/pst/native` (lead, 2026-12-12, WARN) | "Use is limited to weekly and monthly returns and to the history before our own CME data starts (2010-06); not for daily signals, not as a replacement for our CME settles" | frequency weekly, monthly; to 2010-05-31; uses |
| `features/futures/flow_daily/cme/1d` (owner, 2026-12-14, WARN) | "12 roots signed off at WARN (ES NQ RTY ZN CL NG GC SI HG ZC ZS ZW); ZQ, SR3 and SDA are NOT signed off" and "Studies read it to 2021-12-31 only." | series_allowed the 12 roots; to 2021-12-31 |
| `yfinance/bars/vix_etp/1d` (owner, 2026-12-13, WARN) | "VXZ IS EXCLUDED AND NOT SIGNED OFF" for "five products: VIXY, VIXM, VXX, SVXY, UVXY" | series_allowed the five |
| `databento/futures_bars/ice/1d` (owner, 2026-12-08, WARN) | "Fit for carry from two traded-cycle contracts on the same date; not for returns against settle-based series." | uses only |
| `ken_french/factors/us/native` (owner, 2026-12-13, WARN) | "the market is taken from the 3-factor files only" | uses only |
| `cboe/futures_chain/vx/1d` (owner, 2026-12-13, WARN) | "A settle is usable from the next session." | uses only |
| `official/auctions/us_treasury/native` (owner, 2026-11-04, WARN) | "SOMA and bidder breakdown only from 2008-04-07" | uses only: it limits two field groups, not the dataset, and a study declares series, not fields |
| `fred/macro/global/native` (owner, 2026-12-19, WARN) | "NOT covered: the 8 series of G160 (DE, GB, JP) and every other series of this dataset" | series_excluded the 8 codes, read from the records (below), not from the row |

**The 8 FRED codes (lead, 2026-12-21: take them from the records).** The sign-off row names no codes. The records do:
`alpha_research/quant_data/pit.py` registers 45-day lags for exactly eight G160 series (commit 7430899d, G166: "DE/GB yields, DE/GB/JP 3-month rates and share
prices"): IRLTLT01DEM156N, IRLTLT01GBM156N, IR3TIB01DEM156N, IR3TIB01GBM156N, IR3TIB01JPM156N, SPASTT01DEM661N, SPASTT01GBM661N, SPASTT01JPM661N; G160's
`knowledge/studies/2026-12-19_sandbox_bond-state/run_abroad.py` lists the same eight plus IRLTLT01JPM156N, which the lake held before G160. G168's validation report
(`2026-12-19_eda_inflation-state-insurance/data_validation.md`) names its 15 series by country and prefix only. The entry cites `pit.py` and `run_abroad.py` as
`series_from`, and a test fails if any code is not in the quote or those files. `series: all` on FRED is refused because it would include them. G160's own study
read them before the sign-off and declares no `series`, so the check does not see that.

Read as not a limit: coverage statements ("2010-06-07 to 2026-10-26", "frozen at 2024-04-05"), named data exceptions (stale closes, vendor-degraded dates, known issues), and
"history to 2025-09-30 unaffected" (a statement about a defect, not about use). Judgement calls the lead may overturn: "Studies read it to 2021-12-31 only" is treated as a
limit because it is written in the sign-off row; "before 2010-06" is read as a last usable day of 2010-05-31, the reading G197 uses.

## 3. What a study declares and what is refused

Each input on a dataset that has an entry with a `frequency` declares `frequency: daily | weekly | monthly | ...` (one value or a list) beside the `series`, `read_from`
and `read_to` that G175 already requires (`read_to`, else `data_cutoff`). `study_registry check` refuses, in the reservations' style (the numbers, the register, who may
grant an exception):

- a frequency not in `frequency`, or none declared where `frequency` is limited;
- a window that starts before `from` or ends after `to`;
- a series outside `series_allowed`, a series in `series_excluded`, or `series: all` where either exists;
- an empty `frequency` (`[]`, `""`) counts as none declared (G201 H3);
- a new study whose `source:` text holds the slug of a limited dataset (`source: lake <slug>`): it must be declared as a `dataset` so the limit can be checked (G201 H4). Three existing
  folders name a limited slug under `source` (`2026-10-18_vix_cross_asset`, `2026-12-01_eda_idea063_tips_liquidity`, `2026-12-13_train_bench`, the VIX products); they are on the frozen list and are not asked;
- an `uses` entry is only quoted in the refusal, never judged.

An exception is an entry in the register's `exceptions:` list (`SX-NNN`, study, dataset, date, reason), given by the lead and cited by the study as
`signoff_exception: SX-NNN`. The check sees that it exists, not who approved it (the same limit as `EXC-NNN`).

Studies dated 2026-12-21 or later are checked fully, **and so is any folder that is not on the frozen list** (G201 H2): "older" is the register's `older_studies:` list, not the
date in the folder name. It holds main's 76 folders of 2026-12-21 and the five folders of open PRs (#286, #309, #367, #373) that merge later; a folder made today and named 2026-12-19
is checked as new. Older folders cannot be asked to declare after the fact, and their `study.yaml` is not edited. For them the check uses
what they already state: an input on a limited dataset passes if its `data_cutoff` is inside `to`, and for a `frequency` limit it fails unless the study is on the
**recorded waiver list** (`waivers:` in the register). I generate the list by running the check on every study on `main` and entering what it finds; for each, G197's
`signoff_reread.md` section 6 gives the judgement where it made one (beyond the limit, inside it), and where it did not the entry says `not judged` and nothing is
claimed (G201 then read the code of the two not judged and both are `inside`, section 4b). PR #309's study is waived as `beyond` on the lead's word (G201 H1). A waiver entry for a folder that is not on `main` is a warning, not an error, so that the order in which #380 and this PR merge does not matter
(IDEA-105's folder, dated 2026-12-19, is waived here ahead of #380).

## 4. What the check cannot see

- Code that opens more than the study declares. A study that declares `frequency: monthly` and reads daily passes; so does one that reads the dataset's lake file directly.
- Studies other than `study.yaml`: `signal.yaml`, `condition.yaml`, pool manifests, notebooks, shared data readers at run time (the same gap as `RESERVATIONS.yaml`).
- Whether a quoted limit is the right reading of the words: a unit test checks the quote is in the ledger row, not that the register means what it says.
- Limits written outside the ledger (a guide, a card). Only recorded sign-off rows are used.
- A new sign-off that adds a limit later: the register must be updated by the lead; nothing forces it. What exists is a **warning, never a refusal** (lead, 2026-12-21):
  `study_registry check` lists every sign-off row whose words contain "only", "not for", "limited to" or "excluded" and that no entry covers (no entry for the dataset, or
  the row is newer than the entry's), with the words around the match, for a human to read. It guesses by words, so it also lists rows that state no limit; today that is one
  row (EIA, 2026-11-16, "history only, no update path"), which this plan reads as coverage and leaves unlisted. A warning stays until an entry exists.

## 4b. The two studies the check found by itself

Both were first listed as `not-judged`. G201 read their code and text (no data) and both are `inside`; the waiver entries now say so. What each declares:

- `2026-12-16_cta_start` (G145 inventory, `pysystemtrade/futures_chain/pst/native`): declares no `series`, `read_from` or `frequency`; `data_cutoff` is 2025-09-30, after the
  last usable day 2010-05-31. Its own input note says "coverage dates and config only; no price analysed", and its verdict is a count of instruments. Nothing in the file shows a
  price read, so the cutoff is the whole reason it is listed.
- `2026-12-15_eda_best-book` (G137/G138, `features/futures/flow_daily/cme/1d`): names ES, ZN, GC, CL in the input's name only (all inside the 12 signed off); it has no `series`, `read_from` or
  `frequency` field; `data_cutoff` is 2025-09-30, after the limit 2021-12-31. The cutoff is there because the G138 holdout ran 2022-01 to 2025-09 on other inputs. Its
  `race.py` reads the futures table with `end=CLOCK` (2021-12-31) and `checks.py` says "everything ends on 2021-12-31", but a check on declarations cannot confirm that
  code; this plan did not run or read any data.

## 5. Tests and wiring

Tests (`tests/unit/test_signoff_limits.py`): every refusal above on a toy register; a pre-cutoff study with a `data_cutoff` inside the limit passes; a waiver passes a
study, a waiver for a missing folder is only a warning; an exception cited by the wrong study is refused; a broken register entry is reported; the real register loads, every
quote is found verbatim in the ledger row it cites, and the whole of `knowledge/studies/` passes `study_registry check`; the reservations tests still pass unchanged.

Wiring: the hook `check-study-registry` already runs on any change under `knowledge/studies/`, which now includes the new register, and CI runs the registry check as a unit
test. No new hook file and no new pre-commit entry. The check runs inside the existing `study_registry check`, as the lead asked ("the registry check refuses"); if the owner
prefers the new rules as a separate hook, that is a proposal, not built.

Files: `knowledge/studies/SIGNOFF_LIMITS.yaml` (new; a `series_from` key names the records a series list comes from), `knowledge/shared/signoff_limits.py` (new), `knowledge/shared/study_registry.py` (`frequency` input key,
`signoff_exception` key, the `older_studies` list handed to the check), `knowledge/shared/eda/scaffold.py` (the EDA template asks for `frequency`), `knowledge/studies/TEMPLATE.md`; no `docs/guides/` file changed; `CLAUDE.md` is **not** edited (a peer's request is not the owner's word); the tracker entry. No card, ledger row, gate or config changes.
