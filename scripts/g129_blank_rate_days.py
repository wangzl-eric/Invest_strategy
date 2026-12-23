"""G129: how many sessions the closed EDAs read a blank FRED value on, and the interest lost.

Dates and rates only: it reads no return and re-runs no check. Each row repeats the line of
the recorded script (``reindex(method="ffill")`` on a frame of several series) and counts
the sessions where it gives a blank although a value had been published.

    python scripts/g129_blank_rate_days.py

The recorded counts were made before G286 (2026-12-23). Since then ``DTWEXBGS`` has one
availability date a week and not one a day, so the rows that load it (IDEA-083, IDEA-085)
may come out different today.
"""

from alpha_research.quant_data.pit import as_of
from knowledge.shared.eda.data import load_etf_panel, load_fred

TAIL = ["VIXCLS", "DTWEXBGS", "DTB3"]
VOL = ["DTB3", "VIXCLS"]
YIELD = ["DGS10", "DTWEXBGS"]
ROWS = [  # card, series the script loaded together, the one it read, first and last session
    ("IDEA-085, every session", TAIL, "DTB3", "1993-01-29", "2025-09-30"),
    ("IDEA-085, its four books", TAIL, "DTB3", "2010-07-01", "2025-09-30"),
    ("IDEA-087, the look not run", VOL, "DTB3", "1993-01-29", "2021-12-31"),
    ("IDEA-087, the VIX", VOL, "VIXCLS", "1993-01-29", "2025-09-30"),
    ("IDEA-083, ten-year yield", YIELD, "DGS10", "2000-01-03", "2025-09-30"),
    ("IDEA-083, the dollar", YIELD, "DTWEXBGS", "2006-01-04", "2025-09-30"),
]


def main() -> None:
    sessions = load_etf_panel(["SPY"])["ret"].index
    print("| read by | series | sessions | blank | interest lost, bp a year |")
    print("|---|---|---|---|---|")
    for card, ids, sid, first, last in ROWS:
        days = sessions[(sessions >= first) & (sessions <= last)]
        values = load_fred(ids)[sid]
        read, known = values.reindex(days, method="ffill"), as_of(values, days)
        blank = read.isna() & known.notna()
        assert (read[~blank].dropna() == known[~blank].dropna()).all()
        lost = ""
        if sid == "DTB3":  # percent a year, paid over 252 sessions
            per_year = (known[blank] / 100 / 252).sum() / (len(days) / 252)
            lost = f"{per_year * 1e4:.1f} of {known.mean() * 100:.0f}"
        print(f"| {card} | {sid} | {len(days):,} | {int(blank.sum())} | {lost} |")


if __name__ == "__main__":
    main()
