# 2026-12-06: created by researcher afml-etf-meta, assignment G55 (plan s.12 BH; lead 12:08 and 13:05 SGT).
"""Plan s.12 BE item 3's four stage-C items, in the forms the research lead fixed at 12:08 (plan s.12 BH), computed
after look 27 with nothing in them changed after the main read was seen.

1. Raw units (step 9 item 5): the ETFs in three groups by their median annual sigma over 2006-2021 (35/35/34); per
   group the AUC within ETF x year (a description, DX87), the group's share of the main book's average gross
   exposure, and its before-cost P&L with its share; the sigma-unit fit (``real.OUT``) beside the raw-unit fit
   (``real.OUT_RAW``), both labels, both models.
2. Model two's random bet gate (PP-098): within each ETF x side, the out-of-sample signals by date and one circular
   shift of the size sequence by k, 21 <= k <= n - 21 (any non-zero k below 43 signals, none for one signal); 500
   draws, seed [SEED, 89, label, model], the main book rule and costs; the percentile of model two's Sharpe (net, as
   ``books.csv``) and of its timing term (Lo, annual, before costs, as ``lo_books.csv``). ``calibrate`` runs first,
   on no real result: sizes clustered by calendar month and unrelated to returns, on flip-world returns, 200
   repetitions a cell; the share of repetitions below the null's 5th and above its 95th percentile, tolerance 2% to
   9% a side. Outside it the percentile is still reported, labelled "未校准（PP-098）", and enters no conclusion.
3. Exposure- and beta-matched baselines: G49 s.13 equal exposure (the equal-risk long book times k so its average
   gross equals the model book's, plus a constant SPY weight b = beta_model - k beta_er; b < 0 is a short and pays
   borrow), beside the same-beta SPY plus cash already in ``books.csv`` (``base_*``).
4. Step 10: the max drawdown against 10,000 iid normal paths with the book's mean and SD (seed [SEED, 10], common
   random numbers; "a calm benchmark": no volatility clustering), VaR99 and ES99 actual over normal (losses
   positive), and the share of each slow SPY fall (more than 63 sessions peak to trough in ``events.json``) done
   when a model book's net exposure first turns negative.

The gate's books take a fast path: the main m1m2 book is linear in the signals' sizes (in-play mean, equal risk,
the week's last close), so its held weights are one sparse product, and the account and the two statistics follow
``stage_c.account`` and ``outputs.lo_split`` in another order of the same arithmetic. Both ``calibrate`` and ``run``
assert the path's held weights equal stage C's book on the real sizes; ``run`` also asserts its Sharpe and timing.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_c_add.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_c_add.py calibrate [workers]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_c_add.py run
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_c_add.py page   # tables into the DX79 page
"""

from __future__ import annotations

import json
import pickle
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import base  # first: it puts the G49 and G52 study folders on the path
import controls_items as items
import null_worlds
import numpy as np
import outputs
import pandas as pd
import panel
import real
import stage_c
import tail  # G52's tail module (PP-117, PP-118)
import walk
from scipy import sparse
from scipy.stats import norm

ADD = base.HERE / "data" / "stage_c_add"  # the small tables, in git
OUT = real.OUT.parent / "stage_c_add"  # every draw, outside git (PP-124)
GATE_TAG, CAL_TAG, NORMAL_TAG = 89, 99, 10  # plan s.12 BH items 2 and 4
SHIFTS, REPS, MIN_MOVE = 500, 200, 21
TOLERANCE = (0.02, 0.09)  # a side, the research lead's suggestion (12:08)
PATHS, CHUNK = 10_000, 500
SLOW = 63  # a slow fall: more than 63 sessions from peak to trough
GROUPS = ("low", "mid", "high")
UNCALIBRATED = "未校准（PP-098）"
FALL_COLUMNS = [
    "label",
    "book",
    "event",
    "peak",
    "trough",
    "sessions",
    "spy_return",
    "done_when_net_negative",
    "never_negative",
]
CALIBRATED = "已校准"
MODEL_BOOKS = ("m1", "m1m2")
NO_MODEL = tuple(stage_c.NO_MODEL)
CELLS = [(lb, k) for lb in base.LABELS for k in real.KINDS]
_S: dict = {}  # a worker's books (``calibrate``)


# --- the fast book (plan s.12 BH item 2) ---


def fee(trade: np.ndarray, price: np.ndarray) -> np.ndarray:
    """``stage_c.commission``'s fee on given trades (NAV fractions) at given closes: the IBKR tiered fee."""
    c = stage_c.COST
    notional = trade * c.nav
    with np.errstate(invalid="ignore", divide="ignore"):
        shares = np.nan_to_num(np.where(notional > 0, notional / price, 0.0))
    f = np.maximum(shares * c.per_share, c.min_per_order)
    f = np.minimum(f, notional * c.max_pct)
    f = f + shares * c.pass_through_per_share + notional * c.regulatory_bps / 1e4
    return np.where(notional > 0, f, 0.0) / c.nav * c.scale


