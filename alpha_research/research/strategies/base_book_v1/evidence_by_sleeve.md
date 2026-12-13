<!-- 2026-12-13: created by researcher ml-lit-basis (lead goal G125, theme base-book, owner decisions DX107 and DX131). -->
# base_book_v1: is each sleeve backed by published evidence?

**Not yet. As drafted the book stays `novel`.** Equity, rates, credit and trend have the two independent studies the rule
asks for. Inflation-linked bonds have none. The commodity sleeve has studies, but for a different portfolio from ours.
Treasury carry has one study for it and one against. Even on the loosest reading the inflation sleeve fails, so the answer
does not hang on how strictly I read. The manifest is unchanged: the tier is fixed at the first recorded run, and changing
it is for the lead to decide and the owner to agree.

| what | kind | made on | data to |
|---|---|---|---|
| the verdicts | reading of published studies; no return of this book computed | 2026-12-13 | each study's own sample |
| weights of the commodity sleeve; how sleeves move with Treasuries and stocks | new read of the prices saved by recorded run `d8cba4eb`: weights and co-movement only, no average return ([script](evidence/sleeve_reads.py), [numbers](evidence/sleeve_reads.json)) | 2026-12-13 | 2025-03-25 |
| our own tests of trend and carry | recorded runs | 2026-10-24 and 2026-11-01 | 2025-04-28 at the latest |

## 1. How I read the rule

`factory_config.yaml` says: at least two independent out-of-sample studies of the same mechanism, with notes in
`knowledge/papers`. I ask four questions of every study.

1. **Same mechanism?** It must pay the same people for the same risk or mistake, with the same position as our sleeve.
2. **Out of sample?** It must use years or markets the discovery paper did not. The discovery paper itself does not count.
3. **Independent?** Its authors and their house must differ from the discovery paper's, and from each other's.
4. **Read?** I must have read its tables. A study I know only by its abstract is named, and does not count as one of the two.

The verdicts come from papers and weights. I have not seen any component return of this book (goal G120 works on those).
One thing I had seen: in the recorded book's eleven worst stretches, TIP was the largest loser seven times.

## 2. The verdicts

