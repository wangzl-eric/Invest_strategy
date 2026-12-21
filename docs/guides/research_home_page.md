# The research home page

*2026-12-21, goal G191. Design: [`docs/plans/2026-12-20_research_home_page_plan.md`](../plans/2026-12-20_research_home_page_plan.md).*

One local page where the owner sees the principles, every research card by stage, where the work goes, what the team is on
and what waits for them. It is served live, in Chinese, on this machine only.

```bash
make home        # the home page and the research browser on http://localhost:8765/
make research    # the same server, after rebuilding the browser, plus JupyterLab
```

| address | shows |
|---|---|
| `/` | the home page; an open page asks for changes every minute |
| `/topic/IDEA-105` | one card's thread: its last report, then every record about it, newest first |
| `/topic/IDEA-105/family` | the threads of all cards it grew from, or that grew from it, merged |
| `/research_browser/index.html` | the research browser, at its old address |
| `/repo/<path>` | a committed report page, read from `origin/main` |
| `/reports/<name>` | a page of the owner's reports folder (`RESEARCH_REPORTS_DIR`) |

## Layout (G213)

*2026-12-21, goal G213: the rendering was redrawn; every number and every source stayed as in G191.*

The page is a control panel, up to 1280 px wide, one column on a phone. Light and dark follow the system.

- A fixed top bar holds the title, the read time, a mark (实时 on the server, 静态副本 in the static copy) and the section links.
- The first row has five tiles, each one number with a label and a line under it: cards in progress, cards that ever
  passed a trial, this week's trials (with the weekly cap when the lead's plan file gives one), PRs merged this week,
  and questions waiting on the owner.
- **等你决定.** One card per question, the most useful first: the lead's `rank` where it gave one, then the longest
  waiting. The lead's `reply` is highlighted as a phrase the owner can say back. The charter's open questions follow
  as smaller cards.
- **研究管线** is a board with one column per stage: idea, EDA, screen (with pre-check), review (with adversarial
  review), pool. Every card that is not a method card sits in exactly one column. Its pill says where it stands:
  等你决定 (an open question names it), 等主管决定, 在做, 停住, 排队 or 已结束. Each pill is a dot and a word, so
  colour never carries the meaning alone. Stopped and finished cards fold under their column. The old lists with each
  card's reason, the stage counts (table 4) and the pool (table 2) fold under the board.
- **精力分布** has two column charts for the last six weeks, each with its numbers table folded under it:
  - figure 1, trials and predictive looks (table 1);
  - figure 2, merged PRs by kind, stacked.

  Hover or keyboard focus on a bar gives its week, kind and value. The two shares of research and the PR lists are in
  a fold.
- **团队** is the queue's table, with the status as a pill.
- **研究主题** is a grid of cards with a search box that runs in the page. The search is not in the static copy, which
  carries no script. The themes table (table 3) is under the grid.
- **原则** and **来源** are as before.

A topic page uses the same top bar. It shows the card's pill, the seven stages with the one reached marked, the verdict,
and then the thread as a vertical timeline. A filled dot is a record and a hollow dot is a summary. The reports,
family and decisions sit in a side column, which moves under the timeline on a phone.

## What is live and what is not

Each request reads the sources again. Nothing is built beforehand.

| source | used for | as fresh as |
|---|---|---|
| git objects of `origin/main` (cards, EDAs, specs, pre-checks, themes, tracker, charter, merged PRs) | pipeline, PR chart, threads, principles | the last `git fetch`; the server fetches every 10 minutes |
| `signal_ledger` and `strategy_pool`, opened read-only | trials, looks, the pool | now |
| `gh pr list --state merged` (read, never written) | the merged PRs that have no merge commit of their own on `main` (they came in through another PR) | the last read; the server reads it every 10 minutes, and says so when `gh` is missing or signed out |
| the lead's `queue.json`, `topic_notes.json`, `plan/current.json` | team, waiting on the owner, discussions, the weekly trial cap | when the lead last wrote them |

The page reads commits, not the working tree, because the main checkout can be weeks behind and hold someone's
uncommitted files. The last table of the page says which version of each source it read.

## How a card is placed

`alpha_research/research_pack/home/pipeline.py` holds the rules. The stage is the furthest one with a record: idea, EDA,
pre-check, screen, adversarial review, formal review, pool. The list comes from the newest decision:

| list | holds |
|---|---|
| in progress | a running goal names the card, or an EDA, spec or go from the last 14 days still leads somewhere |
| queued | testable, nobody has started |
| done | trial failed, closed, refused by the review, or closed at triage |
| held | waits for data, an instrument or a decision, or is open and has not moved for 14 days |
| method cards | used inside other work, never tested alone |

