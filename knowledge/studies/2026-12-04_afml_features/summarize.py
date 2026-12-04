"""Result tables from the saved runs (no data is read, nothing is fitted)."""

import json
from pathlib import Path

import control
import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
PRIMARIES = ("trend", "reversion", "tsmom", "vbreak")
SIDES = ("long", "short")


def control_cells() -> pd.DataFrame:
    """Per (primary, side, shape): false passes at IC 0, finds at each IC, smallest IC found >= 16/20.

    ``gate``: found at IC 0.05 >= 16/20 with <= 2/20 false passes (the line for ETF-level shapes).
    """
    paths = [p for p in (DATA / "control.csv", DATA / "control_new.csv") if p.exists()]
    t = pd.concat([control.summary(p) for p in paths], ignore_index=True)
    assert (t["size"] == control.DRAWS).all()
    w = t.pivot_table(
        index=["primary", "side", "kind"], columns="ic", values="sum"
    ).astype(int)
    w.columns = [f"found_ic_{c:g}" for c in w.columns]
    found = w[[f"found_ic_{c:g}" for c in control.ICS[1:]]] >= 16
    w["min_ic_80"] = [
        next((c for c, ok in zip(control.ICS[1:], row) if ok), float("nan"))
        for row in found.to_numpy()
    ]
    w["gate"] = (w["found_ic_0"] <= 2) & (w["found_ic_0.05"] >= 16)
    return w.reset_index()


def family_reads() -> pd.DataFrame:
    """The family read per cell (amendment 4), its label-shift null, the loss gain, and the verdict."""
    rows = []
    for p in PRIMARIES:
        for side in SIDES:
            path = DATA / p / f"{side}_etf_importance.csv"
            if not path.exists():
                continue
            imp = pd.read_csv(path)
            null = pd.read_csv(DATA / p / f"{side}_etf_null.csv")
            passes = (
                null.assign(pos=null["lo"] > 0).groupby(["name", "draw"])["pos"].all()
            )
            for fam in imp.loc[imp["read"] == "family_read", "name"].unique():
                row = {"primary": p, "side": side, "family": fam}
                for model in ("logistic", "hgb"):
                    m = imp[(imp["model"] == model) & (imp["name"] == fam)].set_index(
                        "read"
                    )
                    n = null[(null["model"] == model) & (null["name"] == fam)]["value"]
                    assert len(n) == 20
                    r, g = m.loc["family_read"], m.loc["loss_gain_vs_g49"]
                    row.update(
                        {
                            f"mda_{model}": r["value"],
                            f"lo_{model}": r["lo"],
                            f"hi_{model}": r["hi"],
                            f"null_below_{model}": int((n < r["value"]).sum()),
                            f"gain_{model}": g["value"],
                            f"gain_lo_{model}": g["lo"],
                            f"gain_hi_{model}": g["hi"],
                        }
                    )
                row["rule"] = row["lo_logistic"] > 0 and row["lo_hgb"] > 0
                row["beats_null"] = (
                    min(row["null_below_logistic"], row["null_below_hgb"]) >= 19
                )
                row["null_rule_passes_of_20"] = int(passes.groupby("name").sum()[fam])
                row["informative"] = row["rule"] and row["beats_null"]
                rows.append(row)
    return pd.DataFrame(rows)


def false_positives(cells: pd.DataFrame, reads_table: pd.DataFrame) -> dict:
    """How many claims to expect with no effect at all (amendment 4 s.3).

    A claim needs the rule (lo > 0 in both models) and each real value above >= 19 of 20 label-shift
    values (rank 1 or 2 of 21 per model: 2/21 each under no effect), so its rate is at most the smaller
    of the two rates. The rule's own rate comes from the label-shift draws and from the control at IC 0.
    """
    n = len(reads_table)
    read = reads_table[["primary", "side"]].drop_duplicates()
    etf = cells[cells["kind"] == "etf"]
    etf = etf.assign(side=etf["side"].map({1: "long", -1: "short"}))
    ctl = etf.merge(read, on=["primary", "side"])
    assert len(ctl) == len(read)
    rule_null = float(reads_table["null_rule_passes_of_20"].sum() / (20 * n))
    rule_ctl = float(ctl["found_ic_0"].sum() / (20 * len(ctl)))
    line = 2 / 21
    return {
        "reads": n,
        "cells": len(read),
        "claims": int(reads_table["informative"].sum()),
        "rule_rate_label_shift": rule_null,
        "rule_false_in_control_ic0": int(ctl["found_ic_0"].sum()),
        "control_ic0_draws": int(20 * len(ctl)),
        "null_line_rate_one_model": line,
        "expected_claims_upper_label_shift": n * min(rule_null, line),
        "expected_claims_upper_control": n * min(rule_ctl, line),
        "expected_claims_upper_at_1_in_20": n * min(1 / 20, line),
    }


def auc_table() -> pd.DataFrame:
    rows = []
    for p in PRIMARIES:
        for side in SIDES:
            path = DATA / p / f"{side}_etf_auc.csv"
            if path.exists():
                a = pd.read_csv(path)
                a.insert(0, "primary", p)
                a.insert(1, "side", side)
                rows.append(a)
    return pd.concat(rows, ignore_index=True)


def main() -> None:
    control_cells().to_csv(DATA / "control_cells.csv", index=False)
    if not (DATA / "trend").exists():
        return
    reads_table = family_reads()
    reads_table.to_csv(DATA / "family_reads.csv", index=False, float_format="%.6g")
    auc_table().to_csv(DATA / "auc_all.csv", index=False, float_format="%.6g")
    fp = false_positives(control_cells(), reads_table)
    (DATA / "false_positives.json").write_text(json.dumps(fp, indent=1) + "\n")


if __name__ == "__main__":
    main()
