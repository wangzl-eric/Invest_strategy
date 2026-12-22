# Exploration plan (G250): does a recorded book earn from what it always holds, or from what it changes?

2026-12-22, researcher session bond-state, on the research lead's plan. A diagnostic of recorded runs: no card, no trial, no
counted look, no new screen, no date after a run's own clock, no verdict changes.

## What was already seen before this file

The lead ran the first pass and I re-ran it unchanged before writing this file: for the 22 recorded screens that kept their
scores, the two parts of the gross Sharpe ratio, their monthly t statistics, both halves, the tilt known at the time, the half-life
of the positions, the split in the worst 10% of SPY months and in five sell-offs, and the changes after all trading cost. So the
panels below are not a blind list: they were chosen knowing those numbers. What had not been computed is marked "new".

## The split

Asset i, day t, position w (the one that earns that day's return r), T_i days on which r exists, T days in all:

average return = sum_i (T_i/T) mean_i(w) mean_i(r)  [fixed tilt]  +  sum_i (T_i/T) cov_i(w, r)  [changes]

The same split as the static and dynamic parts of Koijen, Moskowitz, Pedersen and Vrugt, "Carry" (2018) and of Hassan and Mano
(2019). Everything is gross unless it says after cost, per 1 of gross exposure, divided by the book's own volatility.

## Panels

1. One table of the 22 books: gross Sharpe, fixed, changes, t of each, changes after all trading cost, half-life, both halves,
   the four largest average positions and what each earned. (new: the last two columns)
2. The tilt known at the time beside the full-sample tilt.
3. (new) The split repeated with the tilt spread over the assets available that day: each position is measured against an equal
   slot of the day's gross, averaged, and applied to that day's gross and number of assets. A book is flagged when the sign of the
   changes, or which part is larger, differs from panel 1.
4. (new in part) Worst 10% of SPY months against the rest, with and without 2008-06..2009-02 and 2020-02-20..04-30; five
   sell-offs one by one; every tail number also without its largest month or episode.
5. (new) A made-up example with two assets and three days, labelled as made up, only to show how the two parts add up.
6. (new) A second method for every row: the average of the daily fixed series against the formula by asset, and the two parts
   against the recorded gross return.
7. (new) Pool books whose daily positions are saved (their latest saved run, nothing re-run); base-book sleeves only if daily
   positions are saved, otherwise named and left out.

Added by me beside the lead's list: why the recorded test of the dollar trend book failed although its return is positive
(the recorded statistics, and the changes without their largest months).

## Charts

At most six, bars only (no growth curves): the two parts per book; the changes in the worst SPY months against the others; yearly
changes of the three trend books, the dollar trend and the auction cycle; the average positions of the six books with the
largest fixed part; the five sell-offs for the trend books.

## Where things go

The page holds all the books and stays on the owner's computer (two books take their signal from CME futures curves). The
repository gets the script, this plan, a README and findings about the other books only.

## Deviations (added 2026-12-22 after the panels were run)

- "The same split as ... Koijen et al. and Hassan and Mano" above is too strong. Neither abstract states this formula; Koijen
  et al. discuss passive and dynamic components and cite Hassan and Mano for a static/dynamic split, and I did not open
  Hassan and Mano's full text. It is the same kind of split.
- Panel 3 is reported two ways (the slot-share form written above, and the lead's wording: the tilt scaled to the day's
  gross). The second is not meaningful for books whose average position is near zero.
- Added after seeing panel 4: the yearly changes show the 2009 give-back; the dollar trend check also splits months by how
  much the book's own assets moved (read in the same month, never to choose months in advance).
