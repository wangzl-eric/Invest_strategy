"""Second, independent program for the IDEA-120 plan (market state read at every close).

Written from eda_plan.md only. Arguments: known | table | write.
Nothing here ever prints a price, a return or anything summed from returns.
"""

import math
import sys

import numpy as np
import pandas as pd

TICKERS = ["SPY", "IEF", "GLD", "GSG", "HYG"]
EARLIEST = pd.Timestamp("1993-01-01")
LATEST = pd.Timestamp("2025-09-30")
PERIOD_START = pd.Timestamp("2006-08-01")
PERIOD_END = pd.Timestamp("2021-12-31")

CLOCKS = ["fast", "slow"]
HALF_LIFE = {"fast": 15, "slow": 87}
BAD_AT = {"fast": 1.79, "slow": 0.60}
LEGS = ["shares", "treasuries"]
OWN = {"shares": "SPY", "treasuries": "IEF"}
WITNESSES = {
    "shares": {"SPY": 1, "HYG": 1, "GSG": 1},
    "treasuries": {"IEF": 1, "GLD": 1, "GSG": -1},
}
MIX = {"shares": 0.6, "treasuries": 0.4}

SPAN = 36
CORR_WINDOW = 250
CORR_MIN = 120
WITNESS_AFTER = 120
BAND = 0.125
COST = 0.0002
LOAN_EXTRA = 0.015 / 252.0


# ----------------------------------------------------------------- data


def load(start="1993-01-01", end="2021-12-31"):
    """Prices of the five funds and the bill rate of a session, on SPY's sessions."""
    if pd.Timestamp(start) < EARLIEST:
        raise ValueError(f"refused: start {start} is before 1993-01-01")
    if pd.Timestamp(end) > LATEST:
        raise ValueError(f"refused: end {end} is after 2025-09-30")

    from knowledge.shared.eda.data import load_cash, load_etf_panel

    panel = load_etf_panel(TICKERS, start=start, clock=end)
    spy_close = panel["close"]["SPY"]
    days = pd.DatetimeIndex(spy_close.index[spy_close.notna()])

    ret, level, opens = {}, {}, {}
    for name in TICKERS:
        close = panel["close"][name].reindex(days)
        open_ = panel["open"][name].reindex(days)
        r = panel["ret"][name].reindex(days)
        first = close.first_valid_index()
        if first is None:
            raise RuntimeError(f"stop: witness {name} has no price at all")
        from_first = days >= first
        after_first = days > first
        for what, series, where in (
            ("close", close, from_first),
            ("open", open_, from_first),
            ("return", r, after_first),
        ):
            if series[where].isna().any():
                raise RuntimeError(
                    f"stop: witness {name} lacks a {what} on a session after its first"
                )
        r = r.where(after_first)
        tr = (1.0 + r.fillna(0.0)).cumprod().where(from_first)
        ret[name] = r
        level[name] = tr
        opens[name] = open_ * tr / close

    cash = load_cash(days, clock=end).reindex(days)
    if cash.isna().any():
        raise RuntimeError("stop: the bill rate is blank on a session")

    return {
        "days": days,
        "ret": pd.DataFrame(ret, index=days),
        "close": pd.DataFrame(level, index=days),
        "open": pd.DataFrame(opens, index=days),
        "cash": cash,
    }


# ----------------------------------------------------------------- steps A to D


def readings(ret, cash):
    """Step A. Returns the readings y and the 36-session sigma at each close."""
    sigma = ret.ewm(span=SPAN, min_periods=SPAN).std()
    y = ret.sub(cash, axis=0) / sigma.shift(1)
    return y, sigma


def gain(half_life):
    return 1.0 - 2.0 ** (-1.0 / half_life)


def clock(values, half_life):
    """Step B. m is 0 before the first reading."""
    k = gain(half_life)
    m = 0.0
    started = False
    out = []
    for v in values:
        if math.isnan(v):
            if started:
                raise RuntimeError("stop: a reading is missing after the first one")
        else:
            started = True
            m = (1.0 - k) * m + k * v
        out.append(m)
    return np.array(out)


