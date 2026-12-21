# Python environments: the Apple-silicon env (default) and the Intel env (fallback)

Work item TOOL-7, owner decisions DX58 (2026-12-03), DX59 (2026-12-03) and DX171 (2026-12-21, "正式切到3.12"). Two
environments sit side by side. Both are called `ibkr-analytics`, each inside its own conda install. Since DX171 the
repo's default is Python 3.12; the repo half of the switch is PR G219 (rows 7 and 10 below), the machine half (rows 1,
3, 5, 6, 8) is the lead's step after it merges.

| | Default (DX171) | Fallback |
|---|---|---|
| Install | Miniforge (`~/miniforge3`), native arm64 | Anaconda (`~/opt/anaconda3`), x86_64 under Rosetta |
| Python | 3.12 | 3.10 |
| pandas / DuckDB | 3.1 / 2.0 | 2.1 / 1.4 |
| scikit-learn, XGBoost, LightGBM | all three, one OpenMP runtime | scikit-learn only |
| Packages | `infrastructure/python-env/` (conda-forge lock) and `requirements.txt` (the same versions from PyPI, CI) | `requirements-py310.txt` |

**Until the terminal switch (row 1) `conda activate` still gives the fallback**, so call the default by full path
(`~/miniforge3/envs/ibkr-analytics/bin/python`). The old env stays as the fallback and is deleted only on the owner's
word (row 12). `requirements.txt` holds the default env's pins (the ones CI installs); the fallback's old pins are in `requirements-py310.txt`, which `tests-py310.yml`, root `environment.yml` and the Dockerfiles (Python 3.11, not built by G219) install. Delete `requirements-py310.txt` with the old env.

## Build the new env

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

3. Use it by full path until the switch:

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

## OpenMP: one runtime only

scikit-learn, XGBoost and LightGBM must come from conda-forge, where they share `llvm-openmp`. A pip
wheel of any of them (or of NumPy / SciPy) brings a second runtime and the process can abort with
`OMP: Error #15`. Never `pip install` them into this env, and never set `KMP_DUPLICATE_LIB_OK`.
Homebrew's `libomp` is not used. Check after any change:

```bash
~/miniforge3/envs/ibkr-analytics/bin/python scripts/check_openmp_runtime.py
```

## Writing code that runs on both

Code must pass on both envs until the fallback is deleted. CI runs both (G217, 2026-12-21; lint moved to 3.12 by G219): every PR runs lint (3.12) and the
unit suite on 3.12 (`.github/workflows/tests.yml`); the same suite on 3.10 runs on every push to main and nightly at
02:00 SGT (`tests-py310.yml`). A red suite on main opens a GitHub issue labelled `ci-main-red`, closed by the next green
run. Both call `unit-suite.yml` (3 shards, coverage combined).

| Change in the new versions | Do this |
|---|---|
| pandas 3 removed the `"M"` offset; `"ME"` does not exist in 2.1 | `resample(pd.offsets.MonthEnd())` |
| pandas 3 `pct_change` no longer pads gaps | say what you mean: `x.ffill().pct_change(fill_method=None)` |
| pandas 3 deep-copies `attrs` and compares them in `concat` | wrap tables kept in `attrs` with `alpha_research.review.frame_attrs.shared_attrs` |
| pandas 3 `stack()` keeps NaN | `.stack().dropna()` |
| DuckDB 2 returns nanosecond UTC parquet instants tz-naive | read through `alpha_research.quant_data.duck.fetch_frame` |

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
`scripts/run_events_news.sh`, `scripts/run_earnings_watch.sh`, `scripts/run_with_env.sh`,
`scripts/start_with_flex_token.sh` and `scripts/setup_pa_scheduler.sh`. The Makefile, `scripts/research.sh` and the pre-commit local hooks
use whatever `python` the shell has.

In the jobs clone (`docs/guides/earnings_watch.md`; it runs the earnings watch, since G221 the events + news job, and since G223 the research home page server),
`scripts/jobs_checkout.sh` sets `IBKR_CONDA` to miniforge unless it is already set, so a job there starts on the new env.

## Switch checklist (owner decides; not done by merging)

Before: build the env, run the OpenMP check and the full suite in it, and let running sessions and
jobs finish. Back up every file before editing it (`cp <file> <file>.pre-switch`).

