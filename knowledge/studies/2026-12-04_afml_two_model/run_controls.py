# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""All step 8 controls back to back, stopping at a failed control (plan.md s.8, s.12 S).

Stops on: an IC 0 line above 2/20 (either shape, either model), the per-ETF IC 0.05 line below 16/20, or
a failed negative control. A missed date-level or (H)(I)(J) line marks that item "below detection" in the
plan's own words and the chain goes on. Nothing here is a real read.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/run_controls.py <cache.pkl> <work_dir>
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/run_controls.py <cache.pkl> <work_dir> rest
"""

from __future__ import annotations

import subprocess
import sys
import time

import base  # first: it puts the G49 and G52 study folders on the path
import loader

WORKERS = "5"


def run(script: str, *args: str) -> None:
    print(
        time.strftime("%H:%M"),
        script,
        args[0],
        args[2] if len(args) > 2 else "",
        flush=True,
    )
    subprocess.run(
        [sys.executable, "-W", "ignore", str(base.HERE / script), *args], check=True
    )


def wait_for(pattern: str) -> None:
    while subprocess.run(["pgrep", "-f", pattern], capture_output=True).returncode == 0:
        time.sleep(60)


def planted_ok(name: str, label: str) -> None:
    """Stop unless this label's planted lines that stop a run all pass."""
    r = loader.results(name)
    r = r[r["label"] == label]
    must = r[(r["ic"] == 0) | ((r["kind"] == "etf") & (r["ic"] > 0))]
    print(r.to_string(index=False), flush=True)
    if len(must) != 3 or not must["pass"].all():
        sys.exit(f"stop: a planted control of {label} failed ({name})")


def main(cache: str, work: str) -> None:
    first, second = base.LABELS
    wait_for("controls.py planted .* " + first)
    for label in (first, second):
        run(
            "controls.py", "planted", cache, label, WORKERS
        )  # resumes: finished draws are skipped
        run("controls.py", "summary")
        planted_ok("controls_planted_summary.csv", label)
    for label in base.LABELS:
        run("controls_items.py", "negative", cache, label, "4")
        run("controls_items.py", "summary")
        r = loader.results("controls_negative_summary.csv")
        if not r[r["label"] == label]["pass"].all():
            sys.exit(f"stop: the negative control of {label} failed")
    rest(cache, work)


def rest(cache: str, work: str) -> None:
    """(H)(I)(J) and model two. Run on its own after the negative control stopped the chain (lead
    2026-12-05 19:22 SGT: controls only, while the owner decides; plan.md s.12 X)."""
    for label in base.LABELS:
        run("controls_items.py", "items", cache, label, WORKERS)
    run("controls_items.py", "summary")
    for label in base.LABELS:
        path = f"{work}/g55_m2_{label}.pkl"
        run("model_two.py", "signals", cache, label, path)
        run("model_two.py", "planted", path, label, WORKERS)
        run("model_two.py", "summary")
        planted_ok("controls_planted_m2_summary.csv", label)
    print("all controls ran", flush=True)


if __name__ == "__main__":
    (rest if sys.argv[3:] == ["rest"] else main)(*sys.argv[1:3])