def one_state(ms, signs, rho, k):
    """Step C on one session: (Z, a, unit)."""
    n = len(signs)
    a = 0.0
    for i in range(n):
        a += signs[i] * ms[i]
    a = a / n
    total = 0.0
    for i in range(n):
        for j in range(n):
            total += signs[i] * signs[j] * rho[i][j]
    unit = math.sqrt(k / (2.0 - k) * total / (n * n))
    return a / unit, a, unit


def state_series(y, signs_by_name, own, half_life=HALF_LIFE):
    """Z of each clock on every session, for one list of witnesses."""
    names = list(signs_by_name)
    values = y[names].to_numpy(dtype=float)
    have = ~np.isnan(values)
    seen = np.cumsum(have, axis=0)
    ms = {}
    for c in CLOCKS:
        ms[c] = np.column_stack(
            [clock(values[:, i], half_life[c]) for i in range(len(names))]
        )

    n_days = len(y.index)
    z = {c: np.full(n_days, np.nan) for c in CLOCKS}
    own_column = names.index(own)
    for t in range(1, n_days):
        active = [i for i in range(len(names)) if seen[t - 1, i] >= WITNESS_AFTER]
        if own_column not in active:
            continue
        lo = max(0, t - CORR_WINDOW)
        rho = [[1.0] * len(active) for _ in active]
        for a in range(len(active)):
            for b in range(a + 1, len(active)):
                i, j = active[a], active[b]
                both = have[lo:t, i] & have[lo:t, j]
                if both.sum() < CORR_MIN:
                    raise RuntimeError(
                        "stop: fewer than 120 common readings for a pair"
                    )
                r = float(
                    np.corrcoef(values[lo:t, i][both], values[lo:t, j][both])[0, 1]
                )
                rho[a][b] = r
                rho[b][a] = r
        signs = [signs_by_name[names[i]] for i in active]
        for c in CLOCKS:
            z[c][t] = one_state(
                [ms[c][t, i] for i in active], signs, rho, gain(half_life[c])
            )[0]
    return {c: pd.Series(z[c], index=y.index) for c in CLOCKS}


def switch(z_values, c):
    """Step D: 1 good, 0 bad, blank before the first Z."""
    good = True
    started = False
    out = []
    for z in z_values:
        if math.isnan(z):
            if started:
                raise RuntimeError("stop: Z is missing after the switch has started")
            out.append(np.nan)
            continue
        started = True
        if good and z <= -c:
            good = False
        elif (not good) and z >= 0.0:
            good = True
        out.append(1.0 if good else 0.0)
    return np.array(out)


def fraction(fast_good, slow_good):
    return 0.5 * fast_good + 0.5 * slow_good


# ----------------------------------------------------------------- month ends, size, books


def exchange_calendar(first, last):
    """NYSE sessions from first to at least the end of the month of last."""
    import exchange_calendars as xcals

    end = last + pd.offsets.MonthEnd(0) + pd.Timedelta(days=45)
    cal = xcals.get_calendar("XNYS", start="1993-01-01", end=end.strftime("%Y-%m-%d"))
    days = pd.DatetimeIndex(cal.sessions)
    if days.tz is not None:
        days = days.tz_localize(None)
    return days[(days >= first) & (days <= end)]


def month_end_flags(days):
    cal = exchange_calendar(days[0], days[-1])
    ends = pd.Series(cal, index=cal).groupby(cal.to_period("M")).max()
    ends = pd.DatetimeIndex(ends.to_numpy())
    wanted = ends[(ends >= days[0]) & (ends <= days[-1])]
    if len(wanted.difference(days)):
        raise RuntimeError("stop: an exchange month end is not among SPY's sessions")
    if len(days.difference(cal)):
        print(
            f"note: {len(days.difference(cal))} SPY sessions are not in the exchange calendar"
        )
    return np.array(days.isin(ends))


