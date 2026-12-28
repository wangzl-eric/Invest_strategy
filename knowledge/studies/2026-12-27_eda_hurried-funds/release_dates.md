# When were the weekly CFTC Commitments of Traders reports public? (G304, question 1)

Positions 2010-01-05 to 2025-09-30. Pages read 2026-12-27. No price was read.
Table: `release_dates.csv`, made by `release_dates_build.py` (same folder).

## The rule (CFTC's own pages)

- A report gives positions at Tuesday's close. It comes out on Friday at 3:30 p.m. Eastern.
- A federal holiday delays it by one or two days. The release schedule marks such dates with an asterisk.
  In the tables read, a Monday holiday does not delay; a Wednesday, Thursday or Friday holiday does.
- When Tuesday (or the day) is a holiday, the positions can be Monday's. Seven weeks here: 2012-12-24, 2012-12-31,
  2017-07-03, 2018-12-24, 2018-12-31, 2020-12-21, 2023-07-03.
- Since 8 April 2011 the CFTC says: no report in a week in which a lapse in funding sends its staff home on
  Wednesday, Thursday or Friday.

## Delayed or missed publication

| Period | Positions | Published | Where the day comes from |
|---|---|---|---|
| Shutdown 2013 | 1 Oct to 29 Oct (5 reports) | 25 Oct, 28 Oct, 30 Oct, 1 Nov, 6 Nov 2013 | press release 6745-13 gives the period (first delayed report 25 Oct; normal by 8 Nov); each day is the date on the CFTC archive page |
| (first normal) | 5 Nov 2013 | 8 Nov 2013 | archive page |
| Shutdown 2018-19 | 24 Dec 2018 | 1 Feb 2019 | press release 7864-19 |
| Shutdown 2018-19 | 31 Dec 2018 to 26 Feb 2019 (9 reports) | 5, 8, 12, 15, 19, 22, 26 Feb, 1 and 5 Mar 2019 | press release 7864-19 (twice a week until current); each day is the archive page date |
| Broker outage 2023 | 31 Jan, 7, 14, 21, 28 Feb, 7 Mar | 24 Feb, 3, 8, 10, 14, 16 Mar 2023 | CFTC announcements; archive page dates agree |
| (also announced) | 14 Mar 2023 | 21 Mar 2023 | same |
| Shutdown 2025 | 30 Sep 2025 | 19 Nov 2025 | press releases 9138-25 and 9147-25 |

Announced holiday or one-off cases: 2014-07-01 (out early, Friday 4 July, by a processing mistake: public before
Monday), 2014-12-23 (Tuesday 30 Dec), 2015-06-30 (Monday 6 July), 2018-12-18 (21 Dec, last one before the shutdown),
2020-12-21 (28 Dec), 2021-06-15 (21 June), 2025-01-07 (13 Jan, day of mourning).

No time of day is stated for the delayed reports (column `published_hour_ny` = "not stated"); the 2025 catch-up
release is stated as 3:30 p.m.
Elsewhere 15:30 is the CFTC's standing hour; it was not confirmed week by week.

## Columns of the table

- `published_date`: the day, or `not usable` where no CFTC page gives it.
- `second_source_date`: for those holiday weeks, the Monday that a news page or a reprinted CFTC notice gives.
  Kept apart. It is not a CFTC page read by us.
- `cftc_page_date`: the "Updated" date on the CFTC archive page, where that page was read.
- `rule_or_announcement` says what the day rests on and how much was checked. "normal rule, no page read" means: the rule only.

## What is uncertain

1. **The archive page date is not reliable.** In several holiday weeks it shows the holiday itself, a Saturday,
   or the Friday, while the report came out on Monday. One page (2012-11-27) shows the day of a re-issue.
   One (2010-02-09) shows a date before the positions day; that week is `not usable` and its status `unknown`.
2. **Most normal weeks were not opened.** A random sample of 36 normal weeks (seed 304) was read: 35 showed the
   week's Friday, 1 showed the re-issue of 2012-11-27. The other normal weeks rest on the CFTC's rule.
   A late release that the CFTC never announced would not show here.
3. The delayed days of 2013 and 2019 are archive page dates inside an announced period, not an announced list.
4. Positions read today from the archive can include later corrections. Publication day does not settle that.
5. Outside the range: from 16 December 2026 the CFTC publishes twice a week (release 9336-26).

## Weeks not public before the Monday session after the positions day

"Not public" = the publication day is that Monday or later (a Monday 3:30 p.m. release comes after the Monday
open). "Unknown" (2010-02-09) is counted in the column of its own. When that Monday is itself a market holiday, the
week is still counted by its date. All numbers below are printed by `release_dates_build.py`.

| Year | Reports | Not public | holiday or day of mourning | shutdown or outage | Unknown |
|---|---|---|---|---|---|
| 2010 | 52 | 4 | 4 | 0 | 1 |
| 2011 | 52 | 2 | 2 | 0 | 0 |
| 2012 | 53 | 2 | 2 | 0 | 0 |
| 2013 | 52 | 9 | 4 | 5 | 0 |
| 2014 | 52 | 3 | 3 | 0 | 0 |
| 2015 | 52 | 5 | 5 | 0 | 0 |
| 2016 | 52 | 2 | 2 | 0 | 0 |
| 2017 | 52 | 2 | 2 | 0 | 0 |
| 2018 | 53 | 5 | 3 | 2 | 0 |
| 2019 | 52 | 12 | 4 | 8 | 0 |
| 2020 | 52 | 5 | 5 | 0 | 0 |
| 2021 | 52 | 5 | 5 | 0 | 0 |
| 2022 | 52 | 2 | 2 | 0 | 0 |
| 2023 | 52 | 9 | 2 | 7 | 0 |
| 2024 | 53 | 5 | 5 | 0 | 0 |
| 2025 (to 30 Sep) | 39 | 4 | 3 | 1 | 0 |
| All | 822 | 76 | 53 | 23 | 1 |

2010 to 2021 alone: 56 not public and 1 unknown, out of 626 reports. In 13 of those 626 weeks the CFTC page gives no day (`not usable`); over the whole range 14 weeks.

The one early case, 2014-07-01 (out on the holiday, 4 July), is public.

Normal weeks count as public by the rule; no count here tests that for the weeks not opened.

## Pages

- Release schedule: https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm
- About the reports: https://www.cftc.gov/MarketReports/CommitmentsofTraders/AbouttheCOTReports/cot_about
- Historical special announcements: https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm
- 2013 shutdown: https://www.cftc.gov/PressRoom/PressReleases/6745-13
- 2018-19 shutdown: https://www.cftc.gov/PressRoom/PressReleases/7864-19
- 2023 outage: https://www.cftc.gov/PressRoom/SpeechesTestimony/cftcstatement020223 ,
  https://www.cftc.gov/PressRoom/PressReleases/8655-23 , https://www.cftc.gov/PressRoom/PressReleases/8662-23
- 2025 shutdown: https://www.cftc.gov/PressRoom/PressReleases/9138-25 , https://www.cftc.gov/PressRoom/PressReleases/9147-25
- Twice-weekly change: https://www.cftc.gov/PressRoom/PressReleases/9336-26
- Archive pages: `https://www.cftc.gov/sites/default/files/files/dea/cotarchives/YYYY/futures/deamgelfMMDDYY.htm`
  (three are filed under another date: 2013-12-31, 2014-11-25, 2019-12-24). Per week in the table.
- Second sources: per week in the column `second_source`.
