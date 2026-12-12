"""IDEA-084 EDA checks.py on small synthetic fixtures only (G90 preparation, 2026-12-12).

No SEC table and no return series of the card is read here: every frame below is made up. The tests pin the plan's
fixed definitions (filings counted, the timing rule, the windows, the denominator floor, the integer-CIK join, the
first-match SIC map), each statistic against a hand-computed answer, the P7 run rule, and the refusal to read
anything before the data sign-off.
"""

import copy
import importlib.util
import json
import re
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from knowledge.shared.eda.checks import collect, run_checks

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "knowledge/studies/2026-12-09_eda_idea084_insider_buying_by_industry"


def _load():
    spec = importlib.util.spec_from_file_location(
        "eda_checks_idea084_test", FOLDER / "checks.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


C = _load()
SUB = ["accession_number", "filing_date", "document_type", "issuercik", "aff10b5one"]
OWN = ["accession_number", "rptowner_relationship"]
TRANS = [
    "accession_number",
    "trans_date",
    "trans_code",
    "trans_shares",
    "trans_pricepershare",
    "trans_acquired_disp_cd",
]


def _frames(filings):
    """filings: (accession, filing date, document type, issuer CIK as written, relationship, code, A/D, shares,
    price[, 10b5-1 box])."""
    cols = ["acc", "fd", "doc", "cik", "rel", "code", "ad", "sh", "px", "flag"]
    f = pd.DataFrame([tuple(x) + ("",) * (10 - len(x)) for x in filings], columns=cols)
    f["fd"] = pd.to_datetime(f["fd"])
    sub = f[["acc", "fd", "doc", "cik", "flag"]].set_axis(SUB, axis=1)
    own = f[["acc", "rel"]].set_axis(OWN, axis=1)
    tr = pd.DataFrame(
        {
            "accession_number": f["acc"],
            "trans_date": f["fd"] - pd.offsets.BDay(2),
            "trans_code": f["code"],
            "trans_shares": f["sh"].astype(float),
            "trans_pricepershare": f["px"].astype(float),
            "trans_acquired_disp_cd": f["ad"],
        }
    )
    return sub, own, tr


# ----------------------------------------------------------------------------- the SIC map
def test_first_matching_row_wins_and_exclusions():
    m = C.load_sic_map()
    codes = pd.DataFrame(
        {
            "cik": ["0000320193", 2, 3, 4, 5, 6, 7, 8, 9],
            "sic": [3674, 4953, 4911, 6798, 6022, 5411, 6770, 9100, None],
        }
    )
    g = C.issuer_groups(codes, m)
    assert g.loc[320193, ["sector", "industry"]].tolist() == ["XLK", "SMH"]
    assert g.loc[2, "sector"] == "XLI"  # waste management sits above utilities
    assert g.loc[3, "sector"] == "XLU"
    assert g.loc[4, "sector"] == "IYR"  # REITs sit above the wide financials range
    assert g.loc[5, ["sector", "industry"]].tolist() == ["XLF", "KBE"]
    assert g.loc[6, ["sector", "industry"]].tolist() == ["XLP", "XRT"]
    assert g.loc[[7, 8, 9], "reason"].tolist() == ["excluded", "unmapped", "no_sic"]
    assert (
        g.loc[[7, 8, 9], "sector"].isna().all()
        and g.loc[[7, 8, 9], "industry"].isna().all()
    )


def test_every_industry_code_has_a_sector():
    """An issuer can never sit in an industry without its sector: every industry code maps to a real sector."""
    m = C.load_sic_map()
    for row in m["industries"]:
        for lo, hi in row["ranges"]:
            for code in range(lo, hi + 1):
                assert C.map_code(code, m["sectors"]) in C.SECTORS, (row["etf"], code)


# ----------------------------------------------------------------------------- filings, timing and breadth
def _golden(extra=()):
    """Ten XLK issuers (SIC 3571), each with an officer's grant on 2006-12-15, plus the cases of the plan's rules."""
    grants = [
        (f"g{c}", "2006-12-15", "4", str(c), "Officer", "A", "A", 1000.0, 0.0)
        for c in range(1, 11)
    ]
    cases = [
        (
            "p1",
            "2007-01-30",
            "4",
            "1",
            "Officer",
            "P",
            "A",
            100.0,
            10.0,
        ),  # filed the session before t: counts at t
        (
            "p2",
            "2007-01-31",
            "4",
            "2",
            "Officer",
            "P",
            "A",
            100.0,
            10.0,
        ),  # filed on t: counts only from next t
        (
            "p3",
            "2006-10-30",
            "4",
            "3",
            "Officer",
            "P",
            "A",
            100.0,
            10.0,
        ),  # on the open lower bound: never counts
        (
            "p4",
            "2007-01-15",
            "4",
            "4",
            "Officer",
            "P",
            "A",
            100.0,
            0.0,
        ),  # price 0: not an event
        (
            "p5",
            "2007-01-15",
            "4",
            "5",
            "Officer",
            "P",
            "D",
            100.0,
            10.0,
        ),  # P coded disposed: not an event
        (
            "p6",
            "2007-01-15",
            "4",
            "6",
            "TenPercentOwner",
            "P",
            "A",
            100.0,
            10.0,
        ),  # 10% owner only: not counted
        (
            "p7",
            "2007-01-15",
            "4/A",
            "7",
            "Officer",
            "P",
            "A",
            100.0,
            10.0,
        ),  # amendment: not counted
        (
            "p8",
            "2007-01-16",
            "4",
            "0000000008",
            "Director",
            "P",
            "A",
            100.0,
            10.0,
        ),  # zero-padded CIK joins
        (
            "s9",
            "2007-01-20",
            "4",
            "9",
            "Officer",
            "S",
            "D",
            100.0,
            12.0,
        ),  # a sale event
        (
            "u1",
            "2007-01-15",
            "4",
            "11",
            "Officer",
            "P",
            "A",
            100.0,
            10.0,
        ),  # unmapped SIC: in no group
        (
            "x1",
            "2007-01-15",
            "4",
            "12",
            "Officer",
            "P",
            "A",
            100.0,
            10.0,
        ),  # excluded SIC (SPAC): in no group
        ("u0", "2006-12-15", "4", "11", "Officer", "A", "A", 1.0, 0.0),
        ("x0", "2006-12-15", "4", "12", "Officer", "A", "A", 1.0, 0.0),
    ]
    sub, own, tr = _frames(grants + cases + list(extra))
    codes = pd.DataFrame({"cik": list(range(1, 13)), "sic": [3571] * 10 + [9100, 6770]})
    return sub, own, tr, codes


def _breadth(sub, own, tr, codes, end="2007-03-30"):
    rows = C.form4_rows(sub, tr)
    filings = C.form4_filings(sub, own, rows)
    groups = C.issuer_groups(codes, C.load_sic_map())
    dates = C.score_dates(pd.bdate_range("2006-01-02", end))
    return C.breadth(filings, groups, dates), dates, filings


def test_score_starts_with_the_first_full_12_month_window():
    dates = C.score_dates(pd.bdate_range("2006-01-02", "2007-03-30"))
    assert list(dates.index.strftime("%Y-%m-%d")) == [
        "2007-01-31",
        "2007-02-28",
        "2007-03-30",
    ]
    assert list(dates["prev"].dt.strftime("%Y-%m-%d")) == [
        "2007-01-30",
        "2007-02-27",
        "2007-03-29",
    ]


def test_breadth_golden_timing_filters_and_joins():
    br, dates, filings = _breadth(*_golden())
    jan, feb = pd.Timestamp("2007-01-31"), pd.Timestamp("2007-02-28")
    assert br.n_active.loc[jan, "XLK"] == 10 and br.n_active.loc[jan, "ALL"] == 10
    assert br.n_buy.loc[jan, "XLK"] == 2  # issuers 1 and 8
    assert br.b.loc[jan, "XLK"] == pytest.approx(0.2)
    assert br.q.loc[jan, "XLK"] == pytest.approx(0.1)  # issuer 9
    assert br.n_buy.loc[feb, "XLK"] == 3  # issuer 2 enters a month later
    assert (
        br.b.loc[jan, "ALL"] == br.b.loc[jan, "XLK"]
    )  # unmapped and excluded issuers count nowhere
    assert np.isnan(br.b.loc[jan, "XLF"])  # no active issuer: undefined
    # the 4/A and the 10%-owner filing are not events; the price-0 and P-disposed rows are not purchases
    by_acc = filings.set_index("accession_number")
    assert "p7" not in by_acc.index
    assert not by_acc.loc["p6", "od"] and by_acc.loc["p6", "buy"]
    assert not by_acc.loc["p4", "buy"] and not by_acc.loc["p5", "buy"]
    assert by_acc.loc["p8", "cik"] == 8


def test_denominator_under_ten_is_undefined():
    sub, own, tr, codes = _golden()
    keep = ~sub["accession_number"].eq("g10")
    br, _, _ = _breadth(sub[keep], own[keep], tr[keep], codes)
    assert br.n_active.loc["2007-01-31", "XLK"] == 9
    assert np.isnan(br.b.loc["2007-01-31", "XLK"])


# ----------------------------------------------------------------------------- statistics, golden values
def test_centred_rank_and_live_mask():
    f = pd.DataFrame(
        {"A": [3.0], "B": [1.0], "C": [2.0], "D": [np.nan]},
        index=[pd.Timestamp("2010-01-29")],
    )
    r = C.centred_rank(f)
    assert r.iloc[0].tolist()[:3] == [0.5, -0.5, 0.0] and np.isnan(r.iloc[0, 3])
    live = pd.DataFrame(
        {"A": [True], "B": [True], "C": [False], "D": [True]}, index=f.index
    )
    r2 = C.centred_rank(f, live)
    assert r2.iloc[0, :2].tolist() == [0.5, -0.5] and r2.iloc[0, 2:].isna().all()


def test_dispersion_ratio_golden_and_under_three_groups():
    idx = [pd.Timestamp("2010-01-29")]
    na = pd.DataFrame({"A": [100], "B": [100], "C": [100]}, index=idx)
    nb = pd.DataFrame({"A": [10], "B": [20], "C": [30]}, index=idx)
    # b = .1, .2, .3: sd 0.1; pooled p 0.2; binomial sd sqrt(0.2 * 0.8 / 100) = 0.04
    assert C.dispersion_ratio(nb, na, cols=("A", "B", "C")).iloc[0] == pytest.approx(
        2.5
    )
    assert np.isnan(C.dispersion_ratio(nb, na, cols=("A", "B")).iloc[0])


def test_dispersion_ratio_is_one_for_independent_firms_and_high_for_clusters():
    rng = np.random.default_rng(3)
    idx = pd.date_range("2007-01-31", periods=400, freq=pd.offsets.MonthEnd())
    cols = list("ABCDEFGHIJK")
    na = pd.DataFrame(rng.integers(40, 400, (400, 11)), index=idx, columns=cols)
    nb = pd.DataFrame(rng.binomial(na.to_numpy(), 0.1), index=idx, columns=cols)
    med = C.dispersion_ratio(nb, na, cols=cols).median()
    assert 0.85 < med < 1.15
    rates = rng.uniform(0.02, 0.3, (400, 11))
    nb2 = pd.DataFrame(rng.binomial(na.to_numpy(), rates), index=idx, columns=cols)
    assert C.dispersion_ratio(nb2, na, cols=cols).median() > 1.5


def test_a_standing_habit_passes_the_planned_clustering_check_but_not_the_one_less_own_level():
    """IDEA-084's lesson: sectors that always buy more look clustered (the planned check) though nothing changes."""
    rng = np.random.default_rng(5)
    idx = pd.date_range("2007-01-31", periods=400, freq=pd.offsets.MonthEnd())
    cols = list("ABCDEFGHIJK")
    na = pd.DataFrame(rng.integers(100, 400, (400, 11)), index=idx, columns=cols)
    habit = np.linspace(0.05, 0.30, 11)  # each sector's rate never moves
    nb = pd.DataFrame(rng.binomial(na.to_numpy(), habit), index=idx, columns=cols)
    assert C.dispersion_ratio(nb, na, cols=cols).median() > 1.5
    less = C.dispersion_ratio(nb, na, cols=cols, less_own_level=True).median()
    assert 0.85 < less < 1.15
    # sectors whose rates do move keep their clustering
    rates = rng.uniform(0.02, 0.3, (400, 11))
    nb2 = pd.DataFrame(rng.binomial(na.to_numpy(), rates), index=idx, columns=cols)
    assert C.dispersion_ratio(nb2, na, cols=cols, less_own_level=True).median() > 1.5


def test_own_level_is_each_groups_usual_gap_golden():
    b = pd.DataFrame({"A": [0.1, 0.3], "B": [0.2, 0.2], "C": [0.3, 0.4]})
    # month means 0.2 and 0.3; A's gaps -0.1 and 0.0, B's 0.0 and -0.1, C's +0.1 and +0.1
    assert C.own_level(b).round(6).to_dict() == {"A": -0.05, "B": -0.05, "C": 0.1}


def test_pooled_within_spearman_removes_each_etf_mean():
    rng = np.random.default_rng(5)
    idx = pd.date_range("2007-01-31", periods=60, freq=pd.offsets.MonthEnd())
    e = rng.normal(size=(60, 4))
    offset = np.arange(4) * 10.0
    x = pd.DataFrame(offset + e, index=idx, columns=list("ABCD"))
    y = pd.DataFrame(offset - e, index=idx, columns=list("ABCD"))
    raw = pd.Series(x.to_numpy().ravel()).corr(
        pd.Series(y.to_numpy().ravel()), method="spearman"
    )
    assert raw > 0.5  # the ETF levels alone make a raw pooled correlation positive
    r = C.pooled_within_spearman(x, y)
    assert r["rho"] == pytest.approx(-1.0) and r["median_per_etf"] == pytest.approx(
        -1.0
    )


def test_pooled_rank_corr_signs():
    rng = np.random.default_rng(9)
    idx = pd.date_range("2007-01-31", periods=24, freq=pd.offsets.MonthEnd())
    a = pd.DataFrame(rng.normal(size=(24, 6)), index=idx, columns=list("ABCDEF"))
    assert C.pooled_rank_corr(a, a * 3 + 1) == pytest.approx(1.0)
    assert C.pooled_rank_corr(a, -a) == pytest.approx(-1.0)


def test_effective_bets_golden():
    rng = np.random.default_rng(11)
    z = rng.normal(size=(240, 3))
    dup = pd.DataFrame({"A": z[:, 0], "B": z[:, 0], "C": z[:, 1], "D": z[:, 2]})
    # eigenvalues of the correlation matrix about 2, 0, 1, 1: N_eff = 4^2 / 6
    assert C.effective_bets(dup)["n_eff"] == pytest.approx(16 / 6, rel=0.05)
    one = pd.DataFrame({k: z[:, 0] for k in "ABCD"})
    assert C.effective_bets(one)["n_eff"] == pytest.approx(1.0)


def test_monthly_returns_compound_full_months_only():
    idx = pd.bdate_range("2010-01-01", "2010-02-26")
    ret = pd.DataFrame({"A": 0.0, "B": 0.0}, index=idx)
    ret.loc["2010-01-04", "A"] = 0.01
    ret.loc["2010-01-05", "A"] = 0.01
    ret.loc[:"2010-01-15", "B"] = np.nan  # B starts mid-January
    m = C.monthly_returns(ret)
    assert m.iloc[0, 0] == pytest.approx(1.01**2 - 1)
    assert np.isnan(m.iloc[0, 1]) and m.iloc[1, 1] == pytest.approx(0.0)


def test_value_concentration_golden():
    extra = [
        (f"v{c}", "2007-01-22", "4", str(c), "Officer", "P", "A", 1.0, 1.0)
        for c in range(2, 11)
    ]
    extra.append(("v1", "2007-01-22", "4", "1", "Officer", "P", "A", 10.0, 10.0))
    sub, own, tr, codes = _golden()
    keep = ~sub["accession_number"].str.match(r"^[ps]\d$")
    s2, o2, t2 = _frames(extra)
    sub, own, tr = (
        pd.concat([a[keep], b], ignore_index=True)
        for a, b in ((sub, s2), (own, o2), (tr, t2))
    )
    rows = C.form4_rows(sub, tr)
    filings = C.form4_filings(sub, own, rows)
    groups = C.issuer_groups(codes, C.load_sic_map())
    dates = C.score_dates(pd.bdate_range("2006-01-02", "2007-01-31"))
    vc = C.value_concentration(filings, groups, dates).set_index("group")
    # ten buyers: one of 100 (10 x 10) and nine of 1; the top 10% is one issuer
    assert vc.loc["XLK", "buyers"] == 10
    assert vc.loc["XLK", "top_share"] == pytest.approx(100 / 109)
    assert vc.loc["XLK", "median_value"] == pytest.approx(1.0)


def test_planned_trades_share_reads_the_reported_box_only():
    rows = []
    for i, flag in enumerate(["1", "1", "0", "0", "0", "0", "0", "0", "", ""]):
        rows.append(
            (
                f"b{i}",
                "2023-06-15",
                "4",
                str(i + 1),
                "Officer",
                "P",
                "A",
                10.0,
                5.0,
                flag,
            )
        )
    for i, flag in enumerate(["1", "1", "0", ""]):
        rows.append(
            (
                f"s{i}",
                "2023-06-15",
                "4",
                str(i + 1),
                "Officer",
                "S",
                "D",
                10.0,
                5.0,
                flag,
            )
        )
    sub, own, tr = _frames(rows)
    filings = C.form4_filings(sub, own, C.form4_rows(sub, tr))
    out = C.planned_trades_share(
        type("Ctx", (), {"filings": filings, "end": C.CUTOFF})()
    )
    assert out.numbers["purchase_share_flagged"] == pytest.approx(0.25)
    assert out.numbers["purchase_share_of_all_events"] == pytest.approx(0.2)
    assert out.numbers["sale_share_flagged"] == pytest.approx(2 / 3, abs=1e-4)
    assert out.status == "undecided"  # 25% is not under 20%


# ----------------------------------------------------------------------------- the plan's rows and looks
def test_one_check_per_plan_row_with_the_plan_link():
    names = {
        getattr(f, "__eda_check__").name: getattr(f, "__eda_check__")
        for f in collect(C)
    }
    plan = (FOLDER / "eda_plan.md").read_text()
    rows = re.findall(r"^\| `(\w+)` \| ([^|]+) \|", plan, flags=re.M)
    assert len(rows) == 12
    for name, link in rows:
        assert name in names, name
        assert (
            names[name].link.split(":")[0] == re.split(r"[ :]", link.strip())[0]
        ), name
        assert names[name].tier == "descriptive"
    predictive = [c for c in names.values() if c.tier == "predictive"]
    assert len(predictive) == 3
    extra = set(names) - {n for n, _ in rows} - {c.name for c in predictive}
    assert extra and all(
        names[n].post_hoc for n in extra
    )  # anything outside the plan is marked post hoc


def test_between_share_golden():
    """Fixed columns give 1; columns that trade places give 0; half fixed, half moving in between."""
    assert C.between_share(
        pd.DataFrame({"a": [0.5, 0.5], "b": [-0.5, -0.5]})
    ) == pytest.approx(1.0)
    assert C.between_share(
        pd.DataFrame({"a": [0.5, -0.5], "b": [-0.5, 0.5]})
    ) == pytest.approx(0.0)
    mixed = pd.DataFrame({"a": [1.0, 0.0], "b": [0.0, 1.0], "c": [-1.0, -1.0]})
    assert 0 < C.between_share(mixed) < 1


def test_the_three_looks_are_the_declared_ones():
    looks = {k: C._look(k) for k in ("P7-1", "P7-2", "P7-3")}
    assert all(
        lk.family == "value" and lk.evidence_tier == "novel" for lk in looks.values()
    )
    assert [looks[k].horizon for k in looks] == [21, 21, 63]
    assert [looks[k].scope for k in looks] == [
        "cross_sectional",
        "cross_sectional",
        "time_series",
    ]
    assert len({lk.spec_hash() for lk in looks.values()}) == 3


# ----------------------------------------------------------------------------- the whole module on a made-up world
SIC_BY_SECTOR = {
    "XLK": [3674, 7372, 3571],
    "XLF": [6022, 6311, 6199],
    "XLE": [1311, 1381, 2911],
    "XLV": [2836, 3841, 8062],
    "XLI": [3721, 4011, 3560],
    "XLY": [1531, 5651, 7011],
    "XLP": [2080],
    "XLU": [4911],
    "XLB": [2810],
    "IYR": [6798],
    "VOX": [4813],
}


def _world(seed=7):
    rng = np.random.default_rng(seed)
    issuers = []
    cik = 1000
    for sector, codes in SIC_BY_SECTOR.items():
        per = 12 if len(codes) == 3 else 36
        for code in codes:
            for _ in range(per):
                cik += 1
                issuers.append((cik, code, sector))
    issuers += [(900001, 9100, None), (900002, 6770, None)]
    codes = pd.DataFrame([(c, s) for c, s, _ in issuers], columns=["cik", "sic"])
    sectors = list(SIC_BY_SECTOR)
    months = pd.period_range("2006-01", "2025-09", freq="M")
    starts = months.to_timestamp()
    boxed = months >= pd.Period("2023-04", "M")
    grants = [
        d
        for d in pd.date_range("2006-02-15", "2025-09-30", freq=pd.DateOffset(months=3))
    ]
    mult = {s: rng.uniform(0.3, 2.5, len(months)) for s in sectors + [None]}
    filings = []
    n = 0
    for c, _, sector in issuers:
        written = str(c).zfill(10) if c % 2 else str(c)
        for fd in grants:
            n += 1
            filings.append(
                (f"a{n}", fd, "4", written, "Officer", "A", "A", 1000.0, 0.0, "")
            )
        u = rng.uniform(size=(len(months), 2))
        days = rng.integers(0, 27, len(months))
        for i in np.flatnonzero((u[:, 0] < 0.03 * mult[sector]) | (u[:, 1] < 0.08)):
            day = starts[i] + pd.Timedelta(days=int(days[i]))
            box = boxed[i]
            if u[i, 0] < 0.03 * mult[sector][i]:
                n += 1
                rel = rng.choice(
                    ["Officer", "Director", "TenPercentOwner"], p=[0.8, 0.15, 0.05]
                )
                doc = "4/A" if rng.uniform() < 0.02 else "4"
                px = 150_000.0 if rng.uniform() < 0.01 else 20.0
                flag = ("1" if rng.uniform() < 0.05 else "0") if box else ""
                filings.append(
                    (f"a{n}", day, doc, written, rel, "P", "A", 500.0, px, flag)
                )
            if u[i, 1] < 0.08:
                n += 1
                flag = ("1" if rng.uniform() < 0.5 else "0") if box else ""
                filings.append(
                    (f"a{n}", day, "4", written, "Officer", "S", "D", 300.0, 25.0, flag)
                )
    sub, own, tr = _frames(filings)
    sessions = pd.bdate_range("2005-01-03", "2025-09-30")
    names = list(C.UNIVERSE) + [C.MARKET]
    common = rng.normal(0.0003, 0.01, len(sessions))
    ret = pd.DataFrame(
        common[:, None] + rng.normal(0, 0.005, (len(sessions), len(names))),
        index=sessions,
        columns=names,
    )
    ret.loc[:"2011-12-20", "OIH"] = np.nan  # a fund that starts late
    close = (1 + ret.fillna(0)).cumprod().where(ret.notna())
    reg = pd.DataFrame(0, index=sessions, columns=list(C.REGIMES))
    reg.loc["2008-01-01":"2009-03-31", "equity_bear"] = 1
    reg.loc["2020-02-20":"2020-03-31", "equity_bear"] = 1
    reg.loc["2008-10-01":"2008-11-28", "vol_spike"] = 1
    reg.loc["2020-03-02":"2020-04-30", "vol_spike"] = 1
    reg.loc["2008-09-01":"2009-06-30", "high_vol"] = 1
    reg.loc["2022-01-01":, "post_2021"] = 1
    bond = pd.Series(
        rng.normal(0.0001, 0.004, len(ret)), index=ret.index
    )  # the 60/40's other leg
    bills = pd.Series(2.0, index=ret.index)  # a flat 2% T-bill yield
    return C.assemble(sub, own, tr, codes, close, ret, reg, bond=bond, bills=bills)


@pytest.fixture(scope="module")
def world():
    return _world()


def _no_look(*a, **k):
    raise AssertionError("a look ran although the power line was not reached")


def test_every_check_runs_and_no_look_is_spent_under_the_power_line(world, monkeypatch):
    monkeypatch.setattr(C, "run_look", _no_look)
    ctx = copy.copy(world)
    res = run_checks(C, ctx)
    assert [r.check.name for r in res if r.status == "error"] == []
    pw = ctx.power
    assert pw["n_eff"] < 18 and pw["table"] == "equity12"
    assert pw["pass_probability"] < C.POWER_LINE and not pw["runs_looks"]
    p7 = [r for r in res if r.check.tier == "predictive"]
    assert len(p7) == 3 and all(r.outcome.numbers["run"] is False for r in p7)
    assert {r.check.name: r.status for r in res}[
        "effective_breadth_and_power"
    ] == "refuted"
    assert world.score.index.min() == pd.Timestamp("2007-01-31")
    assert world.score.index.max() <= C.CUTOFF
    assert (
        world.score.loc[:"2011-11-30", "OIH"].isna().all()
    )  # not ranked before it trades


def test_looks_run_once_when_power_is_reached(world, monkeypatch, tmp_path):
    plan = tmp_path / "eda_plan.md"
    shutil.copy(FOLDER / "eda_plan.md", plan)
    monkeypatch.setattr(C, "PLAN", plan)
    calls = []

    def fake_run_look(look, score, returns, *, plan_path):
        calls.append(
            (
                look.look_id,
                score.index.max(),
                list(score.columns),
                list(returns.columns),
            )
        )
        rec = {
            "spec_hash": look.spec_hash(),
            "recorded": True,
            "ic_mean": 0.04 if look.look_id == "P7-1" else 0.005,
            "slope": 0.1,
            "t": 2.0,
            "n": 100,
            "p_value": 0.02,
            "research_clock": "2021-12-31",
        }
        f = Path(plan_path).parent / "p7_looks.json"
        f.write_text(
            json.dumps((json.loads(f.read_text()) if f.exists() else []) + [rec])
        )
        return rec

    monkeypatch.setattr(C, "run_look", fake_run_look)
    for attempt in range(2):
        ctx = copy.copy(world)
        ctx.power = {
            "n_eff": 20.0,
            "months": 120,
            "first": "2012-01",
            "last": "2021-12",
            "top_share": 0.3,
            "table": "track_a",
            "pass_probability": 0.375,
            "method": "made up for the test",
            "runs_looks": True,
        }
        res = {r.check.name: r for r in run_checks(C, ctx)}
        assert [n for n, r in res.items() if r.status == "error"] == []
        assert res["p7_1_buying_ranks_returns"].status == "holds"
        assert res["p7_2_selling_carries_little"].status == "holds"
        assert res["p7_3_aggregate_buying_market"].status == "holds"
    assert [c[0] for c in calls] == [
        "P7-1",
        "P7-2",
        "P7-3",
    ]  # the second run read the recorded looks
    assert (
        calls[0][2] == list(C.UNIVERSE)
        and calls[2][2] == ["ALL"]
        and calls[2][3] == ["SPY"]
    )


def test_panels_and_figures_write(world, tmp_path):
    ctx = copy.copy(world)
    events = pd.DataFrame(
        {
            "name": ["lehman", "covid_bottom"],
            "date": pd.to_datetime(["2008-09-15", "2020-03-23"]),
        }
    )
    out = C.write_panels(ctx, tmp_path, events=events)
    tables = json.loads(out.read_text())
    assert set(tables) == {"P1", "P4", "P5", "P8", "baselines"}
    assert tables["P1"]["sentinels"]["price_above_100k"] > 0
    assert set(tables["P4"]["events"]) == {"lehman", "covid_bottom"}
    assert (tmp_path / "figures" / "breadth_by_year.png").stat().st_size > 0
    assert (tmp_path / "figures" / "breadth_around_crises.png").stat().st_size > 0
    assert (tmp_path / "figures" / "baseline_books.png").stat().st_size > 0
    assert (tmp_path / "figures" / "industry_tilt.png").stat().st_size > 0
    stats = tables["baselines"]["stats"]
    books = {k.split(" | ")[0] for k in stats}
    assert books == set(C.BOOK_LABELS) and {"SPY", "60/40"} <= books
    assert stats["SPY | full"]["beta_to_spy"] == pytest.approx(1.0)
    assert stats["60/40 | full"]["beta_to_spy"] == pytest.approx(0.6, abs=0.03)
    scales = tables["baselines"]["scales"]
    assert set(scales) == books
    assert scales["SPY"]["sharpe"] == pytest.approx(stats["SPY | full"]["sharpe"])
    assert set(next(iter(tables["baselines"]["crash_legs"].values()))) == set(
        C.CRASH_LEGS
    )
    assert "no commission" in tables["baselines"]["assumptions"]
    held = tables["baselines"]["holdings"]
    assert sum(held["inverse_vol_mean_weight"].values()) == pytest.approx(1.0, abs=0.02)
    assert all(v["of"] <= 23 for v in tables["P4"]["groups_rising"].values())
    assert "levels" not in tables["baselines"]  # month-end levels only in the json


def test_groups_rising_golden():
    """Month-end to month-end: A rises, B falls, C does not move, D has no value at the start."""
    idx = pd.DatetimeIndex(["2020-01-31", "2020-02-28", "2020-03-31"])
    b = pd.DataFrame(
        {
            "A": [0.1, 0.2, 0.3],
            "B": [0.1, 0.3, 0.2],
            "C": [0.1, 0.1, 0.1],
            "D": [np.nan, np.nan, 0.5],
        },
        index=idx,
    )
    assert C.groups_rising(b, "2020-02", "2020-03") == {"rose": 1, "of": 3}


def test_book_levels_golden():
    """Two ETFs, equal weight, bought at the month-end close and held: A gains 1% a session, B nothing."""
    idx = pd.bdate_range("2010-01-29", "2010-03-31")
    ret = pd.DataFrame({"A": 0.01, "B": 0.0}, index=idx)
    me = pd.DatetimeIndex(["2010-01-29", "2010-02-26", "2010-03-31"])
    w = pd.DataFrame({"A": 0.5, "B": 0.5}, index=me)
    lv = C.book_levels(w, ret)
    n_feb = len(idx[(idx > me[0]) & (idx <= me[1])])
    n_mar = len(idx[(idx > me[1]) & (idx <= me[2])])
    feb = 0.5 * 1.01**n_feb + 0.5  # buy and hold inside the month: weights drift
    assert lv.loc[me[0]] == 1.0
    assert lv.loc[me[1]] == pytest.approx(feb)
    assert lv.loc[me[2]] == pytest.approx(
        feb * (0.5 * 1.01**n_mar + 0.5)
    )  # rebalanced to 50/50 at February's end


def test_common_scales_golden():
    """100 sessions at +1%, two at -5%, 100 at +1%, cash 0. k times the book falls 1 - (1 - 0.05k)^2, which is 10%
    at k = (1 - sqrt(0.9)) / 0.05; k_vol is 10% over the annualised volatility."""
    idx = pd.bdate_range("2010-01-04", periods=202)
    ret = pd.Series([0.01] * 100 + [-0.05] * 2 + [0.01] * 100, index=idx)
    out = C.common_scales(ret, pd.Series(0.0, index=idx))
    vol = ret.std() * np.sqrt(252)
    assert out["k_vol"] == pytest.approx(0.10 / vol)
    assert out["excess_at_vol"] == pytest.approx(0.10 * out["sharpe"])
    assert out["drawdown_at_vol"] == pytest.approx((1 - 0.05 * out["k_vol"]) ** 2 - 1)
    assert out["k_drawdown"] == pytest.approx((1 - np.sqrt(0.9)) / 0.05)
    assert out["excess_at_drawdown"] == pytest.approx(
        out["k_drawdown"] * ret.mean() * 252
    )
    # a book that only earns the T-bill rate has no excess return: its Sharpe numerator is 0
    cash = pd.Series(0.0001, index=idx)
    ex = C.common_scales(ret + cash, cash)
    assert ex["sharpe"] == pytest.approx(out["sharpe"])


def test_crash_legs_read_the_review_windows():
    """Close of the first date to close of the last one: 100 to 45 in the GFC window is -55%."""
    idx = pd.bdate_range("2007-01-31", "2025-09-30")
    lv = pd.DataFrame({"A": 1.0}, index=idx)
    lv.loc["2007-10-09":, "A"] = 100.0
    lv.loc["2009-03-09":, "A"] = 45.0
    lv.loc["2020-03-23":, "A"] = 36.0
    legs = C.crash_legs(lv)
    assert list(legs.columns) == list(C.CRASH_LEGS)
    assert legs.loc["A", "GFC"] == pytest.approx(-0.55)
    assert legs.loc["A", "COVID crash"] == pytest.approx(-0.20)
    assert legs.loc["A", "2022 rate hikes"] == pytest.approx(0.0)


def test_build_context_refuses_before_the_sign_off(monkeypatch):
    from alpha_research.quant_data import research
    from alpha_research.quant_data.pipelines import ingest_sec_insider as ing

    def refuse(datasets, **kw):
        raise research.UnverifiedDataError(f"not signed off: {datasets}")

    def no_read(*a, **k):
        raise AssertionError("an SEC table was read before the sign-off")

    monkeypatch.setattr(research, "check_verified", refuse)
    monkeypatch.setattr(ing, "load_insider", no_read)
    with pytest.raises(research.UnverifiedDataError):
        C.build_context()
