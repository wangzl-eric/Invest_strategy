<!-- 2026-12-22: G240 plan, written by researcher session rf-team-g162-credit-hedge for the research lead. A plan only:
no fund return is read (ANGL, FALN, HYG, HYBB), no look, no trial, no spec. -->
# IDEA-110: a free, live signal that a downgrade wave has begun (plan, G240)

*2026-12-22 · plan written before any candidate series is read · part of IDEA-110's EDA folder*

**Why it matters.** IDEA-110's EDA found ANGL's excess beyond its rating and duration controls concentrated in the
24 months after the two downgrade waves (training +5.1% a year, t 3.51, against +1.1% otherwise), but the wave dates
(W1 2015-12, W2 2020-02) were fixed with hindsight from public reports. To trade the effect, a wave has to be seen as
it starts, from data that are free, published at the time, and say something a plain credit-spread or VIX threshold
does not.

**What was looked at before writing this.** Only metadata: which series the lake holds, and for two FRED series their
first and last dates (the files were deleted unread). No value of any candidate in any wave or sell-off was read.

## 1. Mechanism: what a wave looks like and why a series should move then

A wave is a burst of downgrades from BBB to BB that hits a sector or a few very large issuers at once (telecom and
energy 2001-02, GM and Ford 2005, banks and industrials 2008-09, energy and metals 2015-16, autos, energy and
consumer firms 2020). Before it, the agencies move many BBB- issuers to negative outlook or CreditWatch; during it,
the cuts force insurers, investment-grade index funds and IG-only mandates to sell at the month-end exclusions, and
the high-yield market has to absorb a block of new BB supply that is large against its size.

An ordinary sell-off (1998, 2011, 2018 Q4, 2022) widens all spreads and lifts VIX, but the ratings do not move much:
there is fear but no forced supply at the rating boundary. So a wave signal has to measure **the rating boundary
itself**: the pipeline of BBB- issuers on watch, the cuts as they happen, or the price of the lowest IG bucket against
the highest. A series that moves in every sell-off, as spreads and VIX do, cannot tell a wave from fear; it is the
rival, not a wave signal.

## 2. Candidates (at most five)