def common_size(ret, month_end):
    """L as it stands after each close (read at month ends, carried until the next)."""
    mix = 0.6 * ret["SPY"] + 0.4 * ret["IEF"]
    vol = (mix.rolling(252, min_periods=252).std() * math.sqrt(252)).to_numpy()
    held = np.nan
    out = []
    for t in range(len(vol)):
        if month_end[t]:
            held = np.nan if math.isnan(vol[t]) else min(0.10 / vol[t], 1.5)
        out.append(held)
    return np.array(out)


def targets(size, f_shares, f_treasuries):
    return [MIX["shares"] * size * f_shares, MIX["treasuries"] * size * f_treasuries]


def should_trade(size_read, f_now, f_before, weight, target):
    if size_read:
        return True
    if f_now != f_before:
        return True
    return abs(weight - target) > BAND


def one_session(units, cash, open_px, close_px, target, trade, bill, cost=COST):
    """One session of a book: trade at the open, interest on the cash of the close before,
    mark at the close. Returns units, cash, value at the close, fills, sizes over open value,
    cost paid.
    """
    value_open = cash
    for i in range(2):
        value_open += units[i] * open_px[i]
    interest = cash * bill if cash >= 0 else cash * (bill + LOAN_EXTRA)
    units = list(units)
    filled = [False, False]
    size = [0.0, 0.0]
    paid = 0.0
    for i in range(2):
        if not trade[i]:
            continue
        wanted = target[i] * value_open
        amount = wanted - units[i] * open_px[i]
        if abs(amount) <= 1e-12:
            continue
        cash -= amount + cost * abs(amount)
        paid += cost * abs(amount)
        units[i] = wanted / open_px[i]
        filled[i] = True
        size[i] = amount / value_open
    cash += interest
    value_close = cash
    for i in range(2):
        value_close += units[i] * close_px[i]
    return units, cash, value_close, filled, size, paid


def run_book(
    f_shares,
    f_treasuries,
    size,
    month_end,
    opens,
    closes,
    bills,
    i0,
    i1,
    cost=COST,
    into_treasuries=False,
):
    """Sessions i0..i1. The book is all cash at the close of i0 - 1.

    ``into_treasuries``: the shares sold go into Treasuries instead of bills.
    """
    f = [f_shares, f_treasuries]
    # what a change of is a turned switch, for each of the two legs
    share = list(f)
    if into_treasuries:
        share[1] = MIX["treasuries"] * f_treasuries + MIX["shares"] * (1 - f_shares)
    units = [0.0, 0.0]
    cash = 1.0
    value = 1.0
    weight = [0.0, 0.0]
    rows = []
    for t in range(i0, i1 + 1):
        d = t - 1
        target = targets(size[d], f[0][d], f[1][d])
        if into_treasuries:
            target[1] += MIX["shares"] * size[d] * (1 - f[0][d])
        if any(math.isnan(x) for x in target):
            raise RuntimeError("stop: a target is blank inside the period")
        trade = []
        for leg in range(2):
            trade.append(
                should_trade(
                    bool(month_end[d]) or d == i0 - 1,
                    share[leg][d],
                    share[leg][d - 1],
                    weight[leg],
                    target[leg],
                )
            )
        units, cash, new_value, filled, _, paid = one_session(
            units, cash, opens[t], closes[t], target, trade, bills[t], cost
        )
        weight = [units[leg] * closes[t][leg] / new_value for leg in range(2)]
        day = (new_value / value - 1.0, paid / value)
        rows.append((weight[0], weight[1], filled[0], filled[1], *day))
        value = new_value
    columns = ["w_spy", "w_ief", "t_spy", "t_ief", "ret", "cost"]
    return pd.DataFrame(rows, columns=columns)


def held_from_month_end(f, month_end):
    held = np.nan
    out = []
    for t in range(len(f)):
        if month_end[t]:
            held = f[t]
        out.append(held)
    return np.array(out)


