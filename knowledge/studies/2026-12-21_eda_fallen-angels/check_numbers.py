"""Check every number in the reading lines of the exploration page against the saved results (G245, 2026-12-22).

    python knowledge/studies/2026-12-21_eda_fallen-angels/check_numbers.py          # exit 1 on any mismatch
    python knowledge/studies/2026-12-21_eda_fallen-angels/check_numbers.py --list   # the numbers of each line

The lines are the page's top box, every "说明什么" line of sections 1-6 and every finding of section 8 (section 7 is
the earlier page, carried over unchanged, and is not checked). Each number has its key in claims.py beside this file;
the machinery is knowledge/shared/eda/number_check.py. build_exploration_page.py runs this check after it writes the
page and exits 1 when it fails.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from knowledge.shared.eda import number_check  # noqa: E402

R = HERE / "results" / "exploration"
PAGE = HERE / "2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html"


def data() -> dict:
    d = {f"s{i}": json.loads((R / f"section{i}.json").read_text()) for i in range(2, 7)}
    # ICE's high-yield spread as aggregates only
    d["hy"] = json.loads((R / "hy_oas_aggregate.json").read_text())
    return d


def check(list_only: bool = False) -> int:
    from claims import CLAIMS  # noqa: E402  (beside this file)

    return number_check.main(PAGE.read_text(), CLAIMS, data(), list_only=list_only)


if __name__ == "__main__":
    raise SystemExit(check("--list" in sys.argv[1:]))
