"""Readable verification report of the SEC insider transactions dataset for the owner's sign-off (G89, DX100).

Reads the verifier's report.json and the clean tables, and writes
docs/data/history/<run date>_sec_insider_verification.md with small PNG figures beside it. Only data checks: no
return, price series or score is read.

Tables beyond the verifier (asked by the lead):
  - purchase (P) and sale (S) rows, accessions and issuers per filing year, Form 4 originals;
  - the lag from transaction date to filing date (business days), per year;
  - the share of purchase rows and issuers whose SIC code maps through the study's sic_map.yaml;
  - amendments (4/A) and duplicate keys, and how the EDA plan treats them;
  - 10b5-1 flag coverage per year (the flag exists from the 2023 files).

Usage: PYTHONPATH=. python scripts/sec_insider_report.py [--run-date YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from alpha_research.quant_data.paths import DataLakeConfig, dataset_root  # noqa: E402
from alpha_research.quant_data.pipelines.ingest_sec_insider import (  # noqa: E402
    INSIDER_ID,
    load_insider,
)
from alpha_research.quant_data.qconfig import QuantDataSettings  # noqa: E402
from alpha_research.quant_data.spec import DatasetLayer  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SIC_MAP = (
    REPO
    / "knowledge/studies/2026-12-09_eda_idea084_insider_buying_by_industry/sic_map.yaml"
)
VERIFY = REPO / "data/verification/official/positions/sec_insider"
BLUE, ORANGE = (
    "#257de0",
    "#f47230",
)  # categorical slots 1 and 2 (validated adjacent pair)
INK, INK2 = "#191919", "#666666"


def first_match(code, rows):
    if code is None or pd.isna(code):
        return "no SIC"
    for r in rows:
        if any(lo <= code <= hi for lo, hi in r["ranges"]):
            return r["etf"]
    return "unmapped"


def table(df: pd.DataFrame) -> list[str]:
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return out


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-date", default=str(date.today()))
    ap.add_argument(
        "--front",
        type=Path,
        help="the one-page summary (REPORT_STYLE.md order), written by hand",
    )
    ap.add_argument(
        "--open-items",
        type=Path,
        help="markdown list of open items with proposed resolutions",
    )
    args = ap.parse_args()
    rep = json.loads((VERIFY / args.run_date / "report.json").read_text())
    lake = DataLakeConfig(root=QuantDataSettings.from_env().data_lake_root)
    clean = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=INSIDER_ID)
    anom = json.loads((clean / "_ingest_manifest.json").read_text())["anomalies"]
    tabs = ("submission", "reportingowner", "nonderiv_trans")
    dup_within = sum(anom[f"{x}_dup_keys_within_quarter"] for x in tabs)
    dup_across = sum(anom[f"{x}_dup_keys_across_quarters"] for x in tabs)
    orphans = anom["orphan_reportingowner"] + anom["orphan_nonderiv_trans"]
    sub = load_insider("submission")
    own = load_insider("reportingowner")
    tr = load_insider("nonderiv_trans")
    codes = load_insider("issuer_sic")
    smap = yaml.safe_load(SIC_MAP.read_text())

    sub = sub.drop_duplicates("accession_number", keep="first")
    sub["year"] = sub["filing_date"].dt.year
    t = tr.merge(
        sub[
            [
                "accession_number",
                "filing_date",
                "document_type",
                "issuercik",
                "year",
                "aff10b5one",
            ]
        ],
        on="accession_number",
        how="inner",
    )
    t4 = t[(t["document_type"] == "4") & t["trans_code"].isin(["P", "S"])].copy()
    rel = own.groupby("accession_number")["rptowner_relationship"].apply(
        lambda s: any(
            ("officer" in str(x).lower()) or ("director" in str(x).lower()) for x in s
        )
    )
    t4["officer_director"] = t4["accession_number"].map(rel).fillna(False)

    # 1. P and S per year
    g = t4.groupby(["year", "trans_code"])
    per_year = pd.DataFrame(
        {
            "rows": g.size(),
            "accessions": g["accession_number"].nunique(),
            "issuers": g["issuercik"].nunique(),
        }
    ).unstack("trans_code")
    py = pd.DataFrame(
        {
            "year": per_year.index,
            "P rows": per_year[("rows", "P")].values,
            "P filings": per_year[("accessions", "P")].values,
            "P issuers": per_year[("issuers", "P")].values,
            "P issuers, officer or director": t4[
                (t4["trans_code"] == "P") & t4["officer_director"]
            ]
            .groupby("year")["issuercik"]
            .nunique()
            .reindex(per_year.index)
            .values,
            "S rows": per_year[("rows", "S")].values,
            "S filings": per_year[("accessions", "S")].values,
            "S issuers": per_year[("issuers", "S")].values,
        }
    ).fillna(0)
    for c in py.columns[1:]:
        py[c] = py[c].astype(int).map("{:,}".format)

    # 2. filing lag, business days
    ok = (
        t4["trans_date"].notna()
        & t4["filing_date"].notna()
        & (t4["trans_date"] <= t4["filing_date"])
    )
    lag = pd.Series(
        np.busday_count(
            t4.loc[ok, "trans_date"].values.astype("datetime64[D]"),
            t4.loc[ok, "filing_date"].values.astype("datetime64[D]"),
        ),
        index=t4.index[ok],
    )
    t4["lag"] = lag
    lg = t4.groupby("year")["lag"]
    lag_t = pd.DataFrame(
        {
            "year": lg.median().index,
            "median": lg.median().values,
            "p90": lg.quantile(0.9).values,
            "share over 2 business days": lg.apply(lambda s: (s > 2).mean()).values,
            "share over 10": lg.apply(lambda s: (s > 10).mean()).values,
        }
    )
    lag_t["share over 2 business days"] = lag_t["share over 2 business days"].map(
        "{:.1%}".format
    )
    lag_t["share over 10"] = lag_t["share over 10"].map("{:.1%}".format)
    after = int((t4["trans_date"] > t4["filing_date"]).sum())
    no_date = int(t4["trans_date"].isna().sum())

    # 3. SIC map coverage
    sic = codes.set_index(codes["cik"].astype(int))["sic"]
    p = t4[t4["trans_code"] == "P"].copy()
    p["cik"] = pd.to_numeric(p["issuercik"], errors="coerce").astype("Int64")
    p["sic"] = p["cik"].map(sic)
    p["sector"] = p["sic"].map(lambda c: first_match(c, smap["sectors"]))
    p["industry"] = p["sic"].map(lambda c: first_match(c, smap["industries"]))

    def shares(frame, key):
        rows = frame[key].value_counts(normalize=True)
        iss = frame.drop_duplicates("cik")[key].value_counts(normalize=True)
        return rows, iss

    s_rows, s_iss = shares(p, "sector")
    sector_t = pd.DataFrame({"group": s_rows.index, "share of P rows": s_rows.values})
    sector_t["share of P issuers"] = sector_t["group"].map(s_iss).fillna(0)
    for c in ("share of P rows", "share of P issuers"):
        sector_t[c] = sector_t[c].map("{:.1%}".format)
    mapped_rows = float((~p["sector"].isin(["no SIC", "unmapped", "exclude"])).mean())
    ind_rows = float((~p["industry"].isin(["no SIC", "unmapped"])).mean())
    no_sic_rows = float((p["sector"] == "no SIC").mean())

    # 4. amendments and duplicates
    a = rep["stats"]
    am = sub.groupby("year")["document_type"].value_counts().unstack(fill_value=0)
    am_t = pd.DataFrame(
        {
            "year": am.index,
            "Form 4": am.get("4", 0).values,
            "Form 4/A": am.get("4/A", 0).values,
            "4/A per 100 Form 4": (100 * am.get("4/A", 0) / am.get("4", 1))
            .round(1)
            .values,
        }
    )
    am_t["Form 4"] = am_t["Form 4"].map("{:,}".format)
    am_t["Form 4/A"] = am_t["Form 4/A"].map("{:,}".format)
    p_amend = t[(t["document_type"] == "4/A") & (t["trans_code"] == "P")]
    p_orig = t[(t["document_type"] == "4") & (t["trans_code"] == "P")]

    # 5. 10b5-1 flag coverage
    f4 = sub[sub["document_type"] == "4"]
    fl = f4.groupby("year")["aff10b5one"]
    flag_t = pd.DataFrame(
        {
            "year": fl.size().index,
            "Form 4 filings": fl.size().values,
            "flag filled": fl.apply(lambda s: (s != "").mean()).values,
            "flag = yes": fl.apply(lambda s: (s == "1").mean()).values,
        }
    )
    flag_t = flag_t[flag_t["year"] >= 2021]
    for c in ("flag filled", "flag = yes"):
        flag_t[c] = flag_t[c].map("{:.1%}".format)
    flag_t["Form 4 filings"] = flag_t["Form 4 filings"].map("{:,}".format)
    ps_flag = (
        t4[t4["year"] >= 2023]
        .groupby("trans_code")["aff10b5one"]
        .apply(lambda s: (s == "1").mean())
    )

    # figures
    out_md = (
        REPO / "docs/data/history" / f"{rep['run_date']}_sec_insider_verification.md"
    )
    fig_dir = out_md.with_suffix("")
    fig_dir.mkdir(parents=True, exist_ok=True)
    yrs = per_year.index.values
    fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=110)
    w = 0.4
    ax.bar(
        yrs - w / 2,
        per_year[("issuers", "P")].values,
        w,
        color=BLUE,
        label="issuers with a purchase (P)",
        edgecolor="white",
        linewidth=1.5,
    )
    ax.bar(
        yrs + w / 2,
        per_year[("issuers", "S")].values,
        w,
        color=ORANGE,
        label="issuers with a sale (S)",
        edgecolor="white",
        linewidth=1.5,
    )
    style(ax)
    ax.set_title(
        "Issuers with an open-market purchase or sale, Form 4, by filing year (2026: three quarters)",
        fontsize=9,
        color=INK,
        loc="left",
    )
    ax.legend(frameon=False, fontsize=8, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(fig_dir / "issuers_p_s_per_year.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 2.6), dpi=110)
    vals = t4["lag"].dropna().clip(upper=30)
    ax.yaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(lambda v, _: f"{v / 1e6:.2f}M" if v else "0")
    )
    ax.hist(
        vals, bins=np.arange(-0.5, 31.5, 1), color=BLUE, edgecolor="white", linewidth=1
    )
    style(ax)
    ax.set_title(
        "Business days from transaction to filing, Form 4 P and S rows (30 = 30 or more)",
        fontsize=9,
        color=INK,
        loc="left",
    )
    fig.tight_layout()
    fig.savefig(fig_dir / "filing_lag.png")
    plt.close(fig)

    rel_fig = fig_dir.name
    rows = a["rows"]
    lines = [
        f"# SEC insider transactions — data verification ({rep['run_date']})",
        "",
        f"`[DATA VERIFICATION] {rep['dataset']}   status: {rep['status']}`",
        "",
        *(args.front.read_text().strip().splitlines() + [""] if args.front else []),
        "# Detail",
        "",
        "Dataset: the SEC's Insider Transactions Data Sets (Forms 3, 4 and 5 as filed, flattened by the SEC, one zip a "
        f"quarter) and each issuer's SIC code from EDGAR's submissions API. Quarters {a['quarters'][0]} to "
        f"{a['quarters'][1]} ({a['quarters'][2]} files). For card IDEA-084 (G89); the EDA (G90) reads nothing before "
        "the owner signs this off.",
        "",
        "## Checks in numbers",
        "",
        f"- **Files (L0):** {rep['files']} quarterly zips, each sha256 recomputed equal to the manifest; clean rows equal "
        f"the manifest: {rows['submission']:,} filings, {rows['reportingowner']:,} owner rows, "
        f"{rows['nonderiv_trans']:,} Table I transaction rows. Each file's rows were also checked against its own line "
        "count on the first download (2026q3: equal in all three tables).",
        f"- **Read-back (L5):** {a['readback'].get('readback_checked')} Form 4 filings sampled (3 a year, fixed seed) "
        f"and compared with the original in the EDGAR archive: {a['readback'].get('readback_mismatched')} differ, "
        f"{a['readback'].get('readback_unreadable')} unreadable.",
        f"- **Purchases and sales:** {a['purchase_rows']:,} P rows and {a['sale_rows']:,} S rows (all document types).",
        f"- **SIC map:** {mapped_rows:.1%} of Form 4 purchase rows map to a sector ETF through `sic_map.yaml`, "
        f"{ind_rows:.1%} also to an industry ETF; {no_sic_rows:.1%} have no SIC code.",
        "",
        "## FAIL",
        *([f"- {x}" for x in rep["fail"]] or ["- none"]),
        "",
        "## WARN",
        *([f"- {x}" for x in rep["warn"]] or ["- none"]),
        "",
        "## 1. Purchases (P) and sales (S) per filing year",
        "",
        'Form 4 originals. "Officer or director" is the EDA plan\'s buyer: at least one reporting owner on the filing is '
        "an officer or a director. 2026 holds three quarters (to 2026-09-30).",
        "",
        f"![issuers per year]({rel_fig}/issuers_p_s_per_year.png)",
        "",
        *table(py),
        "",
        "## 2. Lag from transaction to filing",
        "",
        "Since August 2002 a Form 4 is due within two business days of the trade. The EDA dates each purchase by its "
        "filing date, so the lag only says how stale the news is when the score can use it.",
        "",
        f"![filing lag]({rel_fig}/filing_lag.png)",
        "",
        *table(lag_t),
        "",
        f"Rows with a transaction date after the filing date: {after:,}; rows with no transaction date: {no_date:,}.",
        "",
        "## 3. SIC codes through `sic_map.yaml`",
        "",
        f"Issuers with a SIC lookup: {a.get('issuers', 0):,}; not known to the submissions API: "
        f"{a.get('issuers_not_found', 0):,}; known but without a SIC code: {a.get('issuers_without_sic', 0):,}. "
        "The code is today's, not a dated history (the map's known limit).",
        "",
        *table(sector_t),
        "",
        "## 4. Amendments and duplicates",
        "",
        f"- Form 4/A per year below. Purchase rows on 4/A filings: {len(p_amend):,}, against {len(p_orig):,} on "
        "originals.",
        "- **Handling (fixed in the EDA plan before any data):** the score reads Form 4 originals only. An amendment "
        "corrects a filing already counted; counting both would count a purchase twice, and an amendment filed weeks "
        "later carries a later filing date. Amendments stay in the lake, unchanged.",
        f"- Duplicate keys, all three tables: {dup_within} inside a quarter, {dup_across} posted in two quarters; "
        f"child rows without a filing: {orphans}. The clean tables keep every row as posted.",
        "",
        *table(am_t),
        "",
        "## 5. 10b5-1 flag coverage",
        "",
        "Form 4 gained a box for trades under a Rule 10b5-1 plan in April 2023; the SEC files carry it as AFF10B5ONE "
        "(published as 1/0 and as true/false, normalised to 1/0). Before 2023 the column is empty, so the card's "
        "planned-trade failure condition cannot be measured on the training period.",
        "",
        *table(flag_t),
        "",
        "Share of 2023+ Form 4 rows flagged as plan trades: "
        + ", ".join(f"{k} {v:.1%}" for k, v in ps_flag.items())
        + ".",
        "",
        "## Open items and proposed resolutions",
        "",
        *(
            args.open_items.read_text().strip().splitlines()
            if args.open_items
            else ["- none written"]
        ),
        "",
        "Sign-off is the owner's.",
        "",
        f"Machine report: `data/verification/official/positions/sec_insider/{rep['run_date']}/report.json`.",
    ]
    out_md.write_text("\n".join(lines) + "\n")
    print(out_md)


if __name__ == "__main__":
    main()