def book_of(data, out, fs, cost=COST, into_treasuries=False):
    """One book of ``build``'s output from its f of the two legs."""
    return run_book(
        fs["shares"],
        fs["treasuries"],
        out["size"],
        out["month_end"],
        data["open"][["SPY", "IEF"]].to_numpy(),
        data["close"][["SPY", "IEF"]].to_numpy(),
        data["cash"].to_numpy(),
        out["i0"],
        out["i1"],
        cost,
        into_treasuries,
    )


def build(data, with_mixes=True, half_life=HALF_LIFE, bad_at=BAD_AT):
    """Everything from the data: Z, switches, f, L, targets and the books."""
    days = data["days"]
    y, sigma = readings(data["ret"], data["cash"])

    z = {}
    sw = {}
    for step in (2, 3):
        for leg in LEGS:
            signs = {OWN[leg]: 1} if step == 2 else WITNESSES[leg]
            by_clock = state_series(y, signs, OWN[leg], half_life)
            for c in CLOCKS:
                key = f"step {step}, {leg} {c}"
                z[key] = by_clock[c]
                sw[key] = pd.Series(
                    switch(by_clock[c].to_numpy(), bad_at[c]), index=days
                )

    month_end = month_end_flags(days)
    size = common_size(data["ret"], month_end)

    f = {"1": {leg: np.ones(len(days)) for leg in LEGS}}
    for step in (2, 3):
        f[str(step)] = {
            leg: fraction(
                sw[f"step {step}, {leg} fast"].to_numpy(),
                sw[f"step {step}, {leg} slow"].to_numpy(),
            )
            for leg in LEGS
        }
    f["2m"] = {leg: held_from_month_end(f["2"][leg], month_end) for leg in LEGS}

    in_period = np.array((days >= PERIOD_START) & (days <= PERIOD_END))
    where = np.flatnonzero(in_period)
    i0, i1 = int(where[0]), int(where[-1])

    out = {
        "days": days,
        "y": y,
        "z": pd.DataFrame(z),
        "switch": pd.DataFrame(sw),
        "f": f,
        "size": size,
        "month_end": month_end,
        "in_period": in_period,
        "i0": i0,
        "i1": i1,
    }

    fs = {name: f[name] for name in ("1", "2", "2m", "3")}

    if with_mixes:
        noisy = {}
        for leg in LEGS:
            s = sigma[OWN[leg]]
            median = s.rolling(250, min_periods=120).median()
            noisy[leg] = np.array(s > median)
        for name in ("2", "2m", "3"):
            fixed = {}
            matched = {}
            for leg in LEGS:
                series = f[name][leg]
                fixed[leg] = np.full(len(days), series[in_period].mean())
                on_noisy = series[in_period & noisy[leg]].mean()
                on_calm = series[in_period & ~noisy[leg]].mean()
                matched[leg] = np.where(noisy[leg], on_noisy, on_calm)
            fs[f"fixed {name}"] = fixed
            fs[f"noise {name}"] = matched

    out["fs"] = fs
    out["books"] = {name: book_of(data, out, legs) for name, legs in fs.items()}
    return out


# ----------------------------------------------------------------- known answers


def made_up_data():
    days = exchange_calendar(pd.Timestamp("2003-01-01"), pd.Timestamp("2012-12-31"))
    days = days[days <= pd.Timestamp("2012-12-31")]
    rng = np.random.default_rng(7)
    n = len(days)
    common = rng.standard_normal(n)
    first_row = {"SPY": 0, "IEF": 0, "GLD": 300, "GSG": 600, "HYG": 700}
    ret, level, opens = {}, {}, {}
    for name in TICKERS:
        r = 0.008 * common + 0.008 * rng.standard_normal(n)
        r[: first_row[name] + 1] = np.nan
        tr = np.cumprod(1.0 + np.nan_to_num(r))
        tr[: first_row[name]] = np.nan
        ret[name] = r
        level[name] = tr
        opens[name] = tr * (1.0 + 0.003 * rng.standard_normal(n))
    return {
        "days": days,
        "ret": pd.DataFrame(ret, index=days),
        "close": pd.DataFrame(level, index=days),
        "open": pd.DataFrame(opens, index=days),
        "cash": pd.Series(0.0001, index=days),
    }


