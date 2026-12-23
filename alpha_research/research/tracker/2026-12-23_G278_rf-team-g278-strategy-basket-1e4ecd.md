### 2026-12-23 — G278: strategy basket on the research home page: tick strategies, see them held together, and whether one more is worth adding (researcher session strategy-basket)
- Owner, by voice, 2026-12-23 about 08:55: "帮我研究怎么样能够让我挑选这种策略放到池子里，然后同时在放到池子里的时候去计算那个和已有池子策略的相关性" and "研究主页可以加一个
  tab，然后那里边儿可以像购物车一样就挑选不同的策略在一起". "这种策略" is one like IDEA-070: its test passed, alone it is weak, it may still earn a place if it moves differently.
- New page `/basket` (策略篮子), in the menu of every page right after 策略卡片; a passed card's own page opens it with that card and the pool ticked (放进篮子看). On the
  shelf: the pool, the cards the page calls 通过, the base book M-020, and behind a switch every other card whose recorded run saved its daily returns (the run on its cover). Four weightings, equal
  volatility per strategy first (the default); none looks at average returns. Shown at 10% volatility over the common years: the basket, the pool and SPY; per strategy the hurdle *own
  Sharpe > correlation with the pool x the pool's Sharpe* (arXiv:1807.09864, proposition 3), its t, and the pool with a small part and with an equal share of it;
  correlations by month, in SPY's worst months and beyond the market, with intervals by formula.
- 存下这个篮子 keeps a basket on the owner's own list, a file outside git, and the page counts the baskets looked at. Nothing is registered, promoted or run again; no gate, config
  value or ledger row changed. It is the home server's first write route: one file, a page of this server only, 2 KB, a fixed shape.
- First use, IDEA-070 beside the pool (one member: M-010, a candidate), 235 common months 2005-09 to 2025-03, above cash, in sample. The pool's Sharpe is 0.52,
  its drawdown -25.9%. **Long only, the form that can be held:** Sharpe 0.22 on paper, 0.07 when the same targets are bought and sold in whole shares with
  IBKR's costs. The hurdle is 0.16 for both (correlation +0.32 by month, 95% +0.20 to +0.43): paper clears it by 0.05 with t 0.3, the replay does not. With a
  small part of it (one to nine of the pool: 1.7% of the money, 4% of the risk) the pool stays at 0.52 (0.51 by the replay); at an equal share (14% of the money) it goes to 0.46 (0.38), drawdown
  -27.6%; in SPY's worst months it loses 4.5% a month against the pool's 0.4%, and in 15 of those 24 months both lose. **Long and short, for comparison:** 0.22
  on paper, correlation +0.07, hurdle 0.04, t 0.8, 0.54 with a small part and 0.50 at an equal share; by its replay 0.06, level with its hurdle. Reading: what makes
  070 move differently is its short side, which cannot be held. The form that can be held clears the hurdle on paper only, so the page answers
  卡片通过了，纸面也过了门槛，但逐股回放没过，先不加.
