<!-- 2026-10-27: created by Claude (TRACK-C); committed with condition.yaml before the run. -->
# Pre-registration — `cond_sbcorr_gate_6040_bond_leg` (IDEA-001, hedging reading)

**Claim tested.** When stocks and bonds co-move (trailing 126-day SPY–TLT correlation $\rho > 0$),
the bond leg of a balanced book stops cushioning equity drawdowns, so holding it in cash instead
improves the book in its worst months.

**Design (fixed before the run).**
- Y: static 60/40 SPY/IEF, monthly rebalance, IBKR Tiered costs + 5 bps slippage.
- X: rolling 126-day $\rho$ (`stock_bond_corr_regime`), read on each rebalance date. Gate on IEF
  only: 0 when $\rho > 0$, else 1; the removed weight goes to SGOV/BIL. SPY stays at 60%.
- Primary metric: gated minus ungated mean return in the worst 10% of 60/40 months, **at matched
  volatility** (the riskier book de-levered into cash), one-sided paired t. BH in the
  `balanced_6040` family, with `n_trials` 12 padding the count. PASS needs BH p ≤ 0.067 and a
  positive delta.
- Reported, not gating: max drawdown, Sharpe, crisis episodes, the worst five months.

**What is already known, and how it biases the test.**
- The 2026-10-18 VIX study found TLT returned −5.2% in SPY's worst 10% of months after 2021
  (+4.1% before). That is close to this test's content, so the post-2021 part is not out of sample.
- The rolling estimator was chosen over the HMM after the 2026-10-26 diagnostic showed the HMM
  missed the 2021 switch. That choice is informed by the data.
- Power is low: about 26 crisis months in 2003–2025, and $\rho > 0$ in only a few of them (mostly
  2022). A PASS would show the claim is consistent with this sample, not that it will hold again.
