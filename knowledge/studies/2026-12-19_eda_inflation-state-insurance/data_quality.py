"""G168: data-quality checks of the new OECD MEI series for IDEA-104's P7 looks (eda_plan.md §4). Levels only.

The lead's condition (2026-12-19): until the owner signs off the new series, the look markets stay blind. This script
reads only the series' own levels to 2021-12 and reports coverage, start and end dates, gaps inside the span, and
large jumps. It builds no returns, no state, no trend-versus-return view.

Netherlands: IRLTLT01NLM156N does not exist on FRED (the fetch returned nothing, 2026-12-19 03:01 SGT); by the plan's
drop rule the Netherlands leaves the looks, no substitute series (DX146), and its three series were not ingested.
Output: results/data_quality.json. Logged in sandbox_log.jsonl (not a trial, not a counted look).
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
G160 = HERE.parent / "2026-12-19_sandbox_bond-state"
OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"
DROP_IF_START_AFTER = "1995-01"  # plan §4

MARKETS = {
    "CA": ("加拿大", "IRLTLT01CAM156N", "IR3TIB01CAM156N", "SPASTT01CAM661N"),
    "AU": ("澳大利亚", "IRLTLT01AUM156N", "IR3TIB01AUM156N", "SPASTT01AUM661N"),
    "FR": ("法国", "IRLTLT01FRM156N", "IR3TIB01FRM156N", "SPASTT01FRM661N"),
    "SE": ("瑞典", "IRLTLT01SEM156N", "IR3TIB01SEM156N", "SPASTT01SEM661N"),
    "CH": ("瑞士", "IRLTLT01CHM156N", "IR3TIB01CHM156N", "SPASTT01CHM661N"),
}
NOT_ON_FRED = {"NL": ("荷兰", "IRLTLT01NLM156N")}


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


A = _load(
    "g160_abroad", G160 / "run_abroad.py"
)  # load_country, data_checks: the same reader and WARN rules as G160


def log(event: str, **kw):
    rec = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "goal": "G168", "event": event,
           "trial": False, "counted_look": False}  # fmt: skip
    rec.update(kw)
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def one_month_spikes(x, price: bool) -> list:
    """Months whose large jump (G160's thresholds) is undone by at least 80% the month after: bad-print suspects."""
    ch = x.pct_change() if price else x.diff()
    nxt = x.shift(-1) - x
    back = -nxt / (x - x.shift(1))
    hit = (ch.abs() > (0.20 if price else 1.5)) & (back >= 0.8)
    return [str(d.date())[:7] for d in x.index[hit]]


def main():
    OUT.mkdir(exist_ok=True)
    res = {"read_to": "2021-12 (reference month)", "markets": {}, "dropped": {}}
    for c, (cn, *ids) in MARKETS.items():
        f = A.load_country(ids)
        chk = A.data_checks(f, ids)
        for (
            sid
        ) in (
            ids
        ):  # two more level checks: exact-zero prints and months left unchanged (administered rates)
            x = f[sid].dropna()
            chk[sid]["one_month_spikes"] = one_month_spikes(x, sid.startswith("SPASTT"))
            chk[sid]["zero_prints"] = [str(d.date())[:7] for d in x.index[x == 0]]
            unch = (x.diff() == 0).groupby(x.index.year // 10 * 10).mean()
            chk[sid]["unchanged_share_by_decade_over_15pct"] = {
                f"{k}s": round(float(v), 2) for k, v in unch.items() if v > 0.15
            }
        common = max(v["first"] for v in chk.values())
        keep = common <= DROP_IF_START_AFTER
        res["markets"][c] = {
            "name": cn,
            "series": chk,
            "common_start": common,
            "in_looks": keep,
        }
        if not keep:
            late = [s for s, v in chk.items() if v["first"] == common]
            res["dropped"][
                c
            ] = f"common start {common} is after {DROP_IF_START_AFTER} ({', '.join(late)}), plan §4"
        print(
            c,
            common,
            keep,
            {
                s: (v["first"], v["last"], v["missing_inside"], len(v["jumps"]))
                for s, v in chk.items()
            },
        )
    for c, (cn, sid) in NOT_ON_FRED.items():
        res["dropped"][
            c
        ] = f"{sid} does not exist on FRED (fetch returned nothing), plan §4; not ingested"
    res["look_markets"] = [c for c, v in res["markets"].items() if v["in_looks"]]
    (OUT / "data_quality.json").write_text(
        json.dumps(res, indent=1, ensure_ascii=False) + "\n"
    )
    log("data_quality_new_markets", what="levels only to 2021-12: coverage, start/end, gaps, jumps (WARN rules of G160)",
        look_markets=res["look_markets"], dropped=res["dropped"])  # fmt: skip
    print("look markets:", res["look_markets"], "dropped:", res["dropped"])


if __name__ == "__main__":
    main()
