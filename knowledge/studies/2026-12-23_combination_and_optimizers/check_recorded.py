"""With the books as their runs saved them, does the study still give its first numbers? (G302, 2026-12-27)

``optimizers.MENDED`` swaps books with a booking fault for the same trades booked again. This check takes the swap out
again, computes everything with today's code and compares with the ``results.json`` of the commit before any swap, number
by number. So every change in today's ``results.json`` comes from the mended books and from nothing else::

    python knowledge/studies/2026-12-23_combination_and_optimizers/check_recorded.py            # no book mended
    python knowledge/studies/2026-12-23_combination_and_optimizers/check_recorded.py 017 HEAD   # only 017 mended

Exit 0: every number is the same. Reads saved series only and writes nothing in the repo.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import optimizers as op  # noqa: E402
import study  # noqa: E402

#: the last commit on main with the study's numbers from the books as saved
BEFORE = "2d2b0be8"


def differences(a, b, at=""):
    """Every place where two results differ, with both values."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted({*a, *b}):
            yield from differences(a.get(k), b.get(k), f"{at}/{k}")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from differences(x, y, f"{at}/{i}")
    elif a != b:
        yield at, a, b


def main(keep: str = "", commit: str = BEFORE) -> int:
    op.MENDED = {
        k: v for k, v in op.MENDED.items() if keep and k[0].endswith("idea" + keep)
    }
    with tempfile.TemporaryDirectory() as folder:  # never the cache of a real run
        study.CACHE = Path(folder)
        now = json.loads(json.dumps(study.build()))
    was = subprocess.run(
        ["git", "show", f"{commit}:./results.json"],
        cwd=HERE,
        capture_output=True,
        check=True,
    ).stdout
    off = list(differences(json.loads(was), now))
    print(
        f"mended: {sorted(k[0] for k in op.MENDED)}; against {commit}: {len(off)} differ"
    )
    for row in off[:20]:
        print(*row)
    return int(bool(off))


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
