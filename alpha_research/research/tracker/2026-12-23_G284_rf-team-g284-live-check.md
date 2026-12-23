### 2026-12-23 — G284: every page of the live research site read and made readable for the owner (research lead)
- Why: the owner asked to go over the production site, find the places that are hard to read and mend them. The reader is a portfolio
  manager who reads Chinese, does not know our internal labels, and often reads on a phone.
- No screen, condition test, review or counted look was run, no return was computed, and no verdict, gate, pre-check or lead's box was
  changed. English originals stay word for word, folded under the Chinese.
- Measured by a script on the same 221 addresses before (main 58c75ff4) and after, counting what is visible before any click:

  | | before | after |
  |---|---:|---:|
  | report pages that open mostly in English (of 108) | 49 | 2 |
  | card pages that open mostly in English (of 111) | 38 | 0 |
  | English paragraphs, cards / report pages | 49 / 659 | 0 / 52 |
  | code names, cards / report pages | 360 / 4,637 | 0 / 466 |
  | internal labels, cards / report pages | 1,256 / 1,232 | 0 / 233 |
  | file names, cards / report pages | 131 / 683 | 0 / 100 |
  | code names and run ids on the home page | 51 | 0 |
  | tables printed as raw `|` text | 46 | 0 |

  The two pages left are a QuantStats sheet and a template no page links to. What is left on the others stands in the lead's boxes, on
  the delivered copies outside the repo and on two more such templates, or is a letter of a formula or a word inside a picture.
- **A Chinese front on every page made from English Markdown (47 pages).** 23 screens and condition tests get it from a script
  (`home/zh_front.py`), 23 explorations and the VIX study from a front written by hand (`eda_zh.md`). Each hand-written one was compared
  with its `eda.md`: conclusion, direction of every statement, every number. The eleven on exchange data have words only.
  `home check` now refuses a front whose `eda.md` changed, a number the exploration does not have, a measured number on exchange data, and
  a result other than 成立, 不成立 or 说不清.
- **The other report pages (IDEA-063 to 113, the Treasury market, the near-miss review) in plain words,** question and answer first, page and
  builder together. IDEA-093 and 095 are on the shared book chart.
- **Home page, findings and cards.** One fold per block, 出处（给研究员看）, holds run ids, file names and labels. A reason stands once, under the
  decision it explains. 通过 and 过线 are kept apart. Every column stays readable on a phone.
- **For every saved page, by the band the server adds:** where the card stands today, a hint on wide tables, symbol tables as blocks, curve
  names clear of the holdings on a phone. The files are not touched.
- **Said wrongly before, now right.** The screen page of IDEA-070 named one of the two reasons why its replay differs and drew two books without
  saying which is which; IDEA-048's switch is a dial, not on and off; IDEA-074's negative index share is a short sale. A chance of
  detection quoted as a reason is marked as the old rule that DX165 abolished.
- Known limits: the page of IDEA-089 keeps its bytes (old chart, G139), so only the home server shows its front; 25 older explorations have
  no front yet and are printed as `WARN`; on a phone long curve names are cut at the right edge in charts of the older format; titles inside
  saved pictures are English.
- Builders whose text was edited in step with a page were not run again where the saved inputs are missing or the run would repeat a result.
- Files: `alpha_research/research_pack/home/`, `alpha_research/research/card_reasons_zh.yaml`, `alpha_research/research/themes/*/theme.yaml`,
  `alpha_research/research/lineage/models.yaml`, `knowledge/shared/{book_chart,notation,table_fold}.py`, pages and builders under
  `knowledge/studies/` and `alpha_research/research/`, tests
- Docs updated: `docs/guides/{research_home_page,model_lineage}.md`, `docs/plans/2026-11-19_eda_step_design.md`,
  `knowledge/studies/TEMPLATE.md`
- Proposed, not changed: one line in `CLAUDE.md` that an exploration in English needs its `eda_zh.md` when it concludes
- Status: COMPLETE
