### 2026-12-24 — G294: The research site fills the whole window on a computer (researcher session 研究主管)
- The owner said every page of the site is too narrow on his computer and should fill it. From 1,101 px of window on, the
  home page, the card pages and every report now do, with 24 to 56 px of margin at each side. More room became more
  columns: a line of running text stays at most about 48 characters long.
- One rule in `knowledge/shared/page_look.py` (`wide_css`). The band puts it on every saved page when it is served, so no old
  file was edited; a page converted from now on carries it itself. A report's column grows to 1,760 px. Plotly charts are
  drawn again at the new width, pictures grow to 1.25 times their own size at most.
- Left out, with the reason in `home/layer.py`: the redesign plan of 2026-12-23, laid out for 1,144 px.
- The card page puts the curve beside the two reports and the comparison. Below 1,101 px the pages are as they were.
- Second look, with pictures of ten tabs, four card pages and 16 reports at 1440, 1920 and 2560: the column was wide but the
  words still filled only its left half. Now a box of words fills the column, long text stands in two columns, and the words
  under a small picture stand beside it (function `cols` in `home/layer.py`, page order kept). On a card page what the curve
  says stands at its right. The pipeline list, the ask cards and the effort charts share their row better.
- Check before the merge: a box of a few short paragraphs is no longer broken in the middle of a sentence.
- The friends' edition takes the same width and the same card page.
- `home/basket.py` was not touched (being rebuilt in another session): its page only gets the wider frame.
- No result, card or number changed.
- Files: `knowledge/shared/page_look.py`, `alpha_research/research_pack/home/{friends,layer,mdhtml,outputs,page,wide}.py`,
  `alpha_research/research_pack/index.py`, `tests/unit/test_page_width.py`, `docs/guides/research_home_page.md`
- Status: COMPLETE