class SizedBook:
    """Model one + two's main book (``stage_c.model_books``' ``m1m2``, traded at the week's last close) as a linear
    map of the read signals' sizes, with the gate's groups: the signals with a side, ETF x side, by date.

    ``stage_c`` takes, per close and ETF, the mean of side x size over the signals in play (side-0 signals count in
    the mean), times inverse sigma over the day's sum (``outputs.equal_risk``). Here the factor
    (inverse sigma / sum / count) is fixed per close and ETF, so the target at each trading close is
    ``B @ size``; the held rows are the target at the latest trading close."""

    def __init__(self, e: pd.DataFrame, mk: dict):
        cal, s = mk["cal"], mk["start"]
        n, k = len(cal), len(mk["tickers"])
        d = e["side"].to_numpy(float)
        assert np.isfinite(d).all(), "a read signal without a side"
        p0, p1, col = (e[c].to_numpy(np.int64) for c in ("p0", "p1", "col"))
        p1 = np.minimum(p1, n)
        diff = np.zeros((n + 1, k))
        np.add.at(diff, (p0, col), 1.0)
        np.add.at(diff, (p1, col), -1.0)
        count = np.cumsum(diff, axis=0)[:n]
        fac = outputs.equal_risk(np.ones((n, k)), mk["sigma"], mk["eligible"])
        g = np.where(count > 0, fac / np.maximum(count, 1.0), 0.0)
        week = cal.to_period("W")
        rows = np.flatnonzero(np.append(week[1:] != week[:-1], True))  # outputs.weekly
        sig = np.flatnonzero(d != 0)
        order = sig[np.lexsort((p0[sig], d[sig], col[sig]))]
        a = np.searchsorted(rows, p0[order], "left")
        b = np.searchsorted(rows, p1[order], "left")
        span = b - a
        rep = np.repeat(np.arange(len(order)), span)
        j = a[rep] + np.arange(span.sum()) - np.repeat(np.cumsum(span) - span, span)
        c = col[order][rep]
        shape = (len(rows) * k, len(order))
        self.B = sparse.csr_matrix(
            (d[order][rep] * g[rows[j], c], (j * k + c, rep)), shape=shape
        )
        reach = sparse.csr_matrix((np.ones(len(rep)), (j * k + c, rep)), shape=shape)
        t = np.arange(s, n - 1)  # the account's held rows (held[start:-1])
        self.ridx = np.searchsorted(
            rows, t, "right"
        )  # 0: before the first trading close; else its index + 1
        before = np.r_[0, self.ridx[:-1]]
        first = np.arange(len(t)) == 0
        self.trade = np.flatnonzero((self.ridx != before) | first)
        self.prev = before[self.trade]
        self.price = mk["price"][s:-1][self.trade]
        self.weight = np.bincount(self.ridx, minlength=len(rows) + 1) / len(t)
        self.k, self.n_rows, self.order = k, len(rows), order
        # a weight can only be held where the ETF has a return the next day (stage_c.account's assert)
        could = np.vstack(
            [np.zeros((1, k)), (reach @ np.ones(len(order))).reshape(len(rows), k)]
        )[self.ridx]
        assert not (
            (could > 0) & np.isnan(mk["ret"][s + 1 :])
        ).any(), "a possible weight without a return"
        # the gate's groups
        key = np.c_[col[order], d[order]]
        new = np.r_[True, (np.diff(key, axis=0) != 0).any(axis=1)]
        self.gid = np.cumsum(new) - 1
        self.starts = np.flatnonzero(new)
        self.sizes = np.diff(np.r_[self.starts, len(order)])
        self.local = np.arange(len(order)) - self.starts[self.gid]
        m = self.sizes
        self.lo = np.where(m > 2 * MIN_MOVE, MIN_MOVE, np.where(m > 1, 1, 0))
        self.hi = np.where(m > 2 * MIN_MOVE, m - MIN_MOVE, np.where(m > 1, m - 1, 0))
        self.month = pd.factorize(cal[p0[order]].to_period("M"), sort=True)[0]
        self.months = int(self.month.max()) + 1

    @classmethod
    def from_state(cls, state: dict) -> "SizedBook":
        book = cls.__new__(cls)
        book.__dict__.update(state)
        return book

    def targets(self, size: np.ndarray) -> np.ndarray:
        """The target weights at each trading close, a row of zeros first (flat before the first one)."""
        tw = (self.B @ size).reshape(self.n_rows, self.k)
        return np.vstack([np.zeros((1, self.k)), tw])

    def held(self, size: np.ndarray) -> np.ndarray:
        return self.targets(size)[self.ridx]

    def stats(self, size: np.ndarray, x: np.ndarray, xbar: np.ndarray) -> tuple:
        """(Sharpe of the net excess return as ``tail.sharpe``, Lo timing a year before costs) of the book with
        these sizes; ``x`` the excess returns of the day after each held row, ``xbar`` its column means.
        """
        tw = self.targets(size)
        gain = np.einsum("ij,ij->i", tw[self.ridx], x)
        trade = np.abs(tw[self.ridx[self.trade]] - tw[self.prev])
        cost = (np.maximum(-tw, 0.0).sum(axis=1) * outputs.BORROW / base.YEAR)[
            self.ridx
        ]
        cost[self.trade] += (
            trade * outputs.SLIP_BPS / 1e4 + fee(trade, self.price)
        ).sum(axis=1)
        y = gain - cost
        sharpe = y.mean() / y.std(ddof=1) * np.sqrt(base.YEAR)
        timing = (gain.mean() - (self.weight @ tw) @ xbar) * base.YEAR
        return float(sharpe), float(timing)

    def offsets(self, rng, draws: int) -> np.ndarray:
        """``draws`` x groups shifts: uniform on [21, n - 21]; on [1, n - 1] below 43 signals; 0 for one signal."""
        return rng.integers(self.lo, self.hi + 1, size=(draws, len(self.sizes)))

    def shifted(self, size: np.ndarray, k: np.ndarray) -> np.ndarray:
        """``size`` (this book's order) with each group's sequence moved ``k[g]`` places, circularly."""
        g = self.gid
        return size[self.starts[g] + (self.local + k[g]) % self.sizes[g]]

    def ascending(self, size: np.ndarray) -> np.ndarray:
        """Each group's sizes from small to large, the groups in order."""
        return size[np.lexsort((size, self.gid))]

    def clustered(self, size: np.ndarray, rng) -> np.ndarray:
        """The calibration's sizes: one coin a calendar month (all ETFs, both sides); within each group the signals
        ranked by (coin, a uniform) take the group's real sizes from small to large, so heads months get the
        large ones; unrelated to any return."""
        coin = rng.integers(0, 2, self.months)[self.month]
        u = rng.random(len(size))
        out = np.empty_like(size)
        out[np.lexsort((u, coin, self.gid))] = self.ascending(size)
        return out


def percentile(value: float, null: np.ndarray) -> float:
    """The count of draws below the value plus half the ties, over the draws."""
    null = np.asarray(null, float)
    return float(((null < value).sum() + 0.5 * (null == value).sum()) / len(null))


def excess(mk: dict) -> np.ndarray:
    """The excess return of the day after each held row (``stage_c.lo_read``'s x)."""
    s = mk["start"]
    return np.nan_to_num(mk["ret"][s + 1 :] - mk["rf"][s + 1 :, None])


def cell_inputs(ev: pd.DataFrame, s2: pd.DataFrame) -> tuple:
    """The read signals of one label x model and model two's size of each (0 for side 0), as ``model_books``."""
    e = ev[stage_c.read_mask(ev)]
    d = e["side"].to_numpy(float)
    q = (
        e[["p0", "col"]]
        .merge(
            s2[["p0", "col", "q"]], on=["p0", "col"], how="left", validate="one_to_one"
        )["q"]
        .to_numpy(float)
    )
    sig = d != 0
    assert not np.isnan(q[sig]).any(), "a read signal without model two's probability"
    size = np.zeros(len(e))
    size[sig] = outputs.bet_size(q[sig])
    return e, size


def gate_draws(
    book: SizedBook, size: np.ndarray, x: np.ndarray, seed: list, draws: int = SHIFTS
) -> np.ndarray:
    """``draws`` x (Sharpe, timing) of the book with circularly shifted sizes."""
    ks = book.offsets(np.random.default_rng(seed), draws)
    xbar = x.mean(axis=0)
    return np.array([book.stats(book.shifted(size, k), x, xbar) for k in ks])


def calibration_rep(
    book: SizedBook, size: np.ndarray, x: np.ndarray, rng, draws: int = SHIFTS
) -> tuple:
    """One calibration repetition: month-clustered sizes and one flip world (one sign a date on every ETF's excess
    return); the clustered book's (Sharpe, timing) and ``draws`` shifted books' on the same world.
    """
    made = book.clustered(size, rng)
    flip = rng.choice([-1.0, 1.0], len(x))
    ks = book.offsets(rng, draws)
    xf = x * flip[:, None]
    xbar = xf.mean(axis=0)
    return book.stats(made, xf, xbar), np.array(
        [book.stats(book.shifted(made, k), xf, xbar) for k in ks]
    )


def calibration_seed(label: str, kind: str, rep: int):
    """The rep-th child of [SEED, 89, 99, label, model] (``SeedSequence.spawn``)."""
    root = np.random.SeedSequence(
        [walk.SEED, GATE_TAG, CAL_TAG, base.LABELS.index(label), real.KINDS.index(kind)]
    )
    return root.spawn(REPS)[rep]


