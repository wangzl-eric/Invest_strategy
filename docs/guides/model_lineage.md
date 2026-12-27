# Model lineage: the registry, the inspired-by line and the Obsidian map

<!-- 2026-12-16: created by researcher env-arm64 (lead goal G146; owner "按建议做" to the lead's plan). -->

The owner could not tell which model a page tests ("要不就是候选，要不是底仓，乱七八糟的") and wants to see which model
grew from which, and which idea inspired which, as a mind map. Three pieces do that.

## 1. The model registry

`alpha_research/research/lineage/models.yaml` holds one entry for every model a return curve has been drawn for:
books, candidates, rungs of an allocator ladder, modules, signals, overlays and benchmarks.

| Field | What it holds |
|---|---|
| `id` | `M-NNN`, permanent, never reused or renumbered |
| `name` | plain Chinese that says what the model is; never a rank (第一名, 候选主角) or a code alone |
| `kind` | `book`, `candidate`, `rung`, `module`, `signal`, `overlay` or `benchmark` |
| `parent` | the id it was derived from, or `null` for the start of a line |
| `change` | one line: what differs from the parent |
| `card` | the IDEAS card (`IDEA-NNN`) or `null` |
| `studies`, `prs` | repo paths and PR numbers |
| `status` | `recorded` (formal review), `tested` (exploration or training years), `rejected`, `benchmark`, `superseded`, `running`, `not_run` (designed, never run) |
| `first_seen` | the date the model was first drawn |
| optional | `short` (G284: what a legend or a colour key writes after the id, Chinese, at most 12 characters; the page shows `name` without it), `strategy_id`, `runner`, `run` (pool entries); `curve` (G237: `<committed .csv/.csv.gz>#<column>[-<column>][:excess][@<from>:<to>]`, the saved daily returns a late run's cover draws; `-<column>` takes cash off, `:excess` says the column is above cash already, so nobody takes it off again (G278); needs `run`, checked for file and column; a line to beat is its own `benchmark` entry whose `run` is `<run>#对照`); `on_branch` (its study is on an unmerged PR branch); `uncertain: <reason>` |

A fact that cannot be pinned from the repo is written as `uncertain: <reason>`, never guessed.

**Add the model before you draw it.** `knowledge.shared.book_chart.BookSpec` refuses a curve name that does not start
with an existing id: `BookSpec("M-010 旧底仓：风险平价＋趋势门控", ...)`. The text after the id may be shorter than the
registry name, but it must still say what the model is. Made-up data (example pages, tests) starts with `示例` instead.
`python -m knowledge.shared.book_chart check <page>` refuses a book_chart page whose curves lack an id, so an older page
is migrated when it is next changed (pre-commit checks new and changed pages only).
The chart opens with every curve at the same 10% volatility a year (G275, G276), so pass `cash=` for books that hold cash
or `BookSpec(..., excess=True)` for returns above cash; `same_vol="not-a-contest"` with its reason is the one exception.
The benchmark lines the website adds to these charts are registry models too ([benchmark_lines.md](benchmark_lines.md)).

## 2. The inspired-by line on IDEAS cards

Every card in `knowledge/reports/IDEAS.md` has one line right under `*source:*`:

    *inspired by:* [IDEA-095](#idea-095) · M-010 · M-030 · 来源：负责人的方向、平台研究 （补记）

- Cards it grew from, as anchor links; registry models it grew from, as `M-NNN`.
- The kind of outside source: 论文, 报告摘要, 负责人的方向, 研究简报, 平台研究, 研究计划. Never the text of a report.
- `（补记）` ends a line written after the card; `（推断）` follows a link read from another card's related line
  ("the follow-up", "the parent") rather than from this card's own source line.

The 94 cards of 2026-12-16 were backfilled by `alpha_research.lineage.ideas.write_backfill` from each card's source line
(16 links, all named there) and the related lines of all cards (no further link). A card whose source names only
papers or reports has no card or model link; that is what the card says, not a gap filled in.

## 3. Checks

```bash
python -m alpha_research.lineage check        # registry + inspired-by links; pre-commit hook check-lineage
python scripts/check_ideas_integrity.py       # includes the inspired-by check
python -m alpha_research.lineage list         # one line per model
```

The registry check refuses: a missing field, an id used twice, a parent that does not exist, a parent chain that loops,
a rank-only name, an unknown kind or status, a card that is not in IDEAS.md, and a study path that does not exist
(unless `on_branch` names the PR branch it lives on), and a `run` with a `#` part whose bare run has no entry: the book a run
tests carries the bare run, the line it has to beat `<run>#对照`, any further line `<run>#<name>` (G277).

## 4. The Obsidian map

```bash
python -m alpha_research.lineage export                    # default vault: ~/PA Investment/研究谱系
make lineage                                               # check, then export
make lineage VAULT="/some/other/folder"
```

The export writes one note per model (`模型/`) and per card (`想法卡/`), with YAML frontmatter `parent`, `children`,
`inspired_by` as wikilinks and tags `kind/<kind>` and `status/<status>`, the one-line change and status in the body, and
an index note `研究谱系 索引.md` with the family tree. The first export also writes `.obsidian/graph.json` with one
colour per kind; later exports leave it to the owner.

- The vault lives outside the repo and is never committed. The exporter refuses a folder inside the repo and any
  non-empty folder it did not make (it marks its own with `.lineage-vault`), so the owner's other vaults are never
  touched.
- Each export rewrites its notes and removes the notes of models, cards or studies that are gone.

**Studies and reports (G152, owner by voice 2026-12-16: every new idea or result, and the report index, in Obsidian).**
The export also writes:

- `研究/`: one note per study folder, read from its `study.yaml`: question, kind, status, verdict, next step, data cutoff,
  date, its report and pages as GitHub links, the cards it names and the models whose `studies:` name it. Cards and models
  link back to it. Tags `study`, `study/<kind>`, `studystatus/<status>`.
- `报告索引.md`: every owner page (html under `knowledge/studies` and `docs`) and `report*.md`, newest first, with date,
  title, study and cards; and, when `--digests DIR` is given, the research lead's daily digests in that folder (read only,
  outside the repo, linked as local files). `make lineage` passes `~/.claude/research-lead/team/digests`.
- New colour groups (`study`, `report`) are added to `.obsidian/graph.json` once; a group the owner removed is not added
  again (`.lineage-graph` records what was offered).

Run `make lineage` after a new card, study or page lands, so the vault shows it.
- Once: open Obsidian, choose "Open folder as vault", pick `~/PA Investment/研究谱系`, then open the graph view.