| sleeve | studies that count | what they found | what speaks against | verdict |
|---|---|---|---|---|
| **equity** | [Jordà et al.](../../../../knowledge/papers/paper_notes_jorda2019.md), 16 countries, 1870–2015 · [Dimson et al.](../../../../knowledge/papers/paper_notes_dimson2025.md), world index since 1900 | 5.9 points a year over bills, Sharpe 0.28 · real 5.2% a year against 0.5% for bills | [Anarkulova et al.](../../../../knowledge/papers/paper_notes_anarkulova2022.md): over 30 years a 12% chance of losing to inflation; US data alone say 1.2% | **met** |
| **rates** | the same two | 1.5 points over bills, Sharpe 0.18 · real 1.7% against 0.5% | [Baltussen et al.](../../../../knowledge/papers/paper_notes_baltussen_martens_penninga2021.md): −0.3% a year over cash in 1950–81, 3.9% in 1981–2019 | **met, small** |
| **credit** | [Asvanunt & Richardson](../../../../knowledge/papers/paper_notes_asvanunt2017.md), US 1936–2014 · [Ghaderi et al.](../../../../knowledge/papers/paper_notes_ghaderi2025.md), US 1926–2022 | 1.4% a year over matched Treasuries, Sharpe 0.37 · 4.5% a year over bills with the duration inside, 0.58 | [van Binsbergen & Schwert](../../../../knowledge/papers/paper_notes_binsbergen_schwert2021.md): investment grade earned 0.2% to 0.4% a year for credit in 1997–2020 | **met, thin since the 1980s** |
| **inflation** (TIP) | none | realised returns exist only for short samples, and they disagree: US 1999–2009 4.2% against 3.3% for normal bonds, UK 1985–2009 1.7% against 3.5% | [five papers](../../../../knowledge/papers/paper_notes_inflation_linked_premium.md): the US gap was pay for poor trading and shrank; the long series are simulated | **not met** |
| **commodity** | for an equal-weight basket of all futures: one house ([Gorton & Rouwenhorst](../../../../knowledge/papers/paper_notes_gorton2006.md), [Janardanan et al.](../../../../knowledge/papers/paper_notes_janardanan2026.md), 1871–2025); a second one by abstract only ([Levine et al.](../../../../knowledge/papers/paper_notes_levine2018.md)) | 5.5% a year over bills, Sharpe 0.38 | [Erb & Harvey](../../../../knowledge/papers/paper_notes_erb_harvey2006.md): the average single commodity earned −0.5% a year; gold and silver were the two worst · [Barro & Misra](../../../../knowledge/papers/paper_notes_barro_misra2016.md): gold's fair return is about a safe bond's | **not met as built** |
| **trend** | [Lempérière et al.](../../../../knowledge/papers/paper_notes_lemperiere2014.md), futures since 1960 and cash prices since 1800 · [Baltussen et al.](../../../../knowledge/papers/paper_notes_baltussen_martens_penninga2021.md), bonds in 1950–81 | Sharpe 0.8 before costs, $t$ 5.0 with the long bias taken out · bond trend 0.74 | [Huang et al.](../../../../knowledge/papers/paper_notes_huang2020.md): on 55 markets the gain over holding is 0.14% a month ($p$ 0.19) and the short side earns nothing | **met** |
| **carry** (timing US duration by its curve) | one: [Baltussen et al.](../../../../knowledge/papers/paper_notes_baltussen_martens_penninga2021.md) | curve signal 0.64 in 1950–81 over six countries, 0.44 for the US over the whole sample | [Thornton & Valente](../../../../knowledge/papers/paper_notes_thornton_valente2012.md), US 1970–2010: the signal gives 0.21, assuming no signal 0.46 · the [discovery paper](../../../../knowledge/papers/paper_notes_koijen_carry_2018.md) itself: 0.60 for timing, 0.57 for holding | **not met** |

*Intuition for the Sharpe ratios:* at 0.2 a premium needs about a hundred years to be told from zero ($t = 0.2 \sqrt{100} = 2$);
at 0.4, twenty-five. That is why the evidence has to come from long samples and not from our twenty years.

## 3. The three sleeves that fall short

**Inflation.** A holder of inflation-linked bonds gives up the pay for inflation risk and keeps the pay for real-rate risk,
which the rates sleeve already earns. Week by week TIP moves with Treasuries: the 7–10 year fund IEF explains 51% of its
swings, SPY 1%. It is a kind of Treasury with a full vote of its own.

**Commodity.** The documented premium belongs to whoever holds dozens of futures in equal amounts and tops them up every
month. Ours holds six funds at inverse volatility. Since all six trade (February 2012), gold and silver take 34% of it on
average, between 18% and 47%. Bullion is held, not rolled, so that part earns neither a futures premium nor the bill rate.
Gold may still be worth holding in a crisis, but then the proposal should say so and expect no pay for it.

**Carry.** "High carry beats low carry" is documented **between** countries and asset classes. Our sleeve does something
else: it holds more or less of one country's bonds as its curve changes. On that, one study says yes, one says no, and the
paper that made carry famous finds timing and holding nearly equal. Our own recorded test found the same: a score of 0.223,
of which always holding gives 0.180 (timing adds 0.043, $t$ 0.74). What this sleeve earns for sure is duration.

Put together, **three of the seven equal votes (rates, TIP, carry) lean on the same thing: yields not rising.** I expected
credit to be a fourth. It is not: IEF explains 9% of that sleeve's weekly swings and SPY 35%.

**The four that pass have weak sides too.** Our three trend screens on the same 18 funds all failed: the gain over holding
was positive each time and never significant (0.3% to 2.4% a year, $t$ 0.55 to 1.26). The bonds of emerging countries (EMB)
have one full study for them ([4.3 points a year over two centuries](../../../../knowledge/papers/paper_notes_meyer2022.md))
and one against ([about zero in 1970–2000](../../../../knowledge/papers/paper_notes_klingen2004.md)).

