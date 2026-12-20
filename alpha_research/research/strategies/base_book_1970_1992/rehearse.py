# 2026-12-13: created by researcher ml-lit-basis (lead goal G127), after the freeze and before the run.
"""A rehearsal of the one run: the frozen code from start to finish on made-up prices.

It builds a stand-in lake in a temporary folder. File names, columns, types, dates, series names and contract codes are the
real ones; every price, yield and return is a random number, and the real value columns are never loaded. The frozen files
are copied beside it, so nothing is written here or in the shared data folder. The result means nothing. What it shows is
that the loader finds its inputs, that the calendars fit together, that no figure comes out empty and that a second run is
refused.

    PYTHONPATH=. python alpha_research/research/strategies/base_book_1970_1992/rehearse.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, List

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

HERE = Path(__file__).resolve().parent
FRENCH = "ken_french/factors/us/native/table={}/part-000.parquet"
YIELD = "fred/macro/global/native/series_id=DGS10/part-000.parquet"
FUTURES = (
    "pysystemtrade/futures_chain/pst/native/table={}/instrument={}/part-000.parquet"
)
KNOWN = {"date", "series", "value_available_at", "ts", "session_date"}
KNOWN |= {"price_contract", "carry_contract", "forward_contract"}
GO = {
    "lead_go": "rehearsal on made-up prices",
    "owner_words_on_the_count": "rehearsal on made-up prices",
    "n_trials": 1,
    "evidence_tier": "novel",
    "stock_returns_signed_off": "rehearsal on made-up prices",
}


def stand_in(real: Path, fake: Path, rel: str, rng: np.random.Generator) -> None:
    """One file with the real names, types and dates, and random numbers where the values were."""
    schema = pq.ParquetFile(real / rel).schema_arrow
    known = pq.read_table(real / rel, columns=[c for c in schema.names if c in KNOWN])
    n = known.num_rows
    if rel == YIELD:
        made = np.clip(7 + np.cumsum(rng.normal(0, 0.025, n)), 1.5, 16.0)
    elif "series" in schema.names:
        bills = np.array(known["series"].to_pylist()) == "RF"
        daily = "daily" in rel
        made = np.where(
            bills,
            0.0002 if daily else 0.0045,
            rng.normal(0, 0.01 if daily else 0.04, n),
        )
    else:
        made = 50 * np.exp(np.cumsum(rng.normal(0, 0.012, n)))
    if "series" not in schema.names:
        made[rng.random(n) < 0.02] = np.nan
    columns = [
        known[c] if c in KNOWN else pa.array(made, type=schema.field(c).type)
        for c in schema.names
    ]
    (fake / rel).parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table(columns, schema=schema), fake / rel)


def empty(x: Any, at: str = "") -> List[str]:
    if isinstance(x, dict):
        return [e for k, v in x.items() for e in empty(v, f"{at}/{k}")]
    return [at] if x is None or x != x else []


def main() -> None:
    from alpha_research.quant_data.qconfig import QuantDataSettings

    real = Path(QuantDataSettings.from_env().data_lake_root) / "clean"
    markets = yaml.safe_load((HERE / "design.yaml").read_text())["instruments"]
    names = [FRENCH.format(t) for t in ("ff3_daily", "ff3_monthly")] + [YIELD]
    for m in markets["basket"]["markets"]:
        names += [FUTURES.format(t, m) for t in ("adjusted", "multiple")]
    with tempfile.TemporaryDirectory() as tmp:
        root, study = Path(tmp), Path(tmp) / "study"
        rng = np.random.default_rng(127)
        for rel in names:
            stand_in(real, root / "lake/clean", rel, rng)
        study.mkdir()
        for f in ("design.yaml", "book.py", "run.py", "FROZEN.json"):
            shutil.copy(HERE / f, study)
        (study / "go.yaml").write_text(yaml.safe_dump(GO))
        me = ["-c", "user.name=rehearsal", "-c", "user.email=rehearsal@example.invalid"]
        for step in (
            ["init", "-q"],
            ["add", "-A"],
            [*me, "commit", "-qm", "rehearsal"],
        ):
            subprocess.run(["git", "-C", str(study), *step], check=True)
        os.environ["DATA_LAKE_ROOT"] = str(root / "lake")
        assert Path(QuantDataSettings.from_env().data_lake_root) == root / "lake"
        spec = importlib.util.spec_from_file_location(
            "g127_rehearsal", study / "run.py"
        )
        run = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = run
        spec.loader.exec_module(run)
        run.shared_path = lambda *parts: root.joinpath("shared", *parts)
        shown = run.go_once(study)["shown_not_deciding"]
        saved = json.loads((study / "result.json").read_text())
        print("finished on made-up prices; its verdict means nothing")
        print("first trade:", shown["first_trade"])
        basket = list(shown["markets_in_basket"].items())
        print("markets in the basket:", basket[0], "to", basket[-1])
        print("figures that came out empty:", empty(saved) or "none")
        try:
            run.go_once(study)
        except run.NotReady as why:
            print("a second run is refused:", why)


if __name__ == "__main__":
    main()
