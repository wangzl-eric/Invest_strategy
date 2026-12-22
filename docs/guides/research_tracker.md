# Research tracker: one entry file per PR (G220)

Owner decision DX172, 2026-12-21 ("该记录合并的写法"). Code: `alpha_research/research_tracker/`.

## Why

`alpha_research/research/STRATEGY_TRACKER.md` was one shared file that every research PR appended to, near its top
and at its end. On 2026-12-21, 13 of the 15 open PRs edited it. Merging one PR made the others conflict on the same
lines, and each conflict cost a re-merge.

Now no PR edits a file that another PR edits:

| What | Where | Who edits it |
|---|---|---|
| History to 2026-12-21 | `alpha_research/research/STRATEGY_TRACKER.md`, frozen (banner at the top) | nobody: its SHA-256 is pinned |
| History since | `alpha_research/research/tracker/<YYYY-MM-DD>_<ITEM>_<branch>.md`, one file per PR | that PR only |
| One chronological view | `data/research_tracker/STRATEGY_TRACKER.md`, rendered on demand, git-ignored | the `render` command |

## Writing an entry

```bash
python -m alpha_research.research_tracker new G220 --session bond-state --title "one entry file per PR"
# -> alpha_research/research/tracker/2026-12-21_G220_rf-team-g220-tracker-entries.md
```

- The file name is the entry's date, the work item and the branch name. The branch name makes it unique among open
  PRs; `--tag` sets another last part.
- Same content as before: `### YYYY-MM-DD — <item>: <what> (<who>)`, then bullets for what changed and why, the files
  (or "discussion only"), and a `- Status: IN PROGRESS | COMPLETE | BLOCKED` line.
- Add more entries to the same file, for example a later fix on the same branch. Never edit another PR's file. A later
  PR that adds to an older entry writes its own file.
- An optional front matter, `---\nsection: <topic>\n---`, names the topic. The old file's `##` sections stopped
  being reliable (of its 35 entries of 2026-12-20 and 21, 26 sit under "Base book of documented premia", including
  checks of unrelated PRs), so the view is by date, not by section.
- The old rule of a dated comment (`# YYYY-MM-DD: ...`) on line 2 of every edited file under `alpha_research/research/`
  is dropped. It put every PR on the first lines of shared files. The entry file and the git log carry the date.

## Reading

```bash
make tracker                                                   # check, then render the whole view
python -m alpha_research.research_tracker show --since 2026-12-01 --grep IDEA-106
```

- The view is newest day first. Within a day, entry files come before the old file.
- Each entry names its section and file.
- The research home page (`make home`) reads both sources for each card's thread.

## Checks

`python -m alpha_research.research_tracker check` refuses:

- a changed or missing `STRATEGY_TRACKER.md`;
- an entry file with a wrong name, text before its first entry, a `#` or `##` heading, a first entry whose date or item
  does not match the name, a heading not of the form `### YYYY-MM-DD — ...`, or an entry without a `- Status:` line;
- a folder in `tracker/`;
- a rendered view in a commit.

It runs in three places:

- pre-commit (`check-research-tracker`);
- the unit suite (`tests/unit/test_research_tracker.py`), so every PR's CI;
- the process audit, as check 7, which also fails while an open PR edits the frozen file.

## Moving an open branch (merge train)

A branch opened before the freeze still appends to `STRATEGY_TRACKER.md`. In a checkout of that branch:

```bash
python -m alpha_research.research_tracker migrate-branch --dry-run            # see the entry file it would write
python -m alpha_research.research_tracker migrate-branch --commit             # write it, put main's tracker back, commit
git merge origin/main                                                          # the tracker no longer conflicts
```

- It compares the tracker at the merge base with the branch's, entry by entry (matched by heading), so a repeated line
  such as `- Status: COMPLETE` cannot be assigned to the wrong entry.
- New `###` entries move as written.
- Lines added inside an older entry become an entry of their own that names the older one.
- The header comments are dropped, since they summarise the entries. A header line with no entry becomes the entry.
- It refuses a branch that changed or removed lines of the old file: move those by hand.
- `--head <ref> --dry-run` reads a branch without checking it out.
- In a detached checkout (no branch name) `migrate-branch` and `new` refuse unless `--tag <the PR's branch name>` is
  given; before 2026-12-21 evening they named the file `..._head.md`.

## Data ledger

`docs/data/ledger.jsonl` and `docs/data/DATA_TRACKER.md` conflict the same way, but rarely: 2 of the 15 open PRs touched
them on 2026-12-21. They are out of scope here; the pattern and its cost are written in the G220 PR's description.

Report pages renamed on 2026-12-22 (G246) keep their old names in the frozen history and in earlier entry files; the map
from old path to new is `alpha_research/research/report_names.yaml`.