## 4. What the studies say the book can earn

These replace the range "0.7–1.0" in section 5 of the proposal, which I had quoted from memory. No study I read reports that
much for a held, diversified portfolio.

| portfolio | period | Sharpe ratio | costs |
|---|---|---|---|
| stocks and bonds at equal risk ([Asness et al.](../../../../knowledge/papers/paper_notes_asness_risk_parity2012.md)) | 1926–2010 | 0.52 | none |
| the same without borrowing ([Anderson et al.](../../../../knowledge/papers/paper_notes_anderson_risk_parity2012.md)) | 1926–2010 | 0.50 | trading |
| with credit and commodities added (Asness et al.) | 1973–2010 | 0.62 | none |
| trend, 67 markets ([Hurst et al.](../../../../knowledge/papers/paper_notes_hurst2017.md)) | 1880–2016 | 0.76 | trading and fees |
| the same, last seven years | 2010–2016 | 0.41 | trading and fees |

Equal risk is a way to combine premia and not a premium itself, so it cannot carry the tier. The case it makes is this: it
needs **assets that are each paid**. A sleeve without a premium takes a full vote and dilutes the others.

## 5. What would make the book documented

Three changes to the draft, each for an economic reason. They follow from DX107 (a book of *documented* premia) and would be
right with the stricter gate too. No run has been made, so none of them reacts to a result.

| change | why | what it costs |
|---|---|---|
| **1. TIP joins the rates sleeve** | same risk, same payer | one vote fewer; TIP itself stays in the book |
| **2. The commodity sleeve becomes a broad basket, or goes** | only the basket is documented | it needs an allowed broad-basket fund and the second study read in full; if it goes, the book loses its one sleeve that gains from an inflation surge |
| **3. Carry goes, until it can be run across several countries** | one country's timing is not documented, and the rest is duration | one source of return fewer; a multi-country version needs foreign bond data |

With all three the sleeves are equity, government bonds, credit and trend, plus the basket if it can be had. The votes on
yields drop from three of seven to one of four or five. The votes on recessions (equity and credit) rise from two of seven to
two of four or five. So I would expect **larger losses in a recession and smaller ones in a rate shock**; this is read off the
votes, not tested. Trend, the added sleeve with the best evidence, would weigh more. Whether that is a better book is a
design question, not only a question of evidence.

The count of trials should not fall if carry leaves: its two screens were seen before the choice was made. The count is the
owner's to confirm.

## 6. Decisions for the lead

1. **Is question 4 the right standard** (an abstract does not count)? If abstracts counted, only the basket in change 2
   would move, from "one study short" to "met".
2. **Which of the three changes go into the draft before its first run?** I recommend 1 and 3 now, and 2 once the list of
   allowed broad commodity funds is checked.
3. **`evidence_tier` stays `novel`** until then. I will not touch it without your word.

## 7. What was not read

- By abstract or published summary only: Anarkulova et al. 2022; [Giesecke et al. 2011](../../../../knowledge/papers/paper_notes_giesecke2011.md)
  (a third credit study, US 1866–2008, about 0.8% a year); [Borri & Verdelhan 2011](../../../../knowledge/papers/paper_notes_borri_verdelhan2011.md);
  Barro & Misra 2016; Levine et al. 2018; [Bhardwaj et al. 2015](../../../../knowledge/papers/paper_notes_bhardwaj2015.md);
  [Baltussen, Swinkels & van Vliet 2021](../../../../knowledge/papers/paper_notes_baltussen2021.md);
  [Geczy & Samonov](../../../../knowledge/papers/paper_notes_geczy2017.md). Their sites refuse automated reading or charge for the text.
- As working papers, not compared with the printed version: Jordà et al., Ghaderi et al., van Binsbergen & Schwert, Thornton & Valente,
  Meyer et al., Klingen et al., Janardanan et al.
- AQR publishes the commodity index behind Levine et al. as a free data file (*Commodities for the Long Run: Index Level
  Data, Monthly*). With the owner's yes to that one download, its return and Sharpe ratio could be computed here, which
  would do the work of the missing table.