def _init(path: str) -> None:
    with open(path, "rb") as f:
        state = pickle.load(f)
    _S["x"] = state["x"]
    _S["books"] = {
        cell: (SizedBook.from_state(b), z) for cell, (b, z) in state["books"].items()
    }
    _S["draws"] = state["draws"]


def _rep(task: tuple) -> tuple:
    label, kind, rep = task
    book, size = _S["books"][label, kind]
    rng = np.random.default_rng(calibration_seed(label, kind, rep))
    made, null = calibration_rep(book, size, _S["x"], rng, _S["draws"])
    return label, kind, rep, made, null


def calibration_runs(
    books: dict,
    x: np.ndarray,
    workers: int,
    reps: int = REPS,
    draws: int = SHIFTS,
    log=print,
):
    """Every cell's ``reps`` repetitions in ``workers`` processes: one row a book (draw -1 the clustered book)."""
    rows, summary = [], []
    with tempfile.TemporaryDirectory() as tmp:
        sp = Path(tmp) / "state.pkl"
        state = {
            "x": x,
            "books": {c: (vars(b), z) for c, (b, z) in books.items()},
            "draws": draws,
        }
        with open(sp, "wb") as f:
            pickle.dump(state, f, protocol=pickle.HIGHEST_PROTOCOL)
        start = time.time()
        with ProcessPoolExecutor(
            workers, initializer=_init, initargs=(str(sp),)
        ) as pool:
            futures = [
                pool.submit(_rep, (lb, k, r)) for lb, k in books for r in range(reps)
            ]
            for n, future in enumerate(as_completed(futures), 1):
                label, kind, rep, made, null = future.result()
                rows.append(
                    pd.DataFrame(
                        {
                            "label": label,
                            "model": kind,
                            "rep": rep,
                            "draw": np.arange(-1, len(null)),
                            "sharpe": np.r_[made[0], null[:, 0]],
                            "timing": np.r_[made[1], null[:, 1]],
                        }
                    )
                )
                summary.append(
                    {
                        "label": label,
                        "model": kind,
                        "rep": rep,
                        "pct_sharpe": percentile(made[0], null[:, 0]),
                        "pct_timing": percentile(made[1], null[:, 1]),
                    }
                )
                if n % 50 == 0 or n == len(futures):
                    log(
                        f"calibration: {n}/{len(futures)} repetitions, {time.time() - start:.0f} s"
                    )
    return pd.concat(rows, ignore_index=True), pd.DataFrame(summary)


def calibration_table(summary: pd.DataFrame) -> pd.DataFrame:
    """Per cell and statistic: the share of repetitions below the null's 5th and above its 95th percentile."""
    out = []
    for (label, kind), g in summary.groupby(["label", "model"], sort=False):
        for stat in ("sharpe", "timing"):
            p = g[f"pct_{stat}"].to_numpy()
            below, above = float((p < 0.05).mean()), float((p > 0.95).mean())
            ok = all(TOLERANCE[0] <= v <= TOLERANCE[1] for v in (below, above))
            out.append(
                {
                    "label": label,
                    "model": kind,
                    "stat": stat,
                    "reps": int(len(p)),
                    "below_5": below,
                    "above_95": above,
                    "mean_pct": float(p.mean()),
                    "calibrated": bool(ok),
                    "status": CALIBRATED if ok else UNCALIBRATED,
                }
            )
    return pd.DataFrame(out)


def spread(draws: pd.DataFrame) -> pd.DataFrame:
    """Why a calibration misses (a description of flip worlds only): per cell and statistic, the SD of the
    clustered book's value over the repetitions against the mean SD of the shifts inside one repetition, and the
    median of (clustered value - its repetition's shift median)."""
    rows = []
    for (label, kind), g in draws.groupby(["label", "model"], sort=False):
        made = g[g["draw"] == -1].set_index("rep").sort_index()
        inner = g[g["draw"] >= 0].groupby("rep")
        for stat in ("sharpe", "timing"):
            sd_in = inner[stat].std().sort_index()
            rows.append(
                {
                    "label": label,
                    "model": kind,
                    "stat": stat,
                    "clustered_sd": float(made[stat].std()),
                    "shift_sd_within": float(sd_in.mean()),
                    "sd_ratio": float(made[stat].std() / sd_in.mean()),
                    "clustered_minus_shift_median": float(
                        (made[stat] - inner[stat].median().sort_index()).median()
                    ),
                }
            )
    return pd.DataFrame(rows)


def diagnose() -> None:
    """``spread`` of the saved calibration draws into ``gate_calibration_spread.csv`` (no real result)."""
    table = spread(pd.read_parquet(OUT / "calibration_draws.parquet"))
    table.to_csv(ADD / "gate_calibration_spread.csv", index=False, float_format="%.6g")
    print(table.to_string(index=False))


# --- items 3 and 4 (plan s.12 BH) ---


def matched(
    model: np.ndarray, er: np.ndarray, beta_model: float, beta_er: float, mk: dict
) -> tuple:
    """G49 s.13: the equal-risk book times k (average gross over the account's rows = the model book's) plus a
    constant SPY weight b = beta_model - k beta_er from the first held row."""
    s = mk["start"]
    scaled, k = walk.scale_to(er[s:-1], model[s:-1])
    assert (
        abs(np.abs(scaled).sum(axis=1).mean() - np.abs(model[s:-1]).sum(axis=1).mean())
        < 1e-12
    )
    b = beta_model - k * beta_er
    held = er * k
    held[s:, mk["tickers"].index(mk["spy"])] += b
    return held, k, b


def drawdown(total: np.ndarray) -> np.ndarray:
    """Max drawdown of each row of daily returns, equity from 1.0 as ``tail.curve``."""
    total = np.atleast_2d(total)
    equity = np.concatenate(
        [np.ones((len(total), 1)), np.cumprod(1 + total, axis=1)], axis=1
    )
    return (equity / np.maximum.accumulate(equity, axis=1) - 1).min(axis=1)


def normal_paths(total: np.ndarray, paths: int = PATHS) -> np.ndarray:
    """The max drawdowns of ``paths`` iid normal paths with the book's mean and SD (ddof 1), common random numbers:
    every book draws the same standard normals from [SEED, 10]."""
    mu, sd = total.mean(), total.std(ddof=1)
    rng = np.random.default_rng([walk.SEED, NORMAL_TAG])
    out = []
    for a in range(0, paths, CHUNK):
        z = rng.standard_normal((min(CHUNK, paths - a), len(total)))
        out.append(drawdown(mu + sd * z))
    return np.concatenate(out)


def tail_ratios(total: np.ndarray) -> dict:
    """VaR99 and ES99, actual and under a normal with the same mean and SD, as losses (positive)."""
    mu, sd = total.mean(), total.std(ddof=1)
    q = np.quantile(total, 0.01)
    z = norm.ppf(0.01)
    var, es = -q, -total[total <= q].mean()
    var_n, es_n = -(mu + sd * z), -(mu - sd * norm.pdf(z) / 0.01)
    return {
        "var99": var,
        "var99_normal": var_n,
        "var99_ratio": var / var_n,
        "es99": es,
        "es99_normal": es_n,
        "es99_ratio": es / es_n,
    }


