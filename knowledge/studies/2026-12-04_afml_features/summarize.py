"""Result tables from the saved runs (no data is read, nothing is fitted)."""

from pathlib import Path

import control
import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
PRIMARIES = ("trend", "reversion", "tsmom", "vbreak")
SIDES = ("long", "short")
# families whose features take one value per date, and the control shapes that must be readable (plan s.6)
DATE_LEVEL = {"a": ("date", "level"), "a$": ("date",), "c2": ("level",)}


def control_cells() -> pd.DataFrame:
    """Per (primary, side, shape): false passes at IC 0, finds at each IC, smallest IC found >= 16/20."""
    t = control.summary(DATA / "control.csv")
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
    w["readable"] = (w["found_ic_0"] <= 2) & (w["found_ic_0.1"] >= 16)
    return w.reset_index()


def family_reads() -> pd.DataFrame:
    """The family read per cell, its label-shift null, the loss gain, and whether the family is claimed."""
    cells = control_cells().set_index(["primary", "side", "kind"])["readable"]
    rows = []
    for p in PRIMARIES:
        for side in SIDES:
            for path in sorted((DATA / p).glob(f"{side}_*_importance.csv")):
                variant = path.name.split("_")[1]
                imp = pd.read_csv(path)
                null = pd.read_csv(DATA / p / f"{side}_{variant}_null.csv")
                null_pass = (
                    null.assign(pos=null["lo"] > 0)
                    .groupby(["name", "draw"])["pos"]
                    .all()
                    .groupby("name")
                    .sum()
                )
                for fam in imp.loc[imp["read"] == "family_read", "name"].unique():
                    row = {"primary": p, "side": side, "family": fam}
                    for model in ("logistic", "hgb"):
                        m = imp[
                            (imp["model"] == model) & (imp["name"] == fam)
                        ].set_index("read")
                        n = null[(null["model"] == model) & (null["name"] == fam)][
                            "value"
                        ]
                        assert len(n) == 20
                        r = m.loc["family_read"]
                        g = m.loc["loss_gain_vs_g49"]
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
                    row["null_passes_of_20"] = int(null_pass[fam])
                    key = "trend" if p in ("trend", "tsmom") else "reversion"
                    s = 1 if side == "long" else -1
                    own = (p, s) in {(a, b) for a, b, _ in cells.index}
                    row["control_from"] = p if own else key
                    row["readable"] = all(
                        cells[(row["control_from"], s, k)]
                        for k in DATE_LEVEL.get(fam, ("etf",))
                    )
                    row["informative"] = (
                        row["rule"] and row["beats_null"] and row["readable"]
                    )
                    rows.append(row)
    return pd.DataFrame(rows)


def auc_table() -> pd.DataFrame:
    rows = []
    for p in PRIMARIES:
        for side in SIDES:
            for path in sorted((DATA / p).glob(f"{side}_*_auc.csv")):
                a = pd.read_csv(path)
                a.insert(0, "primary", p)
                a.insert(1, "side", side)
                a.insert(2, "variant", path.name.split("_")[1])
                rows.append(a)
    return pd.concat(rows, ignore_index=True)


def main() -> None:
    cells = control_cells()
    cells.to_csv(DATA / "control_cells.csv", index=False)
    if not (DATA / "trend").exists():
        return
    reads = family_reads()
    reads.to_csv(DATA / "family_reads.csv", index=False, float_format="%.6g")
    auc_table().to_csv(DATA / "auc_all.csv", index=False, float_format="%.6g")


if __name__ == "__main__":
    main()
