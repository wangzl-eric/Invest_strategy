### 2026-12-23 — G279: Exploration page: credit spreads and funding readings against stocks (IDEA-016, IDEA-017) (researcher session explore-credit)
- One exploration page, 信用利差和资金面, built for two screened cards. Description only: no counted look, no spec evaluated
  again; the recorded results of both screens are quoted as history. Plan committed before any value was loaded.
- Found: the Baa spread alarm (0.80 points over its one-year low) met three of four falls of 20% or more in SPY since 1993,
  11, 42 and 19 days after the stock high; 2022 had no alarm; four of seven alarms met no such fall. Same-month stocks
  explain 22% of the monthly spread change (48% in the crisis months). HYG after stocks and Treasuries: -1.5% a year, t -1.1,
  221 months.
- Slip, corrected: the first run also computed how deep SPY went inside each alarm's span, part of which lies after the
  alarm. Removed from script, results and page (see the plan's last section).
- Open: a page without a card number cannot be declared as a card's 数据探索 in `card_reports.yaml` (`home check --reports`
  refuses it, because the page's kind is read from a name with the card's number). The two lines were tried and taken out;
  the cards list the page as related. Missing series: Chicago Fed financial conditions index, JNK, long secured overnight rate.
- Second reader, same day: every headline number recomputed from the raw files, all agree. Corrected: a comparison of commodities
  and stocks over different years, a chart title that did not hold (6 of 15 alarms fall inside the big falls), the unlabelled
  month-end drawdown. Added: last month's stocks in the spread regression (30%, 45% with the 10-year yield), the spread over the
  30-year Treasury (the yield then adds 6 points, not 14), four credit funds on the same 143 months, high yield without 2009
  (-2.4% a year).
- Files: `knowledge/studies/2026-12-23_exploration_credit-funding-vs-stocks/`, `knowledge/studies/INDEX.md`
- Docs updated: none needed, no process changed.
- Status: [COMPLETE]