def fall_done(net: pd.Series, close: pd.Series, peak: str, trough: str) -> float:
    """The share of SPY's fall from ``peak`` to ``trough`` done at the first close inside it whose held net
    exposure is below 0 (0 when it already is at the peak); NaN when it never is ("未转负").
    """
    peak, trough = pd.Timestamp(peak), pd.Timestamp(trough)
    window = net.loc[peak:trough]
    below = window.index[window.to_numpy() < 0]
    if len(below) == 0:
        return float("nan")
    top, bottom = close.loc[peak], close.loc[trough]
    return float((top - close.loc[below[0]]) / (top - bottom))


# --- item 1 (plan s.12 BH) ---


def terciles(mk: dict) -> tuple:
    """The ETFs (column numbers) in three groups by the median of annual sigma over the read's years, low first;
    ``np.array_split`` gives 35/35/34 of 104."""
    vol = np.nanmedian(mk["sigma"][mk["start"] :] * np.sqrt(base.YEAR), axis=0)
    assert np.isfinite(vol).all(), "an ETF without sigma in the read's years"
    parts = np.array_split(np.argsort(vol, kind="stable"), 3)
    return dict(zip(GROUPS, parts)), vol


def m1_book(ev: pd.DataFrame, mk: dict) -> np.ndarray:
    """Model one's main book (equal size, the week's last close), as ``stage_c.model_books``."""
    e = ev[stage_c.read_mask(ev)]
    shape = (len(mk["cal"]), len(mk["tickers"]))
    return outputs.weekly(
        stage_c.equal_risk(outputs.in_play(e, e["side"].to_numpy(float), shape), mk),
        mk["cal"],
    )


def group_rows(
    ev: pd.DataFrame, held: np.ndarray, groups: dict, vol: np.ndarray, mk: dict
) -> list:
    s = mk["start"]
    h, x = held[s:-1], excess(mk)
    gross = np.abs(h).mean(axis=0)
    pnl = (h * x).mean(axis=0) * base.YEAR
    rows = []
    for name, cols in [*groups.items(), ("all", np.arange(len(mk["tickers"])))]:
        sub = ev[ev["col"].isin(cols)]
        rows.append(
            {
                "group": name,
                "etfs": int(len(cols)),
                "sigma_min": float(vol[cols].min()),
                "sigma_max": float(vol[cols].max()),
                "auc_within_year": null_worlds.auc(
                    sub, sub[stage_c.PROB].to_numpy(float), stage_c.FIRST
                ),
                "exposure_share": float(gross[cols].sum() / gross.sum()),
                "pnl_before_cost": float(pnl[cols].sum()),
                "pnl_share": float(pnl[cols].sum() / pnl.sum()),
            }
        )
    return rows


# --- the read ---


def read_add(mk: dict, inputs: dict, add: Path, out: Path) -> dict:
    """The four items from in-memory inputs (``run`` loads the real ones, ``selftest`` made-up ones). ``inputs``:
    m1, m2, m1_raw {(label, kind): frame}, g52 (weights), events, calibration (``gate_calibration.csv``), stage
    (stage C's books.csv and lo_books.csv, or None). Writes the small tables to ``add`` and the draws to ``out``.
    """
    add.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    s = mk["start"]
    x = excess(mk)
    rf = mk["rf"][s + 1 :]
    cal_table = inputs["calibration"].set_index(["label", "model", "stat"])
    gate, gate_long, match, step10, falls, units = [], [], [], [], [], []
    groups, vol = terciles(mk)
    slow = [e for e in inputs["events"]["events"] if e["sessions"] > SLOW]
    for label in base.LABELS:
        books = {}
        for kind in real.KINDS:
            ev, s2 = inputs["m1"][label, kind], inputs["m2"][label, kind]
            got, *_ = stage_c.model_books(ev, s2, kind, mk)
            for stem in MODEL_BOOKS:
                books[f"{stem}_{kind}"] = got[f"{stem}_{kind}"]
            # item 2: the gate, on the fast path asserted against stage C's book
            e, size = cell_inputs(ev, s2)
            book = SizedBook(e, mk)
            z = size[book.order]
            ref = books[f"m1m2_{kind}"]
            assert np.allclose(
                book.held(z), ref[s:-1], rtol=0, atol=1e-14
            ), "fast held != stage C's m1m2 book"
            sharpe, timing = book.stats(z, x, x.mean(axis=0))
            acc = stage_c.account(ref, mk)
            assert (
                abs(sharpe - tail.sharpe(acc["total"] - rf)) < 1e-9
            ), "fast Sharpe != stage C's"
            assert (
                abs(timing - outputs.lo_split(ref[s:-1], x)[1].sum()) < 1e-12
            ), "fast timing != stage C's"
            if inputs["stage"] is not None:  # the saved tables (8 significant digits)
                saved, lo = (
                    t[(t["label"] == label) & (t["book"] == f"m1m2_{kind}")]
                    for t in (inputs["stage"]["books"], inputs["stage"]["lo_books"])
                )
                assert len(saved) == 1 and len(lo) == 1
                assert np.isclose(
                    saved["sharpe"].iloc[0], sharpe, rtol=1e-6, atol=1e-9
                ), "Sharpe != books.csv"
                assert np.isclose(
                    lo["timing"].iloc[0], timing, rtol=1e-6, atol=1e-12
                ), "timing != lo_books.csv"
            seed = [
                walk.SEED,
                GATE_TAG,
                base.LABELS.index(label),
                real.KINDS.index(kind),
            ]
            draws = gate_draws(book, z, x, seed)
            row = {
                "label": label,
                "model": kind,
                "book": f"m1m2_{kind}",
                "signals": int(len(z)),
            }
            row["groups"] = int(len(book.sizes))
            row["groups_below_43"] = int((book.sizes < 2 * MIN_MOVE + 1).sum())
            for j, stat in enumerate(("sharpe", "timing")):
                null, value = draws[:, j], (sharpe, timing)[j]
                c = cal_table.loc[(label, kind, stat)]
                row |= {
                    stat: value,
                    f"{stat}_pct": percentile(value, null),
                    f"{stat}_null_p05": float(np.quantile(null, 0.05)),
                    f"{stat}_null_p50": float(np.quantile(null, 0.5)),
                    f"{stat}_null_p95": float(np.quantile(null, 0.95)),
                    f"{stat}_cal_below_5": float(c["below_5"]),
                    f"{stat}_cal_above_95": float(c["above_95"]),
                    f"{stat}_status": c["status"],
                }
            gate.append(row)
            gate_long.append(
                pd.DataFrame(
                    {
                        "label": label,
                        "model": kind,
                        "draw": np.arange(len(draws)),
                        "sharpe": draws[:, 0],
                        "timing": draws[:, 1],
                    }
                )
            )
            # item 1: sigma units beside raw units
            for unit, frame in (("sigma", ev), ("raw", inputs["m1_raw"][label, kind])):
                cols = ["p0", "col", "p1", "y", "uniq", "fit_year"]
                assert frame[cols].equals(
                    ev[cols]
                ), "the raw-unit run's events differ from the main run's"
                held = m1_book(frame, mk)
                if unit == "sigma":
                    assert np.array_equal(
                        held, books[f"m1_{kind}"]
                    ), "m1 book != stage C's"
                found = group_rows(frame, held, groups, vol, mk)
                units += [
                    {"units": unit, "label": label, "model": kind, **r} for r in found
                ]
        no_model = stage_c.no_model_books(
            inputs["m1"][label, real.KINDS[0]], inputs["g52"], mk
        )
        frame, _ = stage_c.daily_frame(books | no_model, mk)
        rows = {b: tail.book_row(frame, b) for b in [*books, *no_model]}
        # item 3: equal exposure plus SPY at the model book's beta, beside SPY plus cash at that beta
        for b in books:
            held, k, w = matched(
                books[b],
                no_model["er_hold"],
                rows[b]["beta"],
                rows["er_hold"]["beta"],
                mk,
            )
            name = f"matched_{b}"
            f2, _ = stage_c.daily_frame({name: held}, mk)
            m = tail.book_row(f2, name)
            match.append({**rows[b], "label": label, "book": b, "which": "model"})
            extra = {
                "k": k,
                "spy_weight": w,
                "beta_er": rows["er_hold"]["beta"],
                "beta_target": rows[b]["beta"],
            }
            match.append({**m, "label": label, "book": b, "which": "matched", **extra})
        # item 4
        closes = list(frame["position_date"]) + [frame["date"].iloc[-1]]
        spy = outputs.spy_close(frame)
        for b in [*books, *no_model]:
            total = frame[f"{b}__total"].to_numpy()
            real_mdd = drawdown(total)[0]
            assert abs(real_mdd - tail.curve(total, closes)["max_drawdown"]) < 1e-15
            paths = normal_paths(total)
            ratios = tail_ratios(total)
            assert abs(ratios["es99"] + rows[b]["es99"]) < 1e-15
            step10.append(
                {
                    "label": label,
                    "book": b,
                    "max_drawdown": real_mdd,
                    "normal_deeper_share": float((paths < real_mdd).mean()),
                    "normal_mdd_p50": float(np.median(paths)),
                    "normal_mdd_p05": float(np.quantile(paths, 0.05)),
                    **ratios,
                }
            )
            if b in books:
                net = pd.Series(
                    frame[f"{b}__net"].to_numpy(),
                    index=pd.DatetimeIndex(frame["position_date"]),
                )
                for ev_ in slow:
                    done = fall_done(net, spy, ev_["peak"], ev_["trough"])
                    falls.append(
                        {
                            "label": label,
                            "book": b,
                            "event": ev_["id"],
                            "peak": ev_["peak"],
                            "trough": ev_["trough"],
                            "sessions": ev_["sessions"],
                            "spy_return": ev_["spy_return"],
                            "done_when_net_negative": done,
                            "never_negative": bool(np.isnan(done)),
                        }
                    )
    tables = {
        "gate.csv": pd.DataFrame(gate),
        "matched.csv": pd.DataFrame(match),
        "step10.csv": pd.DataFrame(step10),
        "slow_falls.csv": pd.DataFrame(falls, columns=FALL_COLUMNS),
        "raw_units.csv": pd.DataFrame(units),
    }
    for name, t in tables.items():
        t.to_csv(add / name, index=False, float_format="%.8g")
    pd.concat(gate_long).to_parquet(out / "gate_draws.parquet", index=False)
    return tables


