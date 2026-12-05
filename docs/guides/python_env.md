# Python environments: the default (Apple silicon) and the fallback (Intel)

Work item TOOL-7, owner decisions DX58 (build) and DX59 (switch), 2026-12-03. Two environments sit side
by side. Both are called `ibkr-analytics`, each inside its own conda install.

| | Default | Fallback |
|---|---|---|
| Install | Miniforge (`~/miniforge3`), native arm64 | Anaconda (`~/opt/anaconda3`), x86_64 under Rosetta |
| Python | 3.12 | 3.10 |
| pandas / DuckDB | 3.1 / 2.0 | 2.1 / 1.4 |
| scikit-learn, XGBoost, LightGBM | all three, one OpenMP runtime | scikit-learn only |
| Packages | `infrastructure/python-env/` | `requirements.txt` |

Call the default by full path, `~/miniforge3/envs/ibkr-analytics/bin/python`, from the repo root with
`PYTHONPATH=.`. Terminals, the main checkout's jobs and the notebooks move over in the steps marked
"waits" in the switch table below. The fallback is deleted only on the owner's word.

## Build the default env

1. Install Miniforge for Apple silicon (`Miniforge3-MacOSX-arm64.sh`, from the GitHub releases of
   `conda-forge/miniforge`; built and tested with release 26.9.4-2). Check the published sha256, then
   run it in batch mode. Do **not** run `conda init`; no shell file changes.

```bash
bash Miniforge3-MacOSX-arm64.sh -b -p ~/miniforge3
```

2. Create the env from the lock (conda-forge, then the PyPI-only packages). The script forces
   `--override-channels -c conda-forge`, runs `pip check` and the OpenMP check, and refuses to
   overwrite an env.

```bash
infrastructure/python-env/create_env.sh
```

3. Run the tests in it:

```bash
PYTHONPATH=. ~/miniforge3/envs/ibkr-analytics/bin/python -m pytest tests -m "not requires_ibkr and not requires_network"
```

Do not register a Jupyter kernel for it (`ipykernel install --user`): that changes which env existing
notebooks open in.

## Files in `infrastructure/python-env/`

| File | What it is |
|---|---|
| `environment.yml` | conda-forge list to re-solve from when refreshing |
| `conda-osx-arm64.lock` | exact conda-forge packages with sha256, as tested |
| `pypi-only.txt` | the packages taken from PyPI, with the reason |
| `create_env.sh` | builds the env from the two files above |
| `ci-requirements.txt` | pins of the Python 3.12 CI job (kept equal to the lock by a test) |

## OpenMP: one runtime only

scikit-learn, XGBoost and LightGBM must come from conda-forge, where they share `llvm-openmp`. A pip
wheel of any of them (or of NumPy / SciPy) brings a second runtime and the process can abort with
`OMP: Error #15`. Never `pip install` them into this env, and never set `KMP_DUPLICATE_LIB_OK`.
Homebrew's `libomp` is not used. Check after any change:

```bash
~/miniforge3/envs/ibkr-analytics/bin/python scripts/check_openmp_runtime.py
```

## Writing code that runs on both

Until the fallback is retired, code must pass on both envs (CI runs both).

| Change in the new versions | Do this |
|---|---|
| pandas 3 removed the `"M"` offset; `"ME"` does not exist in 2.1 | `resample(pd.offsets.MonthEnd())` |
| pandas 3 `pct_change` no longer pads gaps | say what you mean: `x.ffill().pct_change(fill_method=None)` |
| pandas 3 deep-copies `attrs` and compares them in `concat` | wrap tables kept in `attrs` with `alpha_research.review.frame_attrs.shared_attrs` |
| pandas 3 `stack()` keeps NaN | `.stack().dropna()` |
| DuckDB 2 returns nanosecond UTC parquet instants tz-naive | read through `alpha_research.quant_data.duck.fetch_frame` |
| flake8 on 3.12 reads inside f-string braces (E225, E226, E231) | space them like other code: `f"{'=' * 60}"` |

`tests/unit/test_pandas_compat.py` guards the first two. Dated study folders and research records
were not edited and may need these changes if re-run in the new env.

**Research packs.** `research_pack rerun` compares content hashes. In the new env, recomputed panels
differ from the recorded ones by floating-point noise and dtypes (largest absolute difference seen on
three recorded specs: 3e-10), so a rerun there reports changed stages although the numbers agree.

**Data files.** Parquet written by either env was read by the other in a round-trip test (pandas and
DuckDB writers). The repo keeps no `.duckdb` database file today; if one is ever created by DuckDB 2,
assume the old env cannot open it, and open existing files read-only from the new env.

## Which conda the launchers use

`scripts/conda_env.sh` is the one place. In order: `IBKR_CONDA` (path to a conda executable; a wrong
path is an error), `CONDA_EXE` (set by the shell's `conda init` block), `conda` on `PATH`, then the
usual install folders with Anaconda first. It is used by `bin/start.sh` (and so the `.app`),
`scripts/run_events_news.sh`, `scripts/run_with_env.sh`, `scripts/start_with_flex_token.sh` and
`scripts/setup_pa_scheduler.sh`. The Makefile and `scripts/research.sh` use whatever `python` the shell
has.

The pre-commit local hooks run through `scripts/hook_python.sh`: the shell's `python3` if it can import
the hooks' libraries (`yaml`, `pandas`), else the `ibkr-analytics` env of the conda found as above. No
hook pins an interpreter, so a commit works before and after the switch.
`.flake8` excuses one rejected strategy's script from E225 / E226: research records are not edited.

## Switch checklist (owner decision DX59)

**Order that matters.** The main checkout (`~/PA Investment/Invest_strategy`) must be on a `main` that
holds the TOOL-7 changes before steps 1, 3, 6 and 8. The owner updates it (it has uncommitted files).
Until then:

- Step 1 would break commits made there: its old hooks call bare `python3`, which after step 1 is
  Miniforge's base Python without `yaml` (tried on a copy of the old config: strategy-thesis and
  study-registry hooks fail with `ModuleNotFoundError`).
