# UP-26 calibration tables

> **SIMULATED DATA.** Tool output on the UP-8 planted-signal harness, kept verbatim as evidence
> for [the calibration report](../UP-26_gate_settings_calibration.md). Not research results: never
> a trial, a ledger row or a pool entry. The studies themselves live under `data/planted_runs/`
> (git-ignored); the commands that build them are in the report's "Reproduce" section.

| File | What it holds | Built by |
|---|---|---|
| [screen_calibration_seed.md](screen_calibration_seed.md) | Screen candidates on the calibration seed: the IC t-test alone under each null, rule set 1, the accepted grid, the one-setting-at-a-time ladder, the baseline rule on its own | `gate_calibration screen --name up26_cal --with up26_cal_b10 up26_cal_b20 --rules <candidate>` |
| [prestated_family_calibration_seed.md](prestated_family_calibration_seed.md) | The candidate family of the selection criterion written beforehand, judged as written | `make_extra_tables.py family up26_cal up26_cal_b10 up26_cal_b20` |
| [each_or_joint_calibration_seed.md](each_or_joint_calibration_seed.md) | Which baseline keeps long-biased noise out under "each baseline", and the Sharpe of the baseline books | `make_extra_tables.py stops-noise up26_cal up26_cal_b10 up26_cal_b20` |
| [screen_fresh_seed_time_series.md](screen_fresh_seed_time_series.md) | The same screen tables on the fresh seed, time series (zero-mean, bias 1, bias 2), run under the candidate rules | `gate_calibration screen --name up26_confirm_ts --with up26_confirm_ts_b10 up26_confirm_ts_b20 --rules <candidate>` |
| [screen_fresh_seed_cross_sectional.md](screen_fresh_seed_cross_sectional.md) | The same on the fresh seed, cross-sectional | `gate_calibration screen --name up26_confirm_xs --rules <candidate>` |
| [each_or_joint_fresh_seed.md](each_or_joint_fresh_seed.md) | The each-or-joint check repeated on the fresh seed (zero-mean, bias 1, bias 2) | `make_extra_tables.py stops-noise up26_confirm_ts up26_confirm_ts_b10 up26_confirm_ts_b20` |
| [drawdown_fresh_seed_time_series.md](drawdown_fresh_seed_time_series.md) | Drawdown kill rates, review verdicts per drawdown setting and the screen-review funnel: fresh seed, time series, zero-mean score | `gate_calibration drawdown --name up26_confirm_ts` |
| [drawdown_fresh_seed_time_series_long_biased.md](drawdown_fresh_seed_time_series_long_biased.md) | The same with a long-biased score (bias 1) | `gate_calibration drawdown --name up26_confirm_ts_b10` |
| [drawdown_fresh_seed_cross_sectional.md](drawdown_fresh_seed_cross_sectional.md) | The same for the cross-sectional study | `gate_calibration drawdown --name up26_confirm_xs` |
| [drawdown_fresh_seed_benchmark_reference.md](drawdown_fresh_seed_benchmark_reference.md) | 84 reviews run through the real path with `reference: benchmark` | `gate_calibration drawdown --name up26_confirm_ts_bench2` |

`gate_calibration` is `python -m alpha_research.planted.gate_calibration`; `<candidate>` is
`docs/calibration/UP-26_candidate_gate_rules.yaml`; `make_extra_tables.py` is the script in this
folder (run from the repo root with `PYTHONPATH=.`).

Not in this folder: [../UP-26_rule_set_2_screen_power.md](../UP-26_rule_set_2_screen_power.md),
the quick-screen pass-probability table of rule set 2 as it is in `factory_config.yaml`. It is
built from `up26_confirm_ts` and `up26_confirm_xs` by
`python -m alpha_research.planted rule-set-power --rule-set 2 --names up26_confirm_ts up26_confirm_xs --out docs/calibration/UP-26_rule_set_2_screen_power.md`
and read by the research lead's prior (`alpha_research/lead/prior.py`).

Reading the column names: `fp_` is the share of no-edge runs that pass, per universe and pooled
(`fp_b1_`, `fp_b2_` under the long-biased nulls); `pw_` is the share of planted runs that pass at
each planted IC; `kill@x` is the share of books killed when a kill also needs an excess drawdown
beyond `x` against the reference.