def load_fit(folder: Path, stage: str, label: str, kind: str) -> pd.DataFrame:
    return pd.read_parquet(folder / f"oos_{stage}_{label}_{kind}.parquet").reset_index(
        drop=True
    )


def calibrate(workers: str = "6") -> None:
    """Plan s.12 BH item 2, before use: no real result is read (flip-world returns), so not a look."""
    target = ADD / "gate_calibration.csv"
    if target.exists():
        sys.exit("refused: the gate's calibration has been run (plan s.12 BH: once)")
    head, dirty = real.commit()
    if dirty:
        sys.exit(
            "refused: the study folder has uncommitted changes; the calibration runs on committed code only"
        )
    need = [
        real.OUT / f"oos_{st}_{lb}_{k}.parquet"
        for st in ("m1", "m2")
        for lb, k in CELLS
    ]
    missing = [p.name for p in need if not p.exists()]
    if missing:
        sys.exit(f"refused: inputs missing: {missing}")
    began = time.strftime("%Y-%m-%d %H:%M:%S")
    mk = stage_c.market(panel.build())
    x = excess(mk)
    books, meta = {}, {
        "commit": head,
        "began": began,
        "workers": int(workers),
        "cells": {},
    }
    for label, kind in CELLS:
        ev, s2 = load_fit(real.OUT, "m1", label, kind), load_fit(
            real.OUT, "m2", label, kind
        )
        e, size = cell_inputs(ev, s2)
        book = SizedBook(e, mk)
        got, *_ = stage_c.model_books(ev, s2, kind, mk)
        # the held weights only: no return is read here
        held = book.held(size[book.order])
        assert np.allclose(
            held, got[f"m1m2_{kind}"][mk["start"] : -1], rtol=0, atol=1e-14
        ), "fast held != stage C"
        books[label, kind] = (book, size[book.order])
        clock = time.time()  # the speed, on a flip world: no real result
        xf = x * np.random.default_rng(0).choice([-1.0, 1.0], len(x))[:, None]
        for k in book.offsets(np.random.default_rng(0), 10):
            book.stats(book.shifted(size[book.order], k), xf, xf.mean(axis=0))
        meta["cells"][f"{label}_{kind}"] = {
            "signals": int(len(book.order)),
            "groups": int(len(book.sizes)),
            "groups_below_43": int((book.sizes < 2 * MIN_MOVE + 1).sum()),
            "nonzeros": int(book.B.nnz),
            "ms_per_book": round((time.time() - clock) * 100, 1),
        }
        print(f"{label} {kind}: {meta['cells'][f'{label}_{kind}']}", flush=True)
    draws, summary = calibration_runs(books, x, int(workers))
    OUT.mkdir(parents=True, exist_ok=True)
    draws.to_parquet(OUT / "calibration_draws.parquet", index=False)
    table = calibration_table(summary.sort_values(["label", "model", "rep"]))
    ADD.mkdir(parents=True, exist_ok=True)
    summary.sort_values(["label", "model", "rep"]).to_csv(
        ADD / "gate_calibration_reps.csv", index=False
    )
    meta["ended"] = time.strftime("%Y-%m-%d %H:%M:%S")
    meta["seed"] = "[SEED, 89, 99, label, model], the rep-th SeedSequence child"
    (ADD / "gate_calibration.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1) + "\n"
    )
    table.to_csv(target, index=False, float_format="%.8g")
    print(table.to_string(index=False))