| # | Place | Switch | Check | Go back |
|---|---|---|---|---|
| 1 | `conda init` block in `~/.zshrc` and `~/.bash_profile` | `~/miniforge3/bin/conda init zsh bash` after the backups | new terminal: `conda info --base` shows Miniforge; `conda activate ibkr-analytics` then `python -c "import platform; print(platform.machine())"` prints `arm64` | restore both backups, open a new terminal |
| 2 | `bin/IBKR Analytics.app` / `.command` | nothing to edit: they run `bin/start.sh` in a Terminal shell, which follows step 1 | start it; the log shows no conda warning and the dashboard on :8050 loads | step 1 |
| 3 | launchd `com.pa-investment.events-news` (daily 08:15; since G221 it runs from the jobs checkout, like the earnings watch) | **Done by G221 as code:** the runner calls `jobs_env`, which sets Miniforge for a run in the jobs checkout, so no `IBKR_CONDA` is put in the plist. After the merge: `bash scripts/setup_earnings_watch.sh update`, then `bash "$HOME/PA Investment/Invest_strategy_jobs/scripts/setup_events_news.sh"` (it replaces the old plist, which pointed at the main checkout) | `launchctl list \| grep events-news`; the plist's runner path is in the jobs checkout; next 08:15 `logs/events_news.log` in the jobs checkout starts with `== ... commit ... in ...` and ends `== exit 0`, and `data_lake/_tracker_spool/events_news.jsonl` grows | `bash scripts/setup_events_news.sh remove`, then put the old plist back from the backup (it runs from the main checkout) |
| 4 | launchd `com.ibkr.pa_automation` (not loaded today) | only if it is ever installed: `bash scripts/setup_pa_scheduler.sh` writes the shell's conda into the plist | read the installed plist | `launchctl unload` it |
| 5 | Claude scheduled tasks and prompts that name the old interpreter: `~/.claude/scheduled-tasks/{research-lead,research-autopilot,weekly-research-review}/SKILL.md`, `~/.claude/research-lead/reviewer/PROMPT.md`, `~/.claude/pm-assistant/pm_waiting.py`; `~/.claude/settings.json` names the env | replace the Anaconda interpreter path with the Miniforge one | `grep -n "opt/anaconda3"` on those files returns nothing; run one read-only command each uses | restore the backups |
| 6 | Pre-commit hook of the main checkout (`.git/hooks/pre-commit`, `INSTALL_PYTHON`) | in the new env, in the main checkout: `pre-commit install` | the file names the Miniforge python; commit a trivial change on a branch | in the old env: `pre-commit install` |
| 7 | `.pre-commit-config.yaml`: black had `language_version: python3.9`, found in Anaconda's base | **Done by G219 (DX171):** the pin is removed and every local hook runs through `scripts/hook_python.sh` (the shell's `python3` if it has the libraries, else the `ibkr-analytics` env of the conda `scripts/conda_env.sh` finds), so hooks work before and after the terminal switch; `tests/unit/test_precommit_hooks.py` guards it | `pre-commit run black --files core/config.py` | revert the PR |
| 8 | Jupyter user kernel `~/Library/Jupyter/kernels/ibkr-analytics/kernel.json` (old interpreter; a notebook naming it runs on the old env even from the new JupyterLab) | point `argv[0]` at the new interpreter | `jupyter kernelspec list`; a cell `import sys; sys.executable` | restore the backup |
| 9 | Playwright browsers for `scripts/download_portfolio_analyst.py` | `playwright install chromium` in the new env. **A separate download: owner approval first** | the script's browser starts | nothing to undo; the old env keeps its own |
| 10 | Repo files that said 3.10 | **Done by G219 (DX171):** lint job on 3.12 (flake8 6.1.0's 67 E225/E226/E231 findings inside f-strings fixed in the code, syntax trees unchanged, no ignore); `pyrightconfig.json` `pythonVersion` 3.12; `CLAUDE.md`, `AGENTS.md`, `README.md`, the env files and this guide say 3.12 is the default; `requirements.txt` now holds the 3.12 pins (the old `infrastructure/python-env/ci-requirements.txt` moved there, one source of truth, kept equal to the lock by `test_python_env_pins`); the old pins are `requirements-py310.txt`, used by `tests-py310.yml`, root `environment.yml`, `bin/start.bat` and the Dockerfiles (Docker not built); `make install` runs in 3.12 and refuses 3.10, naming `requirements-py310.txt`. Left as it is: `tests-py310.yml` (the fallback's guard, until row 12) | CI green | revert the PR |
| 11 | IDE interpreter (`pyrightconfig.json` no longer names a venv path) | pick the interpreter in the editor | imports resolve | pick the old one |
| 12 | Old env and Anaconda | **delete only on the owner's word, later**, after some weeks on the new env and with `grep -rn anaconda3` over the places above returning nothing | | not reversible: keep until sure |

Packages the owner may use by hand that the new env does not have: see the pull request for TOOL-7.

## Rollback

At any point: restore the backups of steps 1, 5, 8; run the "go back" column of 3 and 6; unset
`IBKR_CONDA`. The old env was not modified, so nothing has to be rebuilt.

## Refreshing the lock

Re-solve into a scratch prefix, never over the working env (`~/.condarc` may name `defaults`, so the
channel is forced):

```bash
~/miniforge3/bin/mamba env create --override-channels -c conda-forge -p /path/to/scratch-env -f infrastructure/python-env/environment.yml
```

Then install `pypi-only.txt` with `--no-deps`, run `pip check`, the OpenMP check and the full suite,
and write the lock with `conda list -p <prefix> --explicit --sha256`. Update
the root `requirements.txt` (the pins CI installs; it was `ci-requirements.txt` before G219) to match; `tests/unit/test_python_env_pins.py` fails until it does.
