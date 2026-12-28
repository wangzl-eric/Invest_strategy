<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G183, DX158 principle 4). -->
# Parameter sensitivity, in sample beside out of sample

**Question it answers:** did the book earn its past because of the exact numbers we typed in? A real effect earns about the same when a number moves a little (a plateau). Luck stands alone (a spike).

**Status: shown only.** No gate, no input of a verdict, no trial. Nothing in the repo reads its output (a test checks that). Whether a lit flag blocks a final run is the owner's open choice.

```bash
python -m alpha_research.review.param_read alpha_research/research/pool/<id>/manifest.yaml \
    --recorded data/backtest_runs/<run_id> --out knowledge/studies/<study>/results \
    --together trend=gate.signals.0.params.speeds,gate.signals.1.params.lookbacks
```

| step | what happens |
|---|---|
| find the numbers | every number in the manifest's `params`, nested ones too; a number written in the code is not reached (see below). Words, switches and zeros are listed under `not_moved`. Nobody picks what to leave out |
| move them | one at a time, times 0.5, 0.8, 1.2, 2. `--together` moves numbers that are one idea as one: write it in the plan before the run |
| check the book | with `--recorded`, the unmoved setting must give the recorded run's weights (0.002) or nothing is read. A declared macro series with no day in these years is accepted only when they do, and is named |
| read | whole window and its two halves; the best setting of the years so far scored on the next three; CSCV on 8 blocks of real days; both DSR formulas |
| flag | **lit:** a moved number keeps less than half the Sharpe ratio or changes sign. **not readable:** the chosen Sharpe ratio is under 0.2. **incomplete:** a setting could not run |

- **Real days only**, to 2021-12-31 (a later end is refused, DX136). Nothing is drawn at random (DX155, DX156). Each run adds a line to `sandbox_log.jsonl` beside its output.
- **Own part.** A book that is always long keeps the market's Sharpe ratio whatever its numbers do, so its flag can hardly light. Read the appraisal ratio beside it: what is left after beta to the equal-weight basket.
- **What no strategy keeps.** The tool prints the share of the Sharpe ratio that equal weights keep. At half or more, "not lit" says nothing about the signal. On the first two books: 61% and 96%. So the flag as it stands is no use as a gate for books that are always long.
- **Trend speeds.** `signals/library/trend.py` knows Carver's printed speeds only and refuses others. The tool fills the gaps in its own process while it runs (a straight line in logs). The recorded code is not edited and still refuses them.
- **Not reached: numbers written in the code.** The tool moves the manifest's numbers only, and `not_moved` does not list the others. Read the entrypoint and its signals, and name on the page what stayed still. In the first two books: the sector book's score weights (0.5, 0.3, 0.2) and its one-year inflation change; in the trend signals Carver's scalars, the cap of 20 and the slow average at four times the fast one. The three score weights were moved by hand in the independent check (G192: 0, half, double; Sharpe ratio 0.83 to 0.86 against 0.85). The others have not been moved.
- **Not caught:** choices that are not numbers (markets, sleeves, monthly or weekly), and how many ideas were tried before this one. Trial count and DSR stay.
- **Not supported:** futures books; manifests whose numbers are labels rather than settings (the maturities in `base_book_v1`) would move those too.

The review's own `sensitivity.json` (outermost numbers, 0.6 to 1.4 times, whole window) is unchanged.
First two reads: `knowledge/studies/2026-12-20_param_sensitivity/`.