def run() -> None:
    """Plan s.12 BH: the four items read once (one look)."""
    if (ADD / "gate.csv").exists():
        sys.exit("refused: the four items have been read (plan s.12 BH: one read)")
    head, dirty = real.commit()
    if dirty:
        sys.exit(
            "refused: the study folder has uncommitted changes; the read runs on committed code only"
        )
    need = [
        real.OUT / f"oos_{st}_{lb}_{k}.parquet"
        for st in ("m1", "m2")
        for lb, k in CELLS
    ]
    need += [real.OUT_RAW / f"oos_m1_{lb}_{k}.parquet" for lb, k in CELLS]
    need += [
        ADD / "gate_calibration.csv",
        stage_c.STAGE / "books.csv",
        stage_c.STAGE / "lo_books.csv",
    ]
    need += [stage_c.DELIVERABLE / "events.json"]
    missing = [str(p.relative_to(real.ROOT)) for p in need if not p.exists()]
    if missing:
        sys.exit(f"refused: inputs missing: {missing}")
    step = "stage_c_add.py run"
    looks = json.loads(real.LOOKS.read_text()) if real.LOOKS.exists() else []
    if not any(r["step"] == step for r in looks):
        real.log_look(
            step,
            "BE 第 3 项四项（计划 BH）：模型二随机下注门（循环移位 500 次）、敞口与 β 配平的基准、第 10 步三项、"
            "原始单位按波动三分位；只写文件",
            base.CLOCK_TRAIN,
        )
    began = time.strftime("%Y-%m-%d %H:%M:%S")
    mk = stage_c.market(panel.build())
    payload = stage_c.spy_events(mk)
    assert payload == json.loads(
        (stage_c.DELIVERABLE / "events.json").read_text()
    ), "events differ from the file"
    inputs = {
        "m1": {(lb, k): load_fit(real.OUT, "m1", lb, k) for lb, k in CELLS},
        "m2": {(lb, k): load_fit(real.OUT, "m2", lb, k) for lb, k in CELLS},
        "m1_raw": {(lb, k): load_fit(real.OUT_RAW, "m1", lb, k) for lb, k in CELLS},
        "g52": stage_c.g52_weights(mk),
        "events": payload,
        "calibration": pd.read_csv(ADD / "gate_calibration.csv"),
        "stage": {
            "books": pd.read_csv(stage_c.STAGE / "books.csv"),
            "lo_books": pd.read_csv(stage_c.STAGE / "lo_books.csv"),
        },
    }
    read_add(mk, inputs, ADD, OUT)
    meta = {"commit": head, "began": began, "ended": time.strftime("%Y-%m-%d %H:%M:%S")}
    (ADD / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
    print(f"stage_c_add run: tables written to {ADD.relative_to(real.ROOT)}")


# --- the DX79 page: the four items as extra tables of both run folders ---

TABLES = ("gate.csv", "matched.csv", "step10.csv", "slow_falls.csv", "raw_units.csv")
STAT_NAMES = {"sharpe": "夏普（扣成本，同组合表）", "timing": "择时项（Lo，年化，未扣成本）"}
GROUP_NAMES = {"low": "低波动", "mid": "中波动", "high": "高波动", "all": "全部"}
UNIT_NAMES = {"sigma": "σ 单位（主拟合）", "raw": "原始单位（不除 σ）"}


def add_tables(label: str, tables: dict) -> list:
    """This label's tables of the four items as the page's ``extra_tables``, each with its plain-words note (DX85)."""
    fmt, pct, num = stage_c.fmt, stage_c.pct, stage_c.num

    def pct2(v: float) -> str:
        return fmt(v, ".2%")

    def show(stat: str, v: float) -> str:
        return num(v) if stat == "sharpe" else fmt(v, ".3%")

    g = tables["gate.csv"].query("label == @label")
    gate = pd.DataFrame(
        [
            {
                "模型": outputs.MODELS[r["model"]],
                "统计量": STAT_NAMES[st],
                "真实值": show(st, r[st]),
                "移位 500 次：5% / 50% / 95%": " / ".join(
                    show(st, r[f"{st}_null_{q}"]) for q in ("p05", "p50", "p95")
                ),
                "真实值的分位": pct(r[f"{st}_pct"]),
                "校准 200 次：低于 5% / 高于 95%（容差各 2%–9%）": f"{pct(r[f'{st}_cal_below_5'])} / "
                f"{pct(r[f'{st}_cal_above_95'])}",
                "状态": r[f"{st}_status"],
            }
            for _, r in g.iterrows()
            for st in ("sharpe", "timing")
        ]
    )
    m = tables["matched.csv"].query("label == @label")
    mod, mat = (m[m["which"] == w].set_index("book") for w in ("model", "matched"))
    matched_t = pd.DataFrame(
        [
            {
                "组合": stage_c.book_name(b),
                "模型组合：夏普 / 最大回撤 / Calmar / β": f"{num(a['sharpe'])} / {pct(a['max_drawdown'])} / "
                f"{num(a['calmar'])} / {num(a['beta'])}",
                "同 β 的 SPY + 现金：夏普 / 最大回撤 / Calmar": f"{num(a['base_sharpe'])} / "
                f"{pct(a['base_max_drawdown'])} / {num(a['base_calmar'])}",
                "等敞口（G49 §13）：k / SPY 头寸 b": f"{num(z['k'])} / {num(z['spy_weight'])}",
                "等敞口：夏普 / 最大回撤 / Calmar": f"{num(z['sharpe'])} / {pct(z['max_drawdown'])} / "
                f"{num(z['calmar'])}",
                "等敞口：ES99 / SPY 最差 5% 日的平均": f"{pct2(z['es99'])} / {pct2(z['spy_worst5_mean'])}",
                "配好后：平均总敞口 / β（模型组合的）": f"{num(z['avg_gross'])}（{num(a['avg_gross'])}）/ "
                f"{num(z['beta'])}（{num(a['beta'])}）",
            }
            for b in mod.index
            for a, z in [(mod.loc[b], mat.loc[b])]
        ]
    )
    s10 = tables["step10.csv"].query("label == @label")
    step = pd.DataFrame(
        {
            "组合": s10["book"].map(stage_c.book_name).to_numpy(),
            "最大回撤": s10["max_drawdown"].map(pct).to_numpy(),
            "独立正态路径里回撤更深的占比（对平静基准）": s10["normal_deeper_share"].map(pct).to_numpy(),
            "正态路径的回撤：中位数 / 5% 分位": [
                f"{pct(a)} / {pct(b)}"
                for a, b in zip(s10["normal_mdd_p50"], s10["normal_mdd_p05"])
            ],
            "VaR99：实际 / 正态（比）": [
                f"{pct2(a)} / {pct2(b)}（{num(c)}）"
                for a, b, c in zip(
                    s10["var99"], s10["var99_normal"], s10["var99_ratio"]
                )
            ],
            "ES99：实际 / 正态（比）": [
                f"{pct2(a)} / {pct2(b)}（{num(c)}）"
                for a, b, c in zip(s10["es99"], s10["es99_normal"], s10["es99_ratio"])
            ],
        }
    )
    sf = tables["slow_falls.csv"].query("label == @label")
    falls = pd.DataFrame(
        [
            {
                "组合": stage_c.book_name(b),
                **{
                    f"{r['peak']} → {r['trough']}（{r['sessions']} 日，SPY {pct(r['spy_return'])}）": (
                        "未转负"
                        if r["never_negative"]
                        else pct(r["done_when_net_negative"])
                    )
                    for _, r in rows.iterrows()
                },
            }
            for b, rows in sf.groupby("book", sort=False)
        ]
    )
    u = tables["raw_units.csv"].query("label == @label")
    units = pd.DataFrame(
        {
            "特征单位": u["units"].map(UNIT_NAMES).to_numpy(),
            "模型": u["model"].map(outputs.MODELS).to_numpy(),
            "组": [
                f"{GROUP_NAMES[g_]}（{n} 只，σ {pct(a)}–{pct(b)}）"
                for g_, n, a, b in zip(
                    u["group"], u["etfs"], u["sigma_min"], u["sigma_max"]
                )
            ],
            "ETF × 年 AUC（描述）": u["auc_within_year"]
            .map(lambda v: fmt(v, ".4f"))
            .to_numpy(),
            "平均总敞口份额": u["exposure_share"].map(pct).to_numpy(),
            "成本前盈亏（年化）": u["pnl_before_cost"].map(pct2).to_numpy(),
            "盈亏份额": u["pnl_share"].map(pct).to_numpy(),
        }
    )
    out = [
        {
            "file": "gate_shift.csv",
            "frame": gate,
            "title": "模型二的随机下注门（研究主管 12:08 定，PP-098）：大小循环移位 500 次",
            "note": "问的是模型二定的大小，是不是比“同一批大小换个排法”好。每只 ETF × 方向内把大小序列整体循环移位至少"
            " 21 个信号：大小在时间上的聚集原样保留，只拆开“哪天下多大”与之后收益的对应。分位接近 50% 说明这样排大小与随机"
            "排无异。用前校准（没有真实结果）：翻转世界里造按月聚集、与收益无关的大小，200 次里落在零分布 5% 以下、95% "
            "以上的比例应各在 2%–9%；不在内的标“未校准（PP-098）”，分位照样列出，不进任何结论。",
        },
        {
            "file": "matched_baselines.csv",
            "frame": matched_t,
            "title": "敞口与 β 都配平的两个基准（扣成本，每周成交，2006–2021）",
            "note": "两个基准都问“同样的市场暴露，不用模型能拿到多少”。同 β 的 SPY + 现金只配 β；等敞口（G49 §13）把等风险、"
            "只做多的全部 ETF 整条乘 k，使平均总敞口与模型组合相同，再加常数 SPY 头寸 b = β模型 − k·β等风险 把 β 配平"
            "（b 为负即做空 SPY，照付融券费），所以加 b 之后的总敞口会与模型组合略有不同，表中一并列出。",
        },
        {
            "file": "step10_normal.csv",
            "frame": step,
            "title": "第 10 步：最大回撤与 VaR / ES 对同均值、同波动的正态（独立同分布，没有波动聚集）",
            "note": "正态路径是独立同分布的日收益（10,000 条，各组合共用同一组随机数），没有波动聚集，所以占比读作"
            "“对一个平静的基准”：占比越小，真实回撤在平静世界里越少见。VaR99 / ES99 是最差 1% 的日亏损（取正）；"
            "比大于 1 说明尾部比同均值、同波动的正态厚。",
        },
        {
            "file": "slow_falls.csv",
            "frame": falls,
            "title": "第 10 步：慢跌段（SPY 高点到低点超过 63 个交易日）里，净敞口第一次转负时跌幅已完成多少",
            "note": "净敞口 = 持仓权重之和（多减空）。百分比越小说明组合越早转成净空；高点当天已为负记 0%，整段没转负记"
            "“未转负”。只描述，不设线。",
        },
        {
            "file": "raw_units.csv",
            "frame": units,
            "title": "原始单位（不除 σ）与 σ 单位并排：按 2006–2021 年化 σ 中位数分三组",
            "note": "σ 单位的特征把每只 ETF 的动量等除以它自己的波动，高波动和低波动的 ETF 放在同一把尺子上；原始单位不除。"
            "看模型一等大小组合的敞口和成本前盈亏落在哪一组：两种单位下份额若差不多，除以 σ 这一步对组合影响不大。"
            "组合总盈亏接近 0 时份额会很大或为负，只看方向。AUC 只作描述（DX87）。",
        },
    ]
    return [t for t in out if len(t["frame"])]  # no slow fall in the window: no table


def page(folder: str | None = None, add: str | None = None) -> None:
    """The four items' tables into both run folders of the DX79 page (``extra_tables``), from the saved tables;
    entries of the same file are replaced, every other entry kept. The builder's validate and build run after it.
    """
    root = Path(folder) if folder else stage_c.DELIVERABLE
    source = Path(add) if add else ADD
    tables = {n: pd.read_csv(source / n) for n in TABLES}
    for label in base.LABELS:
        run_dir = root / outputs.RUNS[label]
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        new = add_tables(label, tables)
        for t in new:
            t["frame"].to_csv(run_dir / t["file"], index=False)
        names = {t["file"] for t in new}
        meta["extra_tables"] = [
            x for x in meta["extra_tables"] if x["file"] not in names
        ] + [{k: t[k] for k in ("file", "title", "note")} for t in new]
        (run_dir / "run.json").write_text(outputs.dump(meta), encoding="utf-8")
    print(
        f"stage_c_add page: {len(TABLES)} tables in each run folder under {root.name}"
    )


# --- selftest ---


class _Groups(SizedBook):
    """Only the gate's groups, for the shift checks."""

    def __init__(self, sizes: list):
        self.sizes = np.asarray(sizes)
        self.starts = np.r_[0, np.cumsum(self.sizes)[:-1]]
        self.gid = np.repeat(np.arange(len(sizes)), sizes)
        self.local = np.arange(self.sizes.sum()) - self.starts[self.gid]
        m = self.sizes
        self.lo = np.where(m > 2 * MIN_MOVE, MIN_MOVE, np.where(m > 1, 1, 0))
        self.hi = np.where(m > 2 * MIN_MOVE, m - MIN_MOVE, np.where(m > 1, m - 1, 0))


def selftest() -> None:
    """On made-up data: the fee equals ``stage_c.commission``; the fast book equals stage C's m1m2 book, its account
    Sharpe and Lo timing; every shift is a rotation inside the bounds; the clustered sizes keep each group's
    multiset with heads months on top; the calibration's pool path; the tables of all four items end to end.
    """
    built = items.made_up_built(n=1500, k=10)
    data = built["data"]
    cal = data["tr"].index
    data["rf"] = pd.Series(0.00008, index=cal)
    data.update(base.derive(data["tr"], data["rf"]))
    data["close"] = data["tr"]
    keep = stage_c.FIRST
    stage_c.FIRST = cal[-1].year - 2
    try:
        mk = stage_c.market(built)
        s = mk["start"]
        rng = np.random.default_rng(89)
        fake = stage_c.made_up_inputs(mk, rng)
        held = rng.normal(0, 0.05, (len(cal), len(mk["tickers"]))) * mk["eligible"]
        h = held[s:-1]
        trade = np.abs(np.diff(h, axis=0, prepend=np.zeros((1, h.shape[1]))))
        assert np.array_equal(
            fee(trade, mk["price"][s:-1]), stage_c.commission(held, mk["price"], s)
        )
        x = excess(mk)
        books = {}
        for label, kind in CELLS:
            ev, s2 = fake["m1"][label, kind], fake["m2"][label, kind]
            e, size = cell_inputs(ev, s2)
            book = SizedBook(e, mk)
            z = size[book.order]
            got, *_ = stage_c.model_books(ev, s2, kind, mk)
            ref = got[f"m1m2_{kind}"]
            assert np.allclose(book.held(z), ref[s:-1], rtol=0, atol=1e-14)
            sharpe, timing = book.stats(z, x, x.mean(axis=0))
            acc = stage_c.account(ref, mk)
            assert abs(sharpe - tail.sharpe(acc["total"] - mk["rf"][s + 1 :])) < 1e-9
            assert abs(timing - outputs.lo_split(ref[s:-1], x)[1].sum()) < 1e-12
            # the clustered sizes: each group's multiset, heads months on top
            made = book.clustered(z, np.random.default_rng(1))
            coin = np.random.default_rng(1).integers(0, 2, book.months)[book.month]
            for g in range(len(book.sizes)):
                at = book.gid == g
                assert np.array_equal(np.sort(made[at]), np.sort(z[at]))
                if coin[at].min() == 0 and coin[at].max() == 1:
                    assert (
                        made[at][coin[at] == 0].max() <= made[at][coin[at] == 1].min()
                    )
            books[label, kind] = (book, z)
        # shifts: rotations within the bounds
        grp = _Groups([1, 2, 5, 42, 43, 44, 100])
        size = np.random.default_rng(2).random(grp.sizes.sum())
        ks = grp.offsets(np.random.default_rng(3), 4000)
        for k in ks[:200]:
            moved = grp.shifted(size, k)
            for g, n in enumerate(grp.sizes):
                a, b = grp.starts[g], grp.starts[g] + n
                assert np.array_equal(moved[a:b], np.roll(size[a:b], -k[g]))
        lo, hi = ks.min(axis=0), ks.max(axis=0)
        assert list(lo) == [0, 1, 1, 1, 21, 21, 21] and list(hi) == [
            0,
            1,
            4,
            41,
            22,
            23,
            79,
        ], (lo, hi)
        assert percentile(1.0, np.array([0.0, 1.0, 2.0, 3.0])) == 0.375
        # the calibration's pool path, small
        draws, summary = calibration_runs(
            books, x, 2, reps=3, draws=20, log=lambda *_: None
        )
        assert (
            len(draws) == len(CELLS) * 3 * 21
            and summary[["pct_sharpe", "pct_timing"]].stack().between(0, 1).all()
        )
        table = calibration_table(summary)
        sp = spread(draws)
        assert len(sp) == 2 * len(CELLS) and (sp["shift_sd_within"] > 0).all()
        assert len(table) == 2 * len(CELLS) and set(table["status"]) <= {
            CALIBRATED,
            UNCALIBRATED,
        }
        # step 10's parts
        r = np.random.default_rng(4).normal(0.0003, 0.01, 200_000)
        t = tail_ratios(r)
        assert abs(t["var99_ratio"] - 1) < 0.03 and abs(t["es99_ratio"] - 1) < 0.03, t
        assert drawdown(np.array([0.1, -0.5, 0.2]))[0] == -0.5
        days = pd.bdate_range("2020-01-01", periods=6)
        close = pd.Series([100.0, 90, 80, 70, 60, 50], index=days)
        net = pd.Series([0.2, 0.1, -0.1, 0.3, -0.2, 0.1], index=days)
        assert fall_done(net, close, days[0], days[-1]) == 0.4
        assert np.isnan(fall_done(net.abs(), close, days[0], days[-1]))
        assert fall_done(-net.abs(), close, days[0], days[-1]) == 0.0
        # all four items end to end; the raw-unit fit stands in as model one's probabilities with noise
        raw = {}
        for c, f in fake["m1"].items():
            g = f.copy()
            noise = np.random.default_rng(5).normal(0, 0.02, (len(g), 3))
            p = np.clip(g[stage_c.PROB].to_numpy(float) + noise, 1e-3, None)
            g[stage_c.PROB] = p / p.sum(axis=1, keepdims=True)
            raw[c] = g
        n_ = len(mk["tickers"])
        g52 = np.zeros((len(cal), n_))
        g52[s:] = np.sign(rng.normal(size=(len(cal) - s, n_))) / n_
        events = stage_c.spy_events(mk)
        slow_one = {  # a made-up slow fall, so the slow-fall table is written
            "id": 99,
            "peak": str(cal[s + 10].date()),
            "trough": str(cal[s + 90].date()),
            "sessions": 80,
            "spy_return": -0.1,
        }
        events = {**events, "events": [*events["events"], slow_one]}
        inputs = {
            "m1": fake["m1"],
            "m2": fake["m2"],
            "m1_raw": raw,
            "g52": g52 * mk["eligible"],
            "events": events,
            "calibration": table,
            "stage": None,
        }
        with tempfile.TemporaryDirectory() as tmp:
            t = read_add(mk, inputs, Path(tmp) / "add", Path(tmp) / "out")
            gate = t["gate.csv"]
            assert (
                len(gate) == len(CELLS)
                and gate[["sharpe_pct", "timing_pct"]].stack().between(0, 1).all()
            )
            m = t["matched.csv"].query("which == 'matched'")
            model = t["matched.csv"].query("which == 'model'")
            assert len(m) == 2 * len(CELLS)
            assert np.allclose(m["beta_target"], model["beta"]) and np.allclose(
                m["spy_weight"], m["beta_target"] - m["k"] * m["beta_er"]
            )
            assert (m["beta"] - m["beta_target"]).abs().max() < 0.05, m[
                ["beta", "beta_target"]
            ]
            u = t["raw_units.csv"]
            assert len(u) == 2 * len(CELLS) * 4
            for _, g in u[u["group"] != "all"].groupby(["units", "label", "model"]):
                assert (
                    abs(g["exposure_share"].sum() - 1) < 1e-12
                    and abs(g["pnl_share"].sum() - 1) < 1e-9
                )
            assert list(u.query("group != 'all'")["etfs"].iloc[:3]) == [4, 3, 3]
            assert len(t["step10.csv"]) == len(base.LABELS) * (
                2 * len(real.KINDS) + len(NO_MODEL)
            )
            assert (Path(tmp) / "out" / "gate_draws.parquet").exists()
            # the page's tables: added beside the run folders' own entries, the same file replaced on a rerun
            for label in base.LABELS:
                run_dir = Path(tmp) / "page" / outputs.RUNS[label]
                run_dir.mkdir(parents=True)
                kept = {"file": "lo_books.csv", "title": "t", "note": "n"}
                (run_dir / "run.json").write_text(
                    outputs.dump({"extra_tables": [kept]})
                )
            for _ in range(2):
                page(str(Path(tmp) / "page"), str(Path(tmp) / "add"))
            for label in base.LABELS:
                run_dir = Path(tmp) / "page" / outputs.RUNS[label]
                listed = json.loads((run_dir / "run.json").read_text())["extra_tables"]
                made = add_tables(
                    label, {n: pd.read_csv(Path(tmp) / "add" / n) for n in TABLES}
                )
                assert [x["file"] for x in listed] == ["lo_books.csv"] + [
                    t["file"] for t in made
                ]
                assert len(made) == len(TABLES)
                assert (
                    add_tables(
                        label,
                        {
                            **{n: pd.read_csv(Path(tmp) / "add" / n) for n in TABLES},
                            "slow_falls.csv": pd.DataFrame(columns=FALL_COLUMNS),
                        },
                    )[-1]["file"]
                    == "raw_units.csv"
                )
                for x in listed[1:]:
                    assert len(pd.read_csv(run_dir / x["file"])) > 0, x["file"]
    finally:
        stage_c.FIRST = keep
    print("stage_c_add selftest ok")


if __name__ == "__main__":
    {
        "selftest": selftest,
        "calibrate": calibrate,
        "diagnose": diagnose,
        "run": run,
        "page": page,
    }[sys.argv[1]](*sys.argv[2:])
