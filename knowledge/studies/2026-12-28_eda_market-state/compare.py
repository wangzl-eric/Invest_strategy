"""IDEA-120, line 1 of the plan: do the two separately written programs agree? (goal G317, 2026-12-28)

Reads the two saved tables, one row per session, and prints only the largest differences, never a value.

    python .../compare.py first.parquet second.parquet
"""

import re
import sys

import pandas as pd


def same_names(second: pd.DataFrame) -> pd.DataFrame:
    """The second table with the first one's column names and dates."""
    b = second.rename(
        columns=lambda c: re.sub(r"^weight ", "", re.sub(r"^traded ", "trade ", c))
    )
    return b.set_axis(pd.DatetimeIndex(b.index)).astype(float)


def differences(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """Per column: rows on which switches or trades differ, and the largest gap of numbers."""
    if not a.index.equals(b.index):
        raise SystemExit(
            f"sessions differ: {len(a)} and {len(b)}, {len(a.index.symmetric_difference(b.index))} not shared"
        )
    missing = sorted(set(a.columns) ^ set(b.columns))
    if missing:
        raise SystemExit(f"columns in one table only: {missing}")
    rows = []
    for c in a:
        x, y = a[c].astype(float), b[c].astype(float)
        rows.append(
            (
                c,
                int(((x - y).abs() > 1e-8).sum() + (x.isna() != y.isna()).sum()),
                float((x - y).abs().max()),
            )
        )
    return pd.DataFrame(
        rows, columns=["column", "sessions that differ", "largest gap"]
    ).set_index("column")


def disagreements(a, b, at: str = "") -> list:
    """Where two nested results differ: other keys, other words, or numbers more than 1e-6 apart."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = [f"{at}/{k}: in one result only" for k in sorted(set(a) ^ set(b))]
        return out + [
            x for k in a if k in b for x in disagreements(a[k], b[k], f"{at}/{k}")
        ]
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{at}: {len(a)} and {len(b)} rows"]
        return [
            x
            for i, (p, q) in enumerate(zip(a, b))
            for x in disagreements(p, q, f"{at}/{i}")
        ]
    number = (int, float)
    if all(isinstance(v, number) and not isinstance(v, bool) for v in (a, b)):
        return [] if abs(a - b) <= 1e-6 else [f"{at}: apart by {abs(a - b):.2e}"]
    return [] if type(a) is type(b) and a == b else [f"{at}: not the same"]


if __name__ == "__main__":
    first, second = pd.read_parquet(sys.argv[1]), same_names(
        pd.read_parquet(sys.argv[2])
    )
    # the first shows L as read at the close, the second as in force at the open: one row apart by naming
    first["L"], second.loc[second.index[0], "L"] = first["L"].shift(1), float("nan")
    only = sorted(set(first) - set(second))
    print(
        f"{len(only)} columns only the first program saves (weights and trades of the mixes)"
    )
    d = differences(first.drop(columns=only), second)
    print(d.to_string())
    print("AGREE" if (d["sessions that differ"] == 0).all() else "DIFFER")
