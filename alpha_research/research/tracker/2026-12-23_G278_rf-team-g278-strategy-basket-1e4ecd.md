### 2026-12-23 — G278: strategy basket on the research home page: tick strategies, see them held together, and whether one more is worth adding (researcher session strategy-basket)
- Owner, by voice, 2026-12-23 about 08:55: "帮我研究怎么样能够让我挑选这种策略放到池子里，然后同时在放到池子里的时候去计算那个和已有池子策略的相关性" and "研究主页可以加一个
  tab，然后那里边儿可以像购物车一样就挑选不同的策略在一起". "这种策略" is one like IDEA-070: its test passed, alone it is weak, it may still earn a place if it moves differently.
- New page `/basket` (策略篮子), in the menu of every page right after 策略卡片; a passed card's own page opens it with that card and the pool ticked (放进篮子看). On the
  shelf: the pool, the cards the page calls 通过, the base book M-020, and behind a switch every other card whose recorded run saved its daily returns (the run on its cover). Four weightings, equal
  risk per strategy first; none looks at average returns. Shown at 10% volatility over the common years: the basket, the pool and SPY; per strategy the hurdle *own
  Sharpe > correlation with the pool x the pool's Sharpe* (arXiv:1807.09864, proposition 3), its t, and the pool with a tenth and with an equal share of it;
  correlations by month, in SPY's worst months and beyond the market, with intervals by formula.
- 存下这个篮子 keeps a basket on the owner's own list, a file outside git, and the page counts the baskets looked at. Nothing is registered, promoted or run again; no gate, config
  value or ledger row changed. It is the home server's first write route: one file, a page of this server only, 2 KB, a fixed shape.
- First use, IDEA-070 beside the pool (one member: M-010, a candidate), 235 common months 2005-09 to 2025-03, above cash, in sample. The pool's Sharpe is 0.52, its
  drawdown -25.9%. **Long only, the form that can be held:** Sharpe 0.23; correlation +0.31 by month (95% +0.19 to +0.42); hurdle 0.16, cleared by 0.06 with t 0.3;
  the pool stays at 0.52 with a tenth of the risk in it (1.7% of the money) and goes to 0.46 at an equal share (14% of the money), drawdown -27.6%; in SPY's worst
  months it loses 4.5% a month against the pool's 0.4%, and in 15 of those 24 months both lose. **Long and short, for comparison:** Sharpe 0.23, correlation +0.07,
  hurdle 0.04, t 0.8; 0.54 with a tenth, 0.51 at an equal share. Reading: what makes 070 move differently is its short side. The form that can be held clears the
  hurdle by an amount that can be luck, and an equal share is too much.
- **The bill rate, corrected on the page.** A screen takes only 70% of it (DTB3 / 360 a session, known issue G6, PR #199 with the owner) off its long-only book; a review
  and SPY give up all of it. The page takes the rest off first, from the run's own saved scores. Before that, 070 long only read 0.25 and its margin 0.08 (t 0.4); the
  answer is the same. No run was repeated and no recorded number changed.
- After the lead's decisions and an independent reader's check (10:45): borrowed money is judged by the sum of the multiples; the chart shows only curves at 10%
  volatility; one strategy ticked by itself counts as a look, only the pool itself does not; the shares of money and of risk are both said; a run whose spec folder
  holds `WITHHELD.md` carries 只在本机看，不要外传; a margin of 0.00 reads 和门槛一样高; labels as on the home page. My own second look added the count of bad months both
  lost, a pool member read by its own run, and plain words where a ledger or a file cannot be read.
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