def cut_data(data, last_row):
    out = {"days": data["days"][: last_row + 1]}
    for key in ("ret", "close", "open", "cash"):
        out[key] = data[key].iloc[: last_row + 1]
    return out


def same(a, b):
    return np.array_equal(
        np.asarray(a, dtype=float), np.asarray(b, dtype=float), equal_nan=True
    )


def no_look_ahead():
    data = made_up_data()
    whole = build(data, with_mixes=False)
    days = data["days"]
    ends = np.flatnonzero(whole["month_end"])
    cuts = [
        int(ends[ends > whole["i0"] + 300][0]),  # a month end
        int(days.searchsorted(pd.Timestamp("2008-10-15"))),  # mid month
        int(days.searchsorted(pd.Timestamp("2011-03-09"))),
    ]
    good = True
    for cut in cuts:
        short = build(cut_data(data, cut), with_mixes=False)
        n = cut + 1
        good &= same(short["z"], whole["z"].iloc[:n])
        good &= same(short["switch"], whole["switch"].iloc[:n])
        good &= same(short["size"], whole["size"][:n])
        for name in ("1", "2", "2m", "3"):
            for leg in LEGS:
                good &= same(short["f"][name][leg], whole["f"][name][leg][:n])
            for t in range(n):
                a = targets(
                    short["size"][t],
                    short["f"][name]["shares"][t],
                    short["f"][name]["treasuries"][t],
                )
                b = targets(
                    whole["size"][t],
                    whole["f"][name]["shares"][t],
                    whole["f"][name]["treasuries"][t],
                )
                good &= same(a, b)
            rows = cut - whole["i0"] + 1
            good &= same(short["books"][name], whole["books"][name].iloc[:rows])
    turned = int((whole["switch"].diff() == -1).to_numpy().sum())
    return (
        good and turned > 0,
        f"{len(cuts)} cuts, identical={good}, made-up bad turns={turned}",
    )


def kalman_weights(half_life, rho=0.4767):
    k = gain(half_life)
    noise = np.full((3, 3), rho)
    np.fill_diagonal(noise, 1.0)
    h = np.ones((3, 1))
    v = (h.T @ noise @ h).item() / 9.0
    q = v * k * k / (1.0 - k)
    p = 1.0
    weights = None
    for _ in range(20000):
        prior = p + q
        weights = (prior * h.T) @ np.linalg.inv(prior * (h @ h.T) + noise)
        p = float((1.0 - (weights @ h).item()) * prior)
    return weights.ravel(), k


