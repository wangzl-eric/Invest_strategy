### 2026-12-28 — G319: six finished pull requests of December joined into main (researcher session rf-team lead)
- The owner asked for all open pull requests to be merged (DX227). Fifteen were open since the first three weeks of December. Six are finished and sound on
  today's main and come in together here. PR 367 comes in as one commit without its own history, the other five with theirs:
  - PR 304 (G4): the two recorded PASS runs have their saved files back, with the proof that they are the recorded ones.
  - PR 305 (G128): `research_pack check --all` names a spec that was never run and goes on, instead of failing on it.
  - PR 367 (G183) with its independent check, PR 374 (G192): every number of a recorded book is halved to doubled, in the years that chose it
    and in the years after. It only shows; no gate and no verdict reads it.
  - PR 388 (G205): the independent check of the draft reporting charter. The draft itself (PR 375) is not joined: it is the owner's to decide.
  - PR 145: `scripts/research.sh` uses the project's Python from any conda environment. Its old version pins are left out.
- Changed while joining: the parameter tool's stand-in registry carries the manifest's universe version (the check had asked for it, and four tests
  fail without it). Three episode pages of the parameter study draw the VIX day by day, which is exchange data. They are not in the repository, neither are
  the commits that held them, and the study's page was built again from its saved results without the links. The tracker texts of the six stand in their own entry files.
- Today's checks asked for three more things on the parameter page: its kind (`page_kinds.yaml`), a second reader's record (the lead read it; the page is a
  researcher's), and one sentence of the plan that gave a Sharpe ratio in per cent now gives the two numbers.
- Left out on purpose: the line for `CLAUDE.md` on the parameter tool (the owner's file).
- Nothing was computed again except the page above; no trial, no verdict, no card changed.
- Files: the six merges, `alpha_research/review/param_read.py`, `knowledge/studies/2026-12-20_param_sensitivity/`, this entry.
- Status: COMPLETE
