"""Split the unit suite into CI shards by test file, and the coverage settings of the combined run (G217, 2026-12-21).

    python scripts/ci_test_shards.py files <shard> <of>   # the test files of one shard, space-separated
    python scripts/ci_test_shards.py show <of>            # every shard with its files and expected seconds
    python scripts/ci_test_shards.py coveragerc           # a .coveragerc with pytest.ini's --cov sources and threshold

Every ``tests/unit/test_*.py`` goes to exactly one shard, whether or not it has a timing: a new file
gets the median weight. The timings in ``.github/ci_test_durations.json`` only balance the shards;
a stale table makes a shard slower, it never leaves a test out. Files are packed longest first into
the shard with the least time so far; ties go to the lower shard, so the split is the same on every runner.

The shards run with ``--cov-fail-under=0``; one job per Python version combines their coverage data and
applies pytest.ini's threshold to the whole suite, with the sources read from pytest.ini (no second list).
"""

from __future__ import annotations

import configparser
import json
import shlex
import statistics
import sys
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests" / "unit"
DURATIONS = ROOT / ".github" / "ci_test_durations.json"
PYTEST_INI = ROOT / "pytest.ini"


def test_files() -> List[str]:
    return sorted(p.name for p in TESTS.glob("test_*.py"))


def weights(files: List[str]) -> Dict[str, float]:
    known = json.loads(DURATIONS.read_text()) if DURATIONS.exists() else {}
    timed = [known[f] for f in files if f in known]
    default = statistics.median(timed) if timed else 1.0
    return {f: float(known.get(f, default)) for f in files}


def shards(of: int) -> List[List[str]]:
    if of < 1:
        raise SystemExit("the number of shards is at least 1")
    files = test_files()
    weight = weights(files)
    bins: List[List[str]] = [[] for _ in range(of)]
    load = [0.0] * of
    for name in sorted(files, key=lambda f: (-weight[f], f)):
        i = min(range(of), key=lambda k: (load[k], k))
        bins[i].append(name)
        load[i] += weight[name]
    taken = [f for b in bins for f in b]
    assert sorted(taken) == files and len(set(taken)) == len(
        files
    ), "a test file is missing or repeated"
    return [sorted(b) for b in bins]


def coverage_settings() -> Dict[str, object]:
    ini = configparser.ConfigParser()
    ini.read(PYTEST_INI)
    opts = shlex.split(ini["pytest"]["addopts"])
    sources = [o.split("=", 1)[1] for o in opts if o.startswith("--cov=")]
    under = [o.split("=", 1)[1] for o in opts if o.startswith("--cov-fail-under=")]
    if not sources or not under:
        raise SystemExit("pytest.ini names no --cov source or no --cov-fail-under")
    return {"source": sources, "fail_under": under[-1]}


def coveragerc() -> str:
    cfg = coverage_settings()
    return (
        "[run]\nsource =\n"
        + "".join(f"    {s}\n" for s in cfg["source"])
        + f"\n[report]\nfail_under = {cfg['fail_under']}\nprecision = 2\n"
    )


def main(argv: List[str]) -> int:
    if len(argv) == 3 and argv[0] == "files":
        shard, of = int(argv[1]), int(argv[2])
        if not 1 <= shard <= of:
            raise SystemExit(f"shard {shard} is not one of 1..{of}")
        print(" ".join(f"tests/unit/{f}" for f in shards(of)[shard - 1]))
    elif len(argv) == 2 and argv[0] == "show":
        all_ = shards(int(argv[1]))
        weight = weights(test_files())
        for i, b in enumerate(all_, 1):
            print(f"shard {i}: {len(b)} files, about {sum(weight[f] for f in b):.0f} s")
    elif argv == ["coveragerc"]:
        print(coveragerc(), end="")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
