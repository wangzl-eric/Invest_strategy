"""G213: give every curve the home page draws on a strategy card's cover a model id (G146), before drawing it.

Run once from the repo root: ``python docs/plans/2026-12-21_g213_home_redesign/register_cover_models.py <ledger.db> <data dir>``.
It reads the ledgers read-only and the saved runs under ``data/``, picks each card's cover run as the page does
(``alpha_research.research_pack.home.curves.choose``), and appends to ``alpha_research/research/lineage/models.yaml`` one
entry for the curve and one for the line it has to beat, for every cover with a saved curve whose run has no entry yet.
Ids start at M-150 (M-140 is taken on an open branch). Nothing else is written.
"""

import subprocess
import sys
from pathlib import Path

import yaml

from alpha_research.research_pack.home import curves, records
from alpha_research.research_pack.home.pipeline import cards as ideas_cards

REG = Path("alpha_research/research/lineage/models.yaml")
START = 150


def main(db: str, data: str) -> None:
    runs = records.runs(Path(db))
    _, pool = records.read(Path(db))
    models = yaml.safe_load(REG.read_text(encoding="utf-8"))
    have = {m.get("run") for m in models}
    used = {int(m["id"][2:]) for m in models}
    zh = (
        yaml.safe_load(
            Path("alpha_research/research/cards_zh.yaml").read_text(encoding="utf-8")
        )
        or {}
    )
    zh = zh.get("cards", zh)
    slugs = {
        k: v[0]
        for k, v in ideas_cards(
            Path("knowledge/reports/IDEAS.md").read_text(encoding="utf-8")
        ).items()
    }

    def text(p):
        return subprocess.run(
            ["git", "show", f"HEAD:{p}"], capture_output=True, text=True
        ).stdout

    reader = curves.Reader(Path(data))
    covers = curves.covers(
        runs, pool, sorted({c for r in runs for c in r["ideas"]}), reader, text, {}
    )
    n, out = START, []
    for card, c in sorted(covers.items()):
        if c.problem or c.run in have or c.kind not in ("screen", "condition"):
            continue
        name = (
            (zh.get(card) or {}).get("zh")
            if isinstance(zh.get(card), dict)
            else zh.get(card)
        )
        name = name or slugs.get(card, card)
        sid = c.run.split("@")[0]
        folder = (
            "alpha_research/research/conditions/"
            if c.kind == "condition"
            else "alpha_research/research/signals/"
        ) + sid
        studies = [folder] if Path(folder).exists() else []
        while n in used:
            n += 1
        me = f"M-{n:03d}"
        used.add(n)
        kind = "overlay" if c.kind == "condition" else "signal"
        what = "加门控的账" if c.kind == "condition" else "信号组合"
        out.append(
            {
                "id": me,
                "name": f"{card} {name}：{what}（{curves.KIND_ZH[c.kind]} {sid}）",
                "kind": kind,
                "parent": None,
                "change": f"{curves.KIND_ZH[c.kind]}记录的{what}，扣成本后的每日收益；研究主页策略卡片的封面（G213）",
                "card": card,
                "studies": studies,
                "prs": [],
                "status": "tested" if c.verdict == "PASS" else "rejected",
                "first_seen": c.date,
                "run": c.run,
                "uncertain": "backfilled by G213 from the signal ledger; the PR that recorded the run is not pinned",
            }
        )
        while n in used:
            n += 1
        used.add(n)
        base = "不加门控的同一本账，按记录的系数调到同样波动" if c.kind == "condition" else "同一组 ETF 等额做多"
        out.append(
            {
                "id": f"M-{n:03d}",
                "name": f"{card} 的比较对象：{base}（{curves.KIND_ZH[c.kind]} {sid}）",
                "kind": "benchmark",
                "parent": None,
                "change": f"{curves.KIND_ZH[c.kind]}记录的比较对象：{base}",
                "card": card,
                "studies": studies,
                "prs": [],
                "status": "benchmark",
                "first_seen": c.date,
                "run": f"{c.run}#对照",
                "uncertain": "backfilled by G213 from the signal ledger; the PR that recorded the run is not pinned",
            }
        )
    if not out:
        print("nothing to add")
        return
    block = "\n# ---- G213: the curves on the research home page's strategy cards (screens and condition tests) --------------------\n"
    for m in out:
        block += "\n" + yaml.safe_dump(
            [m], allow_unicode=True, sort_keys=False, width=200
        )
    REG.write_text(
        REG.read_text(encoding="utf-8").rstrip("\n") + "\n" + block, encoding="utf-8"
    )
    print(f"added {len(out)} entries, {out[0]['id']} to {out[-1]['id']}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
