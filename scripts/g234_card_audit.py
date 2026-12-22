"""G234 phase 1: the audit of every card that has a result (2026-12-22, researcher bond-state).

Reads only. The cards, their covers and their reports come from the research home page's own view
(``alpha_research.research_pack.home``: ``origin/main`` plus the main checkout's ``data/``), so the table says what
the page shows. Saved series are looked for in the card's study folder (committed or not) in the main checkout and
in every worktree, and under ``data/signal_runs/_eda/<card>/``. Nothing is computed again and nothing is written
but the table.

    PYTHONPATH=. python scripts/g234_card_audit.py [--repo PATH] [--out FILE]

Finishing kinds (the brief of G234): (a) saved files only; (b) replay of a recorded run; (c) a new book run that
would be a counted trial or a new look; (d) blocked by data.
"""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

# Saved series that are a book's returns or a trade-by-trade P&L, by card (checked by hand, 2026-12-22): a curve can
# be drawn from them without a new run. Other files in the folders are costs, controls or option chains.
BOOK_FILES = {
    "IDEA-071": "real_curve/daily_returns.csv (untracked, main checkout and worktrees)",
    "IDEA-079": "data/straddles.csv (monthly straddle P&L, pi_net1_bp)",
    "IDEA-080": "data/cycles.csv (monthly Treasury option cycles)",
    "IDEA-081": "data/calendars.csv (monthly calendar P&L)",
    "IDEA-082": "data/event_straddles.csv (daily event straddle P&L)",
    "IDEA-095": "results/holdout_daily.csv.gz (committed)",
    "IDEA-096": "results/ladder_daily.csv.gz (committed)",
    "IDEA-106": "results/series_monthly.csv.gz (committed)",
}
# Saved, but the data's terms forbid drawing a series derived from it in the public repo (Cboe, G106/G117).
BLOCKED_BY_TERMS = {
    "IDEA-108": "VX futures settles are Cboe data: no derived series may be drawn in the repo (the page's own note)",
}
# Reasons read by hand where the page's own flag misses the rule that changed (2026-12-22).
STAND_BY_HAND = {
    "IDEA-071": "check: the reason rests on simulated worlds; DX155/156 bar simulation for decisions",
}
STAND = {
    "stopped": "no: it rested on the pass-chance line abolished by DX165",
    "mentions": "check: the shown reason quotes the abolished pass-chance line",
}


def git(repo: Path, *a: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *a], capture_output=True, text=True
    ).stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    repo = Path(args.repo)
    main_checkout = Path(
        git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    ).parent

    from alpha_research.research_pack.home import server

    view = server.make_app(main_checkout).home.view()
    tree = set(
        git(main_checkout, "ls-tree", "-r", "--name-only", "origin/main").split("\n")
    )
    sha = git(main_checkout, "rev-parse", "--short", "origin/main").strip()
    notebooks = {
        p.split("/")[-2]
        for p in tree
        if p.endswith("/notebook.ipynb") and "/research/" in p
    }

    rows, counts, after_eda, missing = [], {}, [], []
    for r in view.rows:
        cover = view.covers.get(r.id)
        has_result = (
            bool(r.trials) or cover is not None or any(e.recommendation for e in r.edas)
        )
        if not has_result:
            continue
        pick = view.picks.get(r.id)
        page = (
            git(main_checkout, "show", f"origin/main:{pick.page.path}")
            if pick and pick.page.where == "repo"
            else ""
        )
        lacks, kinds = [], set()

        def need(what: str, kind: str) -> None:
            lacks.append(f"{what} ({kind})")
            kinds.add(kind)

        # the curve and its benchmark
        if cover is not None:
            if cover.problem:
                need(
                    "curve: saved, the page does not read it"
                    if r.id in BOOK_FILES
                    else "curve",
                    "a" if r.id in BOOK_FILES else "b",
                )
            elif cover.bench_daily is None:
                need("benchmark line (not saved with the review run)", "b")
        elif "data-book-chart=" not in page:
            if r.id in BLOCKED_BY_TERMS:
                need("curve: saved, but " + BLOCKED_BY_TERMS[r.id], "d")
            elif r.id in BOOK_FILES:
                need("curve from the saved series", "a")
            else:
                need("curve: no book series saved", "c")
        # the one report
        if not pick:
            need("HTML report", "a")
        # failure review and notebook
        fr = any(
            ("## 9" in t) or ("Where it failed" in t) or ("Failure review" in t)
            for t in (
                git(main_checkout, "show", f"origin/main:{e.folder}/eda.md")
                for e in r.edas
            )
        )
        if r.bucket == "done" and not fr:
            need("failure review" + ("" if r.edas else " (closed at a screen)"), "a")
        nb = any(f"{e.folder}/eda.ipynb" in tree for e in r.edas) or any(
            t.signal_id in notebooks for t in r.trials
        )
        if not nb:
            need("notebook", "a")
        stands = "open" if r.bucket != "done" else STAND.get(r.old_rule, "yes")
        if stands == "yes" and any(
            w in (r.reason_zh + r.reason)
            for w in ("检出概率", "通过概率", "pass chance", "pass probability")
        ):
            stands = (
                "check: the reason cites a computed detection or pass chance (DX165)"
            )
        stands = STAND_BY_HAND.get(r.id, stands) if r.bucket == "done" else stands
        if r.bucket == "done" and r.old_rule == "stopped":
            kinds.add("c")
        why = (r.reason_zh or r.reason).replace("|", "/").replace("\n", " ")
        if len(why) > 110:
            why = why[:108] + "…"
        finish = ", ".join(sorted(kinds)) if kinds else "complete"
        for k in kinds or {"complete"}:
            counts[k] = counts.get(k, 0) + 1
        if r.bucket == "done" and cover is None and r.edas:
            after_eda.append(r.id)
        if cover is not None and cover.problem:
            missing.append(r.id)
        stage = {"done": "closed", "held": "held", "active": "active"}.get(
            r.bucket, r.bucket
        )
        src = f"{cover.kind_zh}" if cover is not None else ("EDA" if r.edas else "")
        rows.append(
            f"| [{r.id}](http://127.0.0.1:8765/topic/{r.id}) | {stage} · {src} | {'; '.join(lacks) or '—'} | {why} | {stands} | {finish} |"
        )

    head = [
        f"# G234 phase 1: audit of the cards that have a result ({len(rows)} cards, origin/main {sha})",
        "",
        "2026-12-22, researcher bond-state (G234). Generated by `scripts/g234_card_audit.py` from the research home",
        "page's own view; read-only. Kinds: (a) saved files only · (b) replay of a recorded run · (c) a new book run that",
        "would be a counted trial or a new look · (d) blocked by data. A card counts once per kind it needs.",
        "",
        "Counts: " + " · ".join(f"{k}: {counts[k]}" for k in sorted(counts)),
        "",
        f"Curves the page shows as missing ({len(missing)}): {', '.join(missing) or 'none'}.",
        f"Closed after the EDA, no trial ({len(after_eda)}): {', '.join(after_eda)}.",
        "",
        "| card | where it stands | what the page lacks (kind) | why it stopped (the page's own reason) | does the reason stand today | finishing |",
        "|---|---|---|---|---|---|",
    ]
    text = "\n".join(head + rows) + "\n"
    if (
        args.out and Path(args.out).exists()
    ):  # the hand-written re-check section stays (G234, lead 2026-12-22)
        kept = re.search(
            r"<!-- recheck:start -->.*<!-- recheck:end -->",
            Path(args.out).read_text(encoding="utf-8"),
            re.S,
        )
        if kept:
            text += "\n" + kept.group(0) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
