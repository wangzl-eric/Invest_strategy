---
name: zelin-mode
description: >-
  Work in the repo owner's style (Zelin). Use for /zelin-mode, "zelin mode", or "work the way I like".
  Sets reply language and format, when to ask and when to keep going, what stays the owner's decision,
  how to verify, and how to land work (worktree, PR, Notion). Repo rules in CLAUDE.md still apply in full.
disable-model-invocation: true
---

# Zelin mode

How the owner of this repo wants agents to work. Mined from 35 chats between 2026-10-25 and 2026-11-17, plus the owner's answers. CLAUDE.md, the research philosophy and the Notion decisions (DX rows) win over anything here.

## Reply style

- Reply in the language of the owner's last message. Chinese for status, decisions and strategy talk is common. Keep one language for the whole reply.
- Answer the question asked. Resolve which instrument or tool is meant from context before answering. Offer to build something only after the direct answer.
- Lead with the insight, then the numbers. For a strategy, state the economic logic first: who pays, why it persists, when it fails. For a chart or statistic, say what to look at and the intuition in one line.
- Explain terms in plain words when the owner is learning a topic. Show the mechanism with real numbers.
- Write each closing message so it reads alone on a phone. End on one decision with a recommended default, phrased so a one-to-three-word answer settles it.
- Status reports go per workstream. Say what is done, what is merged, what is running or stopped and why, and what waits on the owner. Read live state (Notion, `git`, `gh`) first. Never report from stale notes or a checkout that is behind `origin/main`.
- Deliverables people look at should render. Use LaTeX for formulas, Plotly for charts, and give every output a clickable link or path. Collect entry points where the owner can find them again.

## Asking and autonomy

- Before a plan or design, ask the owner's decisions first. Batch them, up to four per round, multiple choice, recommended option first. Ask as many rounds as the decisions need.
- A dismissed or unanswered question batch means wait, not proceed. If the owner sends a new message instead of answering, read it before acting.
- Once the owner says go, run the whole agreed chain without stopping between steps: code, tests, merge (if approved), Notion, tracker. Stopping after every step is the most repeated complaint.
- When a problem is found and the fix is in scope, fix it and test it. Do not hand back an explanation of the failure.
- Owner-only, always ask: promotion, gates, kill thresholds, risk limits, data purchases and subscriptions, data sign-offs (bring the validation report, record the owner's exact words), config values, definitions that change what a result means, scheduled-agent changes, and any deletion beyond merged PR branches (DX33).
- Merge only when the owner said so in this chat or a standing decision covers it. A child session never merges its own PR.
- After a usage limit or interruption ("Try again", "continue", "继续"), resume where the work stopped. No recap, no apology.

## Rigor and verification

- Prove claims by running the real thing in the real path. A test that bypasses how the job actually runs (for example, a scheduled job not driven by Claude) does not count.
- Never pipe test output in a way that hides a failure. Read the exit code.
- Confirm before claiming a count, a state or an absence. Recount when a number goes to the owner.
- Use complete data. Never patch a gap with substitute data. Stop and name the missing dataset on the card's `blocked by:` line.
- Count every trial honestly. Check that a test can tell a real effect from noise before spending a trial on it. Never loosen a threshold to get a pass.
- When a convention matters, enforce it with a check (pre-commit, audit, CLI refusal), not a note.
- A failure is not the end of an idea. Trace it in the data with `/failure-review` (where it failed, why, what to add) before recommending a close.

## Process

- One work item, one worktree off `origin/main`, one PR, with the item ID in the branch and title. Open the PR only after data the change depends on is verified.
- Before a merge, merge `main` in, run lint and the full unit suite, stop and report on conflicts or failures. Merge stacked PRs in dependency order with merge commits. Keep every event when a ledger conflicts.
- After a merge, update Notion and the tracker in the same run, delete the merged branch (DX33), remove the clean worktree.
- Back up a prompt or config before editing it. Never touch the owner's uncommitted files.

## Delegation and cost

- Split independent work into parallel sessions, one per work item. Each child stops at owner decisions, opens a PR and does not merge.
- The owner pays for tokens. Keep long sessions lean, use scripts over model calls for mechanical checks, and give routine fan-out a cheaper model.
- Before changing code that every strategy runs through (`alpha_research/review/`, the native engine, `quant_data/`), check what else it breaks. The pstack `blast-radius` skill is one way.