**The lead's decision** is read from three places, in this order, and the card's latest EDA takes the first that has one:
the `Lead decision:` field of its `eda.md` (often left at "pending"), a dated statement on the card that starts with a
decision word and is not older than the EDA (`2026-12-02 (lead): closed at triage …`, `Lead, 2026-12-19: not run …`), and
the `lead` column of the card table in the close memo of a closed theme. Two EDAs of one card are ordered by their
conclusion date, then by the commit that added their `eda.md`, never by folder name. A run that only the card records
as a trial (a study-folder holdout: `a trial: FAIL` on the card's `*holdout:*` line) is shown with the card and counted in
the weekly trial tables with a note; it does not close the card by itself.

**The pass-chance line is abolished (DX165, 2026-12-21).** A reason that quotes a pass or detection chance and its line is
marked as history ("曾因事前通过率被停，该规则已于 2026-12-21 取消"), and the card's current state is the one its other
records give. A parenthesis that only carries the number is dropped. The text cannot tell a card stopped by the chance
from one that failed on the evidence and only mentions it, so a card marks itself in `card_reasons_zh.yaml`
(`rule: mentions` and a written `why`); the page then says "下面提到的事前通过率线已取消" and drops the mark when the English
record changes. `home check` validates the keys.

**Runs entered late.** A run that counted as a trial or a look and has no ledger row is entered afterwards by
`python -m alpha_research.signals ledger-late` (G200). The page reads those rows from both ledgers (`signal_ledger` for a
look, `experiment_ledger` with `recorded_late = 1` for a book trial; other `experiment_ledger` rows are not read) and dates
each by `ran_at`, the day the run was made, not by `created_at`, the day it was written. A late book trial counts as one
trial; a run a card also records (IDEA-095's holdout) is counted once. A database without the late columns still reads.

Every held or done card shows its reason. The reason is quoted from a record. A card that still lacks an input (its last
`blocked by:` line, unless that line says none or names a gate) shows it under the reason. `card_reasons_zh.yaml` holds a Chinese line
for it with the fingerprint of the record it sums up. When the record changes, the page drops the Chinese line and shows
the record.

The research-or-process split of merged PRs is in `home/effort.py`: first the title, then the files touched. The page
prints the rule and lists what it could not classify. It counts PRs, not hours. Two shares of "research" stand side by
side: the broad one (title and files point to research) and the strict one (the PR writes a new card, or adds or changes
an EDA, a screen spec or report, a pool manifest or an adversarial-review proposal; checks, charters, re-renders and lead
boxes never count). The page prints both rules and lists what the strict share leaves out.

## Files to keep up

| when | do |
|---|---|
| a card is added | add its Chinese line to `alpha_research/research/cards_zh.yaml` with `of:` set by `home stamp IDEA-NNN` (without one the page shows the slug) |
| a card's statement (its slug) changes | translate it again in `cards_zh.yaml`, then `home stamp IDEA-NNN`; until then the page shows the slug and `home check` fails |
| a card stops or its reason changes | add or update its entry in `card_reasons_zh.yaml` (without one the page shows the English) |
| a line of `METHODOLOGY.md` changes | translate it in `methodology_zh.yaml`, then `python -m alpha_research.research_pack home stamp <ID>` |

`python -m alpha_research.research_pack home check` fails when a charter id has no Chinese entry, when the English
changed after its translation, when a card statement changed after its Chinese line was written, or when a line names a
card that does not exist. A unit test runs the same check in CI. `METHODOLOGY.md` is the authority.

**Merge order.** Two open PRs edit `METHODOLOGY.md`: #376 (GL-10, GL-13, SP-1) and #368 (GL-18). Whichever of them merges,
`home check` fails on the lines it changed until they are translated again and stamped, so the PR that merges second must
bring the new Chinese with it, or the unit suite on `main` goes red.

## Charters and reading lines

The 原则 section shows both charters. The research charter (`METHODOLOGY.md`) is in Chinese from `methodology_zh.yaml`. The
reporting charter (`alpha_research/research/REPORTING.md`) is shown as written, in English, with its status line in
Chinese (草稿 while it is a draft); until the file is on `main` the page says so. A Chinese version of it needs its own
file and check, and is not built yet.

Under every chart, table, board and card grid stand two lines (reporting charter OP-8): 怎么看 (how to read it) and 说明什么
(what it says, with the numbers of that moment). A drawn element other than a table carries `data-drawn`;
`tests/unit/test_research_home.py` counts the lines against the tables and those elements, so a new one without its two
lines fails CI.

## The lead's two files

They live in `~/.claude/research-lead/team/` (`RESEARCH_LEAD_DIR` moves the parent), outside the repo. The schema is
`home/bridge.py`. A file that does not match it is reported on the page with the reason and is not half-read. No account
data and nothing personal goes in either.

```bash
H="python -m alpha_research.research_pack home"
$H queue G191 --who spare-1 --status running --kind tooling --line "研究主页" --pr 373 --card IDEA-105
$H ask DX-170 --question "..." --default "五小时后按建议做" --reply "同意" --rank 1 --link https://...
$H ask DX-170 --drop                     # answered
$H note IDEA-105 --who 主管 --text "..."  # append one discussion note to the card's thread
$H check-bridge
```

```json
{"schema_version": 1, "updated_at": "2026-12-21T09:00:00+08:00",
 "goals": [{"id": "G191", "who": "spare-1", "status": "running", "line": "研究主页", "kind": "tooling", "pr": 373, "cards": []}],
 "waiting_on_owner": [{"id": "DX-170", "question": "...", "since": "2026-12-21", "default": "...", "reply": "同意", "rank": 1, "link": "https://..."}]}
```

`reply` (optional) is the answer the lead recommends, in words the owner can say back; the page highlights it. `rank` (optional)
orders the questions, 1 first; unranked ones follow, the longest waiting first.

`status` is `running`, `queued`, `review`, `blocked` or `done`; `kind` is `research`, `process`, `data` or `tooling`.

In a thread, **记录** marks what a system left behind (ledger row, pre-check, merged PR) and **摘要** marks what a person
or an agent wrote (an EDA's conclusion, a tracker entry, a discussion note). Chat and Notion are not scraped, so a
discussion shows only once someone writes a note.

## Safety

The server listens on 127.0.0.1, answers only requests addressed to localhost, and has no write route. Of `data/` it serves
`research_browser/`, `backtest_runs/` and `signal_runs/` only. The earlier `python -m http.server --directory data` served
the whole folder, the account reports included.

## Static copy

`python -m alpha_research.research_pack home build [--out FILE]` writes one self-contained file, by default
`研究主页.html` in the reports folder. It does not update, and its links to threads need the server.