- **The bill rate, corrected on the page.** A screen takes only 70% of it (DTB3 / 360 a session, known issue G6, PR #199 with the owner) off its long-only book; a review
  and SPY give up all of it. The page takes the rest off first, from the run's own saved scores: 070 long only is 0.02 lower for it. No run was repeated and no recorded
  number changed.
- After the lead's decisions and an independent reader's check (10:45): borrowed money is judged by the sum of the multiples; the chart shows only curves at 10%
  volatility; one strategy ticked by itself counts as a look, only the pool itself does not; the shares of money and of risk are both said; a run whose spec folder
  holds `WITHHELD.md` carries 只在本机看，不要外传; a margin of 0.00 reads 和门槛一样高; labels as on the home page. My own second look added the count of bad months both
  lost, a pool member read by its own run, and plain words where a ledger or a file cannot be read.
- After the lead's messages of 11:12 and of the optimizer study: each strategy's replay stands beside its paper Sharpe, and the hurdle is asked of both (nine of
  the 46 saved books have a replay; only the two of IDEA-070 differ by more than 0.10). For the long-only one most of it (about 0.09 of 0.15) comes from screen
  rule set 3's no-trade band, found by the lead: on paper a fund whose target is 0 keeps a rest, the replay sells it. About 53 such funds at 0.35% each hold 19%
  of the money; before costs the Sharpe is 0.26 with them and 0.16 without (2005-09 to 2025-03). What a $50,000 account pays per order, and whole shares, are
  the other part. 最小波动 is now 最分散 (`most_diversified`; `least_vol` still opens), the menu's order and its one sentence are the lead's, and two books of one card
  ticked together get a warning.
- **What comes off a replay.** Its idle money was credited the run's own rate, 70% of the bill rate for a screen. The page takes that off, and then the same rest as on
  paper. Taking off the whole bill rate would charge interest that nobody was paid: 0.01 of Sharpe for 070 long only, 0.10 for long and short.
- PR #466 (G277) merged in: every book starts on the first day it holds something, here as on the covers. The pool starts on 2005-09-02 instead of 09-01; seven cards lose
  idle days that made them look calmer; whether a book clears its hurdle does not change for any of them.
- Second look, four read-only checks and one that checked them (numbers, words, code, the merge): the basket's Sharpe with every usable replay in place of its
  book is worked out too (pool plus 070 long only 0.46 on paper, 0.38 by the replay, the pool alone 0.52); each strategy's paragraph and its two small
  tables speak for the version that decides; M-010's saved curve is its replay and is no longer told as two; a review's or a gated book that sold short or lost its weights is for
  comparison only; a replay with more than ten days missing, or one that hardly moves, is not used and the page says so. No recorded number changed.
- After PR #466 and #467 were merged in, a second round of the same checks (page wording, code and merge, documents, the lead's points). Corrected: the verdict lines speak
  of the card, never of its test (IDEA-049's test cleared, the card did not pass; DX186); the shares of money and risk are said below the hurdle too; the first two columns of table 3 no longer
  break into single characters on a wide screen; the chart's line on why no cash comes off now also names a book saved above cash, since IDEA-096's 60/40 is neither
  long-short nor futures; the page says that the same strategies under another weighting count as another basket.
- After the independent second look (2026-12-23, evening; its own code agreed on all 1,208 figures it compared), the lead's 14 points, words and small fixes: the bold first
  line is the answer and no longer the paper Sharpe that the page itself does not trust; the basket's Sharpe by the replays comes before the one on paper wherever it is
  lower; the pool's only member is said not to have cleared its formal review (forced); what was called a tenth of the risk is 1% to 7% of it for most books, so it is now
  a small part (放一小份) with its true share; borrowing is overstated for a book that holds bills, and the page says so; a kept basket keeps the replay's number; of two
  strategies the first three weightings count as one look; failed and undecided cards are told apart; no decision number or code name on the page. No recorded number changed.
- Two things worth knowing for later work. A screen's day runs open to open and a review's close to close, so a mix of the two added up day by day looks too calm and
  its Sharpe up to 0.05 too high; the basket's volatility then comes from monthly correlations (`book_chart` got `vol_times` for it, off by default, and
  `same_vol="only"` for curves that come in at 10% volatility already). Screens save returns above cash (above 70% of it for a long-only book, see the bill rate),
  reviews and condition runs save total returns.
- Defaults, kept by the research lead on 2026-12-23: 现有底仓 is M-020 without a gate; the pool includes candidates and says so; IDEA-070 long only is the saved top-25
  book (M-226). The lead tells the owner about the first two.
- IDEA-096: `ladder_daily.csv.gz` holds returns above cash already, and the home page took the bill rate off them a second time (Sharpe 0.38 on its cover, 0.5453
  recorded). A registry curve can now say so (`:excess`), and the cover reads 0.55. The line in G275's entry that this recorded Sharpe was not net of cash is wrong.
- Files: `alpha_research/lineage/registry.py`, `alpha_research/research_pack/home/curves.py`, `docs/guides/model_lineage.md`, `alpha_research/portfolio/basket.py`, `alpha_research/research_pack/home/{basket,server,page,findings_view,__init__}.py`, `knowledge/shared/book_chart.py`,
  `alpha_research/research/lineage/models.yaml` (M-228, M-229), `.gitignore`, `docs/plans/2026-12-23_strategy_basket.md`,
  `docs/guides/{research_home_page,strategy_pool_workflow}.md`, `alpha_research/portfolio/README.md`, `tests/unit/{test_basket,test_basket_page,test_book_chart,test_research_home,test_lineage}.py`
- Status: COMPLETE

### 2026-12-24 — G278: the basket with PR #469, PR #470 and PR #471 merged in, and the lead's leftovers (researcher session strategy-basket)
- `main` at 71d2478b merged in: PR #470's plain wording, compact chart, fold for long tables and three checks stay as they are on `main`; the basket's menu link, the link
  放进篮子看, `same_vol="only"`, `vol_times`, `excess_name` and the `:excess` mark sit on top. One break without a conflict mark: the compact chart's own table did not know
  `vol_times`; it does now, with a test.
- `main` at 8c6ec809 (PR #471) merged in after that. One conflict, the model registry: both groups stay, M-228 and M-229 of this page, M-230 and M-231 of G281.
- The basket's chart uses that compact form, as the cards do: the Sharpe ratio comes first, the definitions are folded, and on a phone its table no longer has to be pushed sideways.
  In the table of pairs a strategy's name breaks only at its space.
- What a formal review came to is said once on the page, under the card's title (IDEA-037: 在策略池, 候选，正式评审还没过关), in the words of the card's own page.
- Two gaps for a formal review of futures are closed. A RESEARCH_ONLY verdict is a pass that may not be traded yet and no longer reads 还没过关; such a book is said to
  need margin, not a loan. Found on the way: a reviewed futures book with shorts would have been called for comparison only, which is the rule for ETFs. None of the nine saved
  reviews is of futures, so no number on the page changed.
- Read by five readers afterwards; repaired: a review's replay is read from its own `replay.json` (a futures review would have been said to have none; contracts are called
  contracts); the base book's line gives its aim, equal risk, and what came of it, stocks 30% and Treasuries 9% (A07-3), and names the two
  switches the old base book had, where it said four; a review that gives the strategy up, or finds that it may
  not be traded, says so and not 还没过关; the note on the replay says that a review's conclusion rests on it; how a card stands, and that a book is for comparison only, is said once above table 1; the note on the no-trade band names the books it is true of. 154 pages before and after: no number changed.
- After the merge the home server needs `setup_research_home.sh update` and a restart at once: it reads the registry from `main` within ten minutes, and its old code does
  not know `:excess`, so IDEA-096 would show no curve until then. The friends' edition is to be published only from a checkout that has this merge.
- Files: `alpha_research/research_pack/home/{basket,page,findings_view}.py`, `knowledge/shared/book_chart.py`, `docs/guides/{research_home_page,strategy_pool_workflow,model_lineage}.md`,
  `docs/plans/2026-12-23_strategy_basket.md`, `tests/unit/{test_basket_page,test_book_chart,test_research_home}.py`
- Status: COMPLETE
