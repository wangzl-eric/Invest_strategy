# Plan: can a linear model tell a false alarm from a real one? (IDEA-094, training years only)

*Written 2026-12-14 by researcher etf-pairs-rv (lead goal G131/G134), before it was read which alarm is real, how any
feature differs between the two kinds, or what any version below earns. Data to 2021-12-31. Sandbox work (DX136): every
run gets a line in `sandbox_log.jsonl`, none is a trial or a look, and the card is marked `confirmation: holdout_only`.*

**The owner's idea (2026-12-14):** an alarm is false when VIX over VIX3M only touches 1 lightly; and even a real one
should be left early when VIX and the other readings cool down fast. Build a linear classifier on that.

## 1. Sample

The ratio is VIX over VIX3M, one session late, as the gate sees it. An alarm is a close at 1 or above, at least 21
sessions after the last alarm, so that no two alarms share a day of their later 21 sessions. Counted from the signal alone:

| net | alarms | separate episodes (more than 42 sessions apart) | real, first stage | real, second stage |
|---|---|---|---|---|
| ratio at 1.00 or above (**main**) | 53 | 28 | 13 | 13 |
| ratio at 0.95 or above (check) | 81 | 27 | 22 | 17 |

The wider net samples the same storms more often; it finds no new ones. The number of real alarms was read as a count,
not which ones they are. Three features on 13 real alarms are 4 for each; the usual wish is 10. **So the model is likely
to look good where it was fitted and poor where it was not.** An area under the curve below about 0.65 cannot be told
from luck with 13 against 40, and the true one would have to be 0.73 to be found four times in five.

Alarms before 2008-06-06 fall out because not every reading exists yet, and VIX3M itself starts in December 2007.

## 2. Labels

- **Stage 1, real:** within 21 sessions after the alarm's close the stand-in mix loses more than **2.89%** at its worst
  close. That is one standard deviation of a normal 21 sessions for a book run at 10% a year (10% times the root of
  21/252). On any day of the seen years the chance of such a fall is 22%; after an alarm it is 13 of 53, 25%.
- **Stage 2, still dangerous:** the same from the close of session 5 to session 21 after the alarm, line 2.52% (16
  sessions).
- **Companion:** the worst loss itself, divided by the line, with a linear regression on the same features.

The 3 timely and 1 late exits of the owner's pair are not a label. All 28 exits are shown with what the model, fitted
without their year, says of them.

## 3. Features, three for each stage, with the sign I expect

| stage | feature | why | sign |
|---|---|---|---|
| 1, at the alarm's close | depth: ratio minus 1 | a light touch is noise in option prices; a deep one means people pay up for protection today | + |
| | trend: change of the ratio over ten sessions | a jump is news nobody had priced; a slow drift up to 1 is not | + |
| | breadth: mean of the credit and the dollar reading (0 to 1) | who sells for cash sells credit and buys dollars; fear of an event moves options only | + |
| 2, at the close of session 5 | change of the ratio since the alarm | it cooled: the sellers are gone | + |
| | change of the breadth since the alarm | the other readings cooled as well | + |
| | 1 if the mix closed at a 21-session low in those five sessions | forced selling shows in the price | + |

Session 5 is one trading week. It was fixed knowing that the pair's false alarms reached their low after two sessions
(median) and the three timely ones after 12 to 16. Breadth takes the mean of both readings because I had already seen
that credit alone was high at the three timely alarms: picking it would be hindsight. Trend is one number (ten sessions,
as everywhere in IDEA-093), not two: there is no room for a fourth feature.

**Already seen:** all 28 alarms of the pair with these readings and payoffs, IDEA-089's 33 exits, and that a ratio of
1.10 did well in the sandbox (table 4 there: F 2.27 with 9 exits left). The owner's two points come from the same charts.

## 4. Model and how it is judged on its own label

- Logistic regression on inputs brought to mean 0 and standard deviation 1 in the fitting years. Ridge penalty fixed at
  C = 1. Nothing is tuned.
- **Out of sample:** each calendar year is left out once and scored by a model fitted on the other thirteen, also later
  ones. This says whether the pattern carries over to a year it has not seen, not what could have been traded then.
- **Score:** log-odds of the model minus log-odds of the fitting years' share of real alarms. At 0 or above the alarm is
  riskier than the average alarm: act (stage 1), stay out (stage 2).
- **Number:** area under the curve (AUC), in sample beside out of sample, with a 90% interval from drawing the 28
  episodes again 2,000 times, and the same procedure on 1,000 shuffles of the labels.
- **Must beat one threshold:** ratio at 1.10 as a yes or no (stage 1: at the alarm; stage 2: on any close up to session
  5), and the depth alone as a score. Neither is fitted; 1.10 was chosen having seen these years, which favours it.

**A stage counts as working** if its AUC out of sample is above 95% of the shuffles and above both thresholds. The wider
net is fitted the same way as a check; it decides nothing.

## 5. The action

Sell LQD, HYG and EMB at the next open, hold IEF of the same volatility, back after 20 sessions; three times the cost,
in percent of the mix. Five versions on the same 53 alarms: every alarm; the ratio at 1.10 within ten sessions; stage 1
alone; stage 2 alone (act on every alarm, back after session 5 if the score is under 0); both. F as in IDEA-093's
sandbox: gains over losses once the episode that paid most is taken out.

**Pick:** the highest F among the three model versions, scored out of sample, with at least ten exits left.
**Luck:** in 500 worlds the readings are moved against the returns by 63 sessions or more. In each, alarms and labels are
found again, both stages are fitted again, year by year, and the pick is made again. The share of worlds with an F at
least as high prices the fit and the choice together.

**The candidate of IDEA-093's sandbox is replaced only if all of this holds:** every stage used works by section 4; F is at
least 1 and above that of the 1.10 rule on the same alarms; at most 10% of the worlds do as well; ten exits are left.

## 6. If it fails

The page says which of the owner's two points has content by itself, shows the alarms the model gets wrong, and what
data could change the answer. No second set of features is tried on these 53 alarms in this run.
