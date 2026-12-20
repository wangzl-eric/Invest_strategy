# Research home page (G191): plan

2026-12-20, researcher spare-1, for the research lead. Written before any code. Owner's request by voice the same
evening: one page they open themselves, live, to steer how research work and effort are spread.

## 1. What the owner gets

`http://localhost:8765/`, in Chinese, readable on a phone, local only. Sections, in this order:

1. **现在** (top): what is in progress, what waits on the owner, this week's research-against-process split.
2. **等你决定**: items from the lead's queue file, and the charter's open questions.
3. **研究管线**: every IDEAS card by stage, in lists 进行中, 排队, 搁置, 已完成.
4. **精力分布**: where the work goes (section 5).
5. **团队在做什么**: goals from the lead's queue file.
6. **研究主题**: one thread per topic (section 6). Second priority: built after 1 to 5 pass their tests.
7. **原则**: the ten principles with 为什么 and 案例; glossary, stage lines and open questions folded below.
8. **数据从哪来**: each source, when it was read, how fresh it is. Links: Notion hub, GitHub index, JupyterLab, reports.

## 2. Live, not a built file

- `python -m alpha_research.research_pack home serve` is a standard-library server on 127.0.0.1:8765. It replaces
  `python -m http.server` in `scripts/research.sh`, so `make research` starts it; `make home` starts it alone.
- `/` is drawn from the sources on request. The page asks for a new copy every 60 seconds and redraws in place, keeping
  open folds. A source that has not changed is not parsed again; its 读取时间 is the last time it was checked.
- The rest of the browser folder is served at its present paths. `index.py` is not touched: the existing test overview
  stays `index.html`, and every existing page stays byte-identical.
- It refuses a request whose Host is not localhost, and lists no folder. It reads `signal_ledger` and `strategy_pool`
  only (the same database holds account tables), through a read-only connection.
- `home build --out FILE` writes an optional single-file copy, marked as a copy with its build time.

**Where facts are read from.** The main checkout is 1,240 commits behind `origin/main` and holds the owner's
uncommitted files, so a page read from it would show November's cards. Repository facts are read from the `origin/main`
commit itself, never from a working tree. The server runs `git fetch origin main` every 10 minutes and shows the age of
the last one. Real-time: the ledger, the pool, the lead's files. As of the last fetch: everything in git.

**Keeping it up (proposal for the owner, not installed).** A launchd job that starts the server at login and restarts it
from a small dedicated checkout of `origin/main`. Nothing that runs at login is installed without the owner's word.

## 3. 原则 without drift

`alpha_research/research/methodology_zh.yaml`, committed: one entry per charter id (P, GL and stage lines) with the
Chinese text and a hash of the English block it translates. `home check` and a unit test on the real files fail when an
id is missing or extra, or when the English changed after the translation. `home stamp <id>` records a re-translation.
The page marks a stale entry 译文待更新 and shows the English. The English charter stays the only authority. The principles'
Chinese is the lead's text of 2026-12-20. Not wired into pre-commit: that needs the owner's word.

`alpha_research/research/cards_zh.yaml` holds one Chinese line per card. A card without one shows its English slug and is
counted on the page; it does not fail a check. An id that is not a card does.

## 4. Stages

A card's stage is the furthest step for which a record exists: 想法 → 探索分析 → 预检 → 筛选 → 对抗性审查 → 正式评审 → 策略池.

| Record | Stage |
|---|---|
| a card only | 想法 |
| an EDA folder (`eda_plan.md`, `eda.md`) | 探索分析 |
| a spec without a ledger row | 预检, with clear, hold or none |
| a ledger row that is a trial (not an EDA look, not a re-run) | 筛选, with its verdict |
| a `proposal.md` with a go or no-go | 对抗性审查 |
| a pool manifest naming the card | 正式评审 |
| a `strategy_pool` row | 策略池, with its state |

Which list: **已完成** when the card is in the graveyard, failed a trial, was closed at triage, or the lead decided close;
**进行中** when an EDA or spec is open and its files moved in the last 14 days, or the queue file names the card as
running; **搁置** when open work has not moved for 14 days, or the card names a blocker; **排队** otherwise. Every stopped
or held card shows its reason in one line, quoted from the record it came from.

## 5. 精力分布

- **PRs merged a week, by kind**: research output, process, data, tooling. From first-parent merges of `origin/main`.
  The rule is stated on the page: the title decides first, then the files. Files every PR touches (tracker, generated
  indexes, tests) do not count. What no rule decides is listed as 未分类, never guessed.
- **Trials and looks a week** from the signal ledger, and formal reviews from the pool; trial budget used, only when the
  lead's plan file is for the present week, else the page says the plan is out of date.
- **Cards by stage and by theme**; **who is on what** from the queue file.

Every table and chart carries its date range and source. Counting PRs measures pieces of work, not hours; the page says so.

## 6. 研究主题 (second priority)

One page per card, `/topic/IDEA-NNN`, newest first, with links to its family: cards joined by inspired-by links and by
parent models in the lineage registry. Entries: card created and edited, EDA plan and result, pre-checks, trials and
looks, reports and versions, tracker entries and merged PRs that name the card. Decisions (DX ids) named in those
records are listed with where they are named; their text lives in Notion. Each entry is marked **记录** (ledger, commit) or
**摘要** (someone wrote it). Discussions outside the repo are not scraped: they come from the notes file below.

## 7. The bridge: two small files the lead writes (proposal)

In `~/.claude/research-lead/team/`, read if present; without them the page says 没有队列文件. The repo holds the schema, a
validator (`home check-bridge`) and a writer (`home queue ...`, `home note ...`); the lead wires them.

- `queue.json`: `schema_version`, `updated_at`, `goals` (`id`, `who`, `status` running | queued | review | blocked | done,
  `line`, `kind` research | process | data | tooling, optional `pr`, `cards`), `waiting_on_owner` (`id`, `question`, `since`,
  optional `default`, `link`).
- `topic_notes.json`: `schema_version`, `notes` (`topic` IDEA-NNN, `date`, `who`, `text`, optional `link`).

## 8. Checks

- Unit tests on a fixture repository: each stage and list, a stopped card's reason, a missing, broken or stale queue
  file, PR kinds with an unclassified one, the Host refusal, no path outside the served folders, HTML escaping.
- The charter and card files checked on the real repository. The existing research-pack tests pass; exit codes read.
- The existing generator run on `main` and on this branch gives the same files (stamps aside).
- The page looked at in a browser at desktop and phone width.

## 9. Not done here

No card, ledger, gate, config or Notion change; no login job; no pre-commit hook; nothing published to the web.