def known_answers():
    results = []

    def report(number, ok, text):
        results.append(bool(ok))
        print(f"{number:>2}. {'PASS' if ok else 'FAIL'}  {text}")

    m = clock([1.0, 0.0, 0.0], 15)
    report(
        1,
        [round(float(x), 6) for x in m] == [0.045158, 0.043119, 0.041172],
        "m = " + ", ".join(f"{x:.6f}" for x in m),
    )

    z15, _, u15 = one_state([-0.30], [1], [[1.0]], gain(15))
    u87 = one_state([-0.30], [1], [[1.0]], gain(87))[2]
    bad = switch([z15], 1.79)[0] == 0.0
    report(
        2,
        round(u15, 6) == 0.151989
        and round(z15, 4) == -1.9738
        and bad
        and round(u87, 6) == 0.063116,
        f"unit15={u15:.6f} Z={z15:.4f} {'bad' if bad else 'good'} unit87={u87:.6f}",
    )

    rho = [[1, 0.68, 0.41], [0.68, 1, 0.34], [0.41, 0.34, 1]]
    z3 = one_state([-0.3, -0.3, -0.3], [1, 1, 1], rho, gain(15))[0]
    report(3, round(z3, 4) == -2.4461, f"Z={z3:.4f}")

    rho = [[1, 0.23, -0.21], [0.23, 1, 0.26], [-0.21, 0.26, 1]]
    z4, a4, _ = one_state([-0.2, -0.1, 0.3], [1, 1, -1], rho, gain(15))
    report(
        4, round(a4, 10) == -0.2 and round(z4, 4) == -2.1536, f"a={a4:.4f} Z={z4:.4f}"
    )

    s = switch([-1.5, -1.8, -0.5, 0.0, -1.0], 1.79)
    words = ["good" if x == 1 else "bad" for x in s]
    report(5, words == ["good", "bad", "bad", "good", "good"], ", ".join(words))

    spy, ief = targets(1.2, fraction(0, 1), fraction(1, 1))
    bills = 1 - spy - ief
    report(
        6,
        abs(spy - 0.36) < 1e-12
        and abs(ief - 0.48) < 1e-12
        and abs(bills - 0.16) < 1e-12,
        f"SPY {spy:.2f}, IEF {ief:.2f}, bills {bills:.2f}",
    )

    _, _, value, _, size, _ = one_session(
        [0.6 / 100, 0.0], 0.4, [98.0, 1.0], [99.0, 1.0], [0.30, 0.0], [True, False], 0.0
    )
    report(
        7,
        round(-size[0], 5) == 0.29514 and round(value, 6) == 0.990966,
        f"sold {-size[0]:.5f} of the open value, close value {value:.6f}",
    )

    left = should_trade(False, 1, 1, 0.57, 0.45)
    moved = should_trade(False, 1, 1, 0.58, 0.45)
    units, *_ = one_session(
        [0.0058, 0.0],
        0.42,
        [100.0, 1.0],
        [100.0, 1.0],
        [0.45, 0.0],
        [moved, False],
        0.0,
    )
    to = units[0] * 100.0 / (0.0058 * 100.0 + 0.42)
    report(
        8,
        (not left) and moved and abs(to - 0.45) < 1e-12,
        f"0.57 trades={left}, 0.58 trades={moved}, to {to:.2f} of the open value",
    )

    rng = np.random.default_rng(3)
    fake = pd.DataFrame({"SPY": rng.standard_normal(500)})
    fake.iloc[:37, 0] = np.nan
    z = state_series(fake, {"SPY": 1}, "SPY")
    exact = True
    for c in CLOCKS:
        k = gain(HALF_LIFE[c])
        direct = clock(fake["SPY"].to_numpy(), HALF_LIFE[c]) / math.sqrt(k / (2.0 - k))
        first = 37 + WITNESS_AFTER
        exact &= bool(np.array_equal(z[c].to_numpy()[first:], direct[first:]))
        exact &= bool(np.isnan(z[c].to_numpy()[:first]).all())
    report(9, exact, f"own trend equals step B over its unit bit for bit: {exact}")

    ok = True
    texts = []
    for h in (15, 87):
        w, k = kalman_weights(h)
        ok &= float(w.max() - w.min()) < 1e-10 and abs(float(w.sum()) - k) < 1e-10
        texts.append(
            f"H={h}: weights {w[0]:.6f} {w[1]:.6f} {w[2]:.6f}, sum {w.sum():.6f}, k {k:.6f}"
        )
    report(10, ok, "; ".join(texts))

    ok, text = no_look_ahead()
    report(11, ok, text)

    refused = []
    for kwargs in ({"start": "1992-12-31"}, {"end": "2025-10-01"}):
        try:
            load(**kwargs)
            refused.append(False)
        except ValueError:
            refused.append(True)
    report(
        12,
        all(refused),
        f"early start refused={refused[0]}, late end refused={refused[1]}",
    )

    print("ALL PASS" if all(results) and len(results) == 12 else "NOT ALL PASS")
    return all(results)


