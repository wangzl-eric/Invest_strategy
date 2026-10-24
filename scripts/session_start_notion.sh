#!/bin/bash
# SessionStart hook: remind every Claude session that project goals and progress live in Notion.
# Prints context only; never fails a session (always exits 0). See CLAUDE.md "Project Management (Notion)".
cat <<'EOF'
[Project management] Goals, priorities, decisions and progress live in the Notion "PA Investment — Project Hub"
(https://app.notion.com/p/40004b45ecf38194bb98f74957bc80a7). Before starting work, read with the Notion connector:
  1. the hub's "Waiting on me" and "New initiatives" sections,
  2. the project page for your workstream (RF / DASH / FLEX / KNOW),
  3. the Work Item for your task (match its ID, e.g. WP-1.2, DASH-A7) — owner edits there override older docs.
While working, keep Notion in sync (CLAUDE.md "Project Management (Notion)"): In progress when you start,
In review + PR link when a PR opens, Done when merged; tick "Needs owner decision" for anything the owner must decide;
new ideas go in as Status "Proposed". Put the work-item ID in the branch name and PR title.
If the Notion connector is not available in this session, say so and ask the owner before relying on older docs.
EOF
exit 0
