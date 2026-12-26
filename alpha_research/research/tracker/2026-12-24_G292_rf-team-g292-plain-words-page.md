### 2026-12-24 — G292: one word for one thing on the pages (part A) (researcher session page-design)
- The pages now take their labels and the key on the board from one list, `alpha_research/research/words_zh.yaml`
  (word, meaning, the old words it replaces), read by `research_pack/home/words.py`. A card carries at most two labels: a
  result (通过, 没通过, 还没检验) and a state (等你决定, 在做, 排队, 停着, 可以入池, 已在策略池, 已结束, 方法卡). A test's own
  result is 达标 or 不达标. 等主管决定 is now 在做; 停住 is 停着; 入池备选 is 可以入池; 正式评审 is 总评审.
- A card that waits for the owner shows one sentence on what to choose and the reply that settles it (IDEA-096's ask got
  `reply:`). `home check --reports` refuses a waiting card without one, and an old word in the hand-written Chinese
  (card lines and reasons, findings, exploration fronts, the text of study pages).
- 27 converted pages were written again for the new words in their Chinese front; the only other change is the current
  book-chart script on the IDEA-037 review page (its data are the same values). No recorded verdict, number, card status,
  English record or lead's box changed; record strings that a Chinese reason is written against keep their words.
- Files: `research_pack/home/{words,page,pipeline,basket,charter,cli,curves,effort,friends,friends_trim,mdhtml,state,
  strengths,threads,zh_front}.py`, `research/words_zh.yaml`, `research/card_reasons_zh.yaml` (one `reply:`), the converted
  pages, `docs/guides/research_home_page.md`, tests.
- The friends' export failed on main too, on a sentence of the IDEA-098 page about a small account; one edit in
  `research_pack/home/friends_edits.yaml` takes that remark out of the friends' version.
- Status: COMPLETE

### 2026-12-24 — G292: repairs after two readings of the branch (repair agent)
- Every card but a method card now says exactly one result (`page.result_key`): an ended card without a formal test reads
  没通过, and so does an open card whose recorded runs all missed (IDEA-096). No result is shown where the ledger or the
  card's records cannot be read. The basket, the filters and the counts use the same function; 结果 and 状态 are two filters.
- The recorded verdict is printed only where the two labels do not say it (`page.verdict_said`), and the card page always
  draws the result label. A cleared run on a failed card says why it did not pass under its chart and on its backtest door.
- `home check --reports` refuses a card without a result and 达标 in the reason of a card with no recorded test. 没过 is
  an old word now; study pages written earlier are not refused for it yet (`not_in_texts:`).
- Words only in records: five Chinese card reasons (their `of:` unchanged), three audit findings, one sentence on each of
  the two IDEA-095 pages. No verdict, number, card status or English record changed.
- Files: `research_pack/home/{words,page,pipeline,basket,cli,friends,server,state}.py`, `research/words_zh.yaml`,
  `research/card_reasons_zh.yaml`, `docs/guides/research_home_page.md`, tests.
- Status: COMPLETE