| | Series | Source, cost, live? | First date | Publication lag | In the lake, signed off? | How it can fail |
|---|---|---|---|---|---|---|
| R | **Rival:** BAA10Y in its 10-year percentile ≥ 0.8 (IDEA-111's state), or VIX ≥ 30 | FRED, free, live | BAA10Y 1986-01 (used from 1993, RES-001); VIX 1990-01 | 1 day | yes, `fred/macro/global`, signed off WARN 2026-11-04 | it is on in every sell-off, wave or not |
| C1 | Moody's Baa minus Aaa seasoned yield (DBAA − DAAA): the bottom of IG against the top | FRED, free, live | DBAA 1986-01-02, DAAA 1983-01-03 | 1 day | **no**; needs an ingest and the owner's sign-off | the indexes are long bonds of a few large issuers and drop downgraded bonds, so the gap may just track the rival; Moody's could limit FRED's history as ICE did (FRED-KI-1) |
| C2 | S&P Global Ratings' monthly count of **potential fallen angels** (issuers rated BBB- with a negative outlook or on CreditWatch negative) | S&P research articles ("This Month in Credit", fallen-angel reports); free to read, some behind a free registration; live monthly | **unknown**: counts are quoted for 2019-2024 in free articles; whether a month-by-month history back to 2005 can be rebuilt from free articles is not known | about 2-6 weeks after month-end | **no**; no machine-readable history; S&P's terms may forbid storing or redistributing it | counts issuers, not par (GM and Ford in 2005 were two issuers and most of the year's volume); the agency's own clock, which can lag the market; history may not be rebuildable |
| C3 | Every S&P, Moody's and Fitch rating action, from the agencies' SEC Rule 17g-7(b) rating-history files (XBRL) | SEC rule, free on each agency's site | histories of ratings outstanding since 2012-06; files since 2015-06 | **up to 12 months** after the action (issuer-paid ratings) | no | **not live**: useful only to date past waves month by month (a better yardstick from 2012), never as a signal |
| C4 | Count of news articles saying an issuer was "cut to junk" or became a "fallen angel" (GDELT DOC 2.0 timeline) | GDELT, free, live (15 minutes) | 2017-01-01 | none | no | covers one wave (2020) only, so it cannot be judged; attention is not par volume; GDELT keeps no fixed vintages, so a result cannot be reproduced exactly |

Two signals named in the EDA's first failure review are left out of the table: ANGL's month-end dollar volume (free and
live, but from 2012, so two waves, short of pass rule 1) and a high-yield minus investment-grade return gap (a spread
measure of the rival's kind, and it reads fund returns). Added 2026-12-22, after the plan's first version.

Only C1 and C2 are free and live with a chance of history before 2015. C1 is cheap to test but unlikely to be
distinct from the rival. C2 measures the right thing (the pipeline at the rating boundary) but its history may not be
recoverable from free sources.

## 3. The yardstick: published yearly fallen-angel volumes

No free source publishes one yearly series on one rule. What could be found (2026-12-22, by a search subagent of this
session; "original" = the number seen in the source's own text or figure, "WB" = through a Wayback copy of the
source's page; "second hand" = a search snippet or a news article quoting it):

| Year | Value | Rule | Source, location | Read |
|---|---|---|---|---|
| 2001 | none found | | | |
| 2002 | $158.5bn par | IG bonds cut to non-IG, probably US | NYU Stern working paper wpa03010, page unknown | second hand (PDF returned 503) |
| 2002 | $202bn, "record" | unknown | Houston Chronicle article | second hand |
| 2005 | about $100bn, "record" | index-eligible US (J.P. Morgan) | JPM note quoted by WealthManagement.com, 2020 | second hand |
| 2005 | "highest calendar year ever", no number | ICE BofA US Fallen Angel index entries | VanEck, "Fallen Angel Bonds: A Record Year Ahead?", 2020-04-01, body text | original (WB) |
| 2008 | none found | | | |
| 2009 | $141bn, "prior record" | US IG debt cut to HY, index not named | Invesco, "Fallen angels: This time is different", 2020-04-21, body text | original |
| 2015 | $40bn | US bonds cut from IG to HY | AllianceBernstein, "Some Energy Fallen Angels Find Their Wings", 2016-05-31, body text | original |
| 2016 | over $64bn in Q1 alone | same | same | original |
| 2019 | $17bn, lowest since the index began (2003) | ICE index entries, market value | VanEck, "A Big Month for Fallen Angels…", 2020-03-01, body text | original (WB) |
| 2019 | "close to the average of the past five years" | US nonfinancial, cut to spec grade | Federal Reserve, Financial Stability Report, May 2020, p. 37 | original |
| 2020 | about $165bn | ICE index entries, market value | VanEck, "Fallen Angels: The Year In Review", 2021-01-13, body text | original (WB) |
| 2020 | about $125bn, late Feb to May | US nonfinancial | Fed FSR, May 2020, p. 37-38 | original |
| 2003-04, 2006-07, 2010-14, 2017-18, 2021-23 | none found (2021 and 2023 only as shares of index value, second hand) | | | |
| 2024 | 5 issuers, about $6.4bn | ICE index | VanEck, "Elevated Yields Spark Fallen Angels' Appeal", 2025-01-22, body text | count original, amount second hand |
| 2025 | 10 issuers, over $22bn | ICE index | VanEck, "Fallen Angels Deliver Again…", 2026-01-15, body text | original |

The figures use different rules (one agency or the composite of three; par or market value; index-eligible or all
debt; nonfinancial only or all) and must not be spliced. The only one-rule series, the ICE BofA US Fallen Angel
index's yearly entries (2004 on), is stated in free text for four years only; the full history is ICE's and paid, as
are S&P's and Moody's yearly studies (spglobal.com refused the scripted reads). The quiet years that matter for the
rival (2011, 2018, 2022) have **no number** at all. So today the yardstick can name the waves (2002, 2005, 2009,
2015-16, 2020, from mixed sources) but cannot rank years on one rule or show that the fear-only sell-offs were quiet.

## 4. Pass rule and close rule (written before any series is read)

**Wave years and sell-off years, from the yardstick only.** A *wave year* is a year whose US fallen-angel par is at
least twice the median year of one source's own series (one rule, no splicing). A *non-wave sell-off* is a year with
at least one month of the rival on and that source's volume below its median: expected to include 2011, 2018 and 2022,
but the classification follows the numbers, not this list. Without such a series (§3) neither class can be formed,
and close rule 1 below applies.

**The flag, fixed now.** For a candidate $s_t$ read on the last trading day of month $t$ (after its publication lag),
the flag is on when $s_t$ is at or above the 80th percentile of its own previous 120 month-ends (at least 60), the
rule IDEA-111 used for the rival. C2 is a count, so the same percentile rule applies to the count.

**Pass (the card's timing part is kept):** all three of
1. the candidate's history covers at least three wave years;
2. its flag is on in every covered wave year, no later than the third month of the year's main burst (the dated
   events of §3: for example 2005-05 for GM and Ford, 2020-03 for 2020);
3. it is distinct from the rival: it is **off** in at least half of the covered non-wave sell-offs in which the rival is
   on, or on at least two months **before** the rival in at least two waves.

**Close (the wave-signal piece is closed, the card's timing part with it):** any one of
1. no candidate is free, live and has history covering three wave years (C2's history cannot be rebuilt), or the
   yardstick cannot be formed from one free source on one rule;
2. a covered wave year passes with the flag off;
3. the flag agrees with the rival's in every covered episode, so it adds nothing;
4. the candidate needs a paid source.

Each candidate is judged once, in the order C1, C2. Neither result is a trial; no fund return is read. A candidate
that passes goes back to the lead as a new state proxy for a separate, counted look, under a new plan.

## 5. What ten episodes can and cannot tell apart

About five wave years and four or five non-wave sell-offs make roughly ten episodes, read at yearly resolution. That
can tell apart **a series that sees every wave and stays quiet in fear-only sell-offs** from **one that moves in every
sell-off** (the rival): those are opposite patterns across the whole list. It cannot estimate a hit rate, a false-alarm
rate or a lead time in months with any precision; one miss or one false alarm changes the verdict; and yearly
volumes do not date a wave's start, so lead time rests on the few dated events. A pass would be a reason to look
further, not evidence.

## 6. Recommendation

**Close the wave-signal piece now, without reading any series.** Close rule 1 holds on what is known before any
read, twice over:
- No candidate is free, live, distinct and long enough. C1 is free and live but is a spread at the IG floor and
  expected to track the rival; C2 measures the right thing, but no free month-by-month history is reachable (counts
  are quoted only for 2019-2024 and S&P's pages refuse scripts); C3 is not live (up to 12 months late); C4 starts in
  2017 and holds one wave.
- The yardstick is not free on one rule: the waves can be named, the quiet years cannot be shown quiet, so even a good
  candidate could not be shown distinct from the rival.

For IDEA-110 this leaves the EDA's verdict as it is: the excess is concentrated after waves, but a wave is known only
afterwards, so the timing part is a description, not a rule. The card keeps only what does not need timing (hold the
fallen-angel fund at the same volatility all the time), which the EDA found earns little beyond its controls outside
waves (+1.1% a year, t 0.93, training).

**What would reopen it** (owner's decisions, not asked here): buying ICE's fallen-angel index history (a data
purchase, which would give both the yardstick on one rule and the trace), or a hand-collected monthly S&P
potential-fallen-angel count back to 2005 if S&P's terms allow it. Without one of these, C1 alone is not worth a
data sign-off.