- Step 1 would also start its old dashboard code (`.app`, `bin/start.sh`) on pandas 3 without the fixes.
- Step 6 would make pre-commit build new hook environments for the old config.

Before each step: back up every file first (`cp <file> <file>.pre-switch`), run the check, and stop and
undo that step if the check fails.

| # | Place | Switch | Check | Go back | State 2026-12-03 |
|---|---|---|---|---|---|
| 1 | `conda init` block in `~/.zshrc` and `~/.bash_profile` | `~/miniforge3/bin/conda init zsh bash` after the backups | new terminal: `conda info --base` shows Miniforge; `conda activate ibkr-analytics` then `python -c "import platform; print(platform.machine())"` prints `arm64`; a commit in the main checkout passes | restore both backups, open a new terminal | waits for the main checkout |
| 2 | `bin/IBKR Analytics.app` / `.command` | nothing to edit: they run `bin/start.sh` in a Terminal shell, which follows step 1 | start it; the log shows no conda warning and the dashboard on :8050 loads | step 1 | follows step 1 |
| 3 | launchd `com.pa-investment.events-news` (daily 08:15, main checkout) | from the main checkout: `IBKR_CONDA="$HOME/miniforge3/bin/conda" bash scripts/setup_events_news.sh` | `plutil -p ~/Library/LaunchAgents/com.pa-investment.events-news.plist` shows `IBKR_CONDA`; next morning `logs/events_news.log` is clean | from the main checkout, without the variable: `bash scripts/setup_events_news.sh` | waits for the main checkout |
| 4 | launchd `com.ibkr.pa_automation` (not loaded) | only if it is ever installed: `bash scripts/setup_pa_scheduler.sh` writes the shell's conda into the plist | read the installed plist | `launchctl unload` it | nothing to do |
| 5 | Claude scheduled tasks and scripts that name the interpreter: `~/.claude/scheduled-tasks/*/SKILL.md`, `~/.claude/pm-assistant/pm_waiting.py`; the research lead's own prompts | replace the Anaconda interpreter path with the Miniforge one | `grep -n "opt/anaconda3"` on those files returns nothing; run one read-only command each uses | restore the backups | done outside the repo; see the TOOL-7 report |
| 6 | Pre-commit hook of the main checkout (`.git/hooks/pre-commit`, `INSTALL_PYTHON`; shared by all worktrees) | in the new env, in the main checkout: `pre-commit install` (the first commit then builds new hook environments, a download) | the file names the Miniforge python; commit a trivial change on a branch | in the old env: `pre-commit install` | waits for the main checkout |
| 7 | `.pre-commit-config.yaml` black `language_version` | the `python3.9` pin is removed: black runs under pre-commit's own Python | a commit that touches a `.py` file passes | revert the line | done |
| 8 | Jupyter user kernel `~/Library/Jupyter/kernels/ibkr-analytics/kernel.json` (a notebook naming it runs on that interpreter even from the new JupyterLab) | point `argv[0]` at the new interpreter | `jupyter kernelspec list`; a cell `import sys; sys.executable` | restore the backup | waits for the main checkout |
| 9 | Playwright browsers for `scripts/download_portfolio_analyst.py` | `playwright install chromium` in the new env. **A separate download: owner approval first** | the script's browser starts | nothing to undo; the old env keeps its own | not done |
| 10 | Repo files: CI, `CLAUDE.md`, `AGENTS.md`, `README.md`, `pyrightconfig.json`, `Makefile` | they name 3.12 as the default; CI lint runs on 3.12; **both** unit jobs stay and `requirements.txt` stays the fallback's pins (and the root `environment.yml`) | CI green | revert the PR | done |
| 11 | IDE interpreter (`pyrightconfig.json` names no venv path) | pick the interpreter in the editor | imports resolve | pick the old one | the owner's choice |
| 12 | Fallback env and Anaconda | **delete only on the owner's word, later**, after some weeks on the new env and with `grep -rn anaconda3` over the places above returning nothing | | not reversible: keep until sure | not done |

Until step 9, run the Portfolio Analyst download from the fallback env:

```bash
PYTHONPATH=. ~/opt/anaconda3/envs/ibkr-analytics/bin/python scripts/download_portfolio_analyst.py
```

Packages the owner may use by hand that the new env does not have: see pull request 190.

## Rollback

At any point: restore the backups of steps 1, 5, 8; run the "go back" column of 3 and 6; unset
`IBKR_CONDA`. The fallback env was not modified, so nothing has to be rebuilt.

## Refreshing the lock

Re-solve into a scratch prefix, never over the working env (`~/.condarc` may name `defaults`, so the
channel is forced):

```bash
~/miniforge3/bin/mamba env create --override-channels -c conda-forge -p /path/to/scratch-env -f infrastructure/python-env/environment.yml
```

Then install `pypi-only.txt` with `--no-deps`, run `pip check`, the OpenMP check and the full suite,
and write the lock with `conda list -p <prefix> --explicit --sha256`. Update
`ci-requirements.txt` to match; `tests/unit/test_python_env_pins.py` fails until it does.