# ----------------------------------------------------------------- outputs


def write(path):
    out = build(load())
    days, i0, i1 = out["days"], out["i0"], out["i1"]
    period = days[i0 : i1 + 1]
    frame = pd.DataFrame(index=period)
    frame.index.name = "date"
    for name in out["switch"].columns:
        frame[name] = out["switch"][name].iloc[i0 : i1 + 1].to_numpy().astype(int)
    # the L that was in force for the trade at this session's open
    frame["L"] = out["size"][i0 - 1 : i1]
    for step in ("1", "2", "2m", "3"):
        b = out["books"][step]
        frame[f"weight SPY step {step}"] = b["w_spy"].to_numpy()
        frame[f"weight IEF step {step}"] = b["w_ief"].to_numpy()
        frame[f"traded SPY step {step}"] = b["t_spy"].to_numpy()
        frame[f"traded IEF step {step}"] = b["t_ief"].to_numpy()
        frame[f"ret step {step}"] = b["ret"].to_numpy()
    for step in ("2", "2m", "3"):
        frame[f"ret fixed mix of step {step}"] = out["books"][f"fixed {step}"][
            "ret"
        ].to_numpy()
        frame[f"ret noise mix of step {step}"] = out["books"][f"noise {step}"][
            "ret"
        ].to_numpy()
    blank = int(frame.isna().to_numpy().sum())
    frame.to_parquet(path)
    print(
        f"written {path}: {len(frame)} rows, {frame.shape[1]} columns, blank cells {blank}"
    )


def table():
    data = load()
    out = build(data)
    days, i0, i1 = out["days"], out["i0"], out["i1"]
    n = i1 - i0 + 1
    years = n / 252.0
    print(f"period sessions {n}, years of 252 = {years:.3f}")

    stated = {
        "IEF": "2003-03-14",
        "GLD": "2005-07-06",
        "GSG": "2007-03-08",
        "HYG": "2007-11-21",
    }
    for name, expected in stated.items():
        count_before = out["y"][name].notna().cumsum().shift(1).fillna(0)
        got = days[np.flatnonzero((count_before >= WITNESS_AFTER).to_numpy())[0]]
        print(
            f"first vote of {name} matches the plan ({expected}): {got == pd.Timestamp(expected)}"
        )

    print()
    print(f"{'switch':<28}{'bad turns':>10}{'a year':>9}{'days bad':>10}")
    for name in out["switch"].columns:
        s = out["switch"][name].to_numpy()
        turns = 0
        for t in range(i0, i1 + 1):
            if s[t - 1] == 1.0 and s[t] == 0.0:
                turns += 1
        bad = float((s[i0 : i1 + 1] == 0.0).mean())
        print(f"{name:<28}{turns:>10d}{turns / years:>9.2f}{bad:>10.1%}")

    print()
    diff = {}
    for leg in LEGS:
        diff[leg] = out["f"]["2"][leg][i0 : i1 + 1] != out["f"]["3"][leg][i0 : i1 + 1]
    print(f"sessions f_S differs (steps 2, 3): {int(diff['shares'].sum())}")
    print(f"sessions f_T differs (steps 2, 3): {int(diff['treasuries'].sum())}")
    print(
        f"sessions either differs: {int((diff['shares'] | diff['treasuries']).sum())}"
    )

    print()
    for step in ("2", "2m", "3"):
        b = out["books"][step]
        spy, ief = int(b["t_spy"].sum()), int(b["t_ief"].sum())
        print(
            f"book {step:<3} trades {spy + ief} (SPY {spy}, IEF {ief}), a year {(spy + ief) / years:.1f}"
        )


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "known"
    if what == "known":
        known_answers()
    elif what == "table":
        table()
    elif what == "write":
        write(sys.argv[2])
    else:
        raise SystemExit("use: known | table | write PARQUET")


if __name__ == "__main__":
    main()
