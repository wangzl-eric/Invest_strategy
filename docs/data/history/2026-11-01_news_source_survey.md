# News source survey (WP-1.5, 2026-11-01)

**Decision: archive the GDELT 2.0 GKG 15-minute files forward, daily, filtered to finance themes.**
The data budget is $0/month, and D17 says no news signals until history accrues.

## What was compared

| Source | Key needed | History | Limits | Point-in-time basis | Result |
|---|---|---|---|---|---|
| **GDELT GKG files** | No | Feb 2015 on | None found; about 480 MB a day to fetch | 15-minute batch time, plus our receipt time | **Chosen** |
| GDELT DOC 2.0 API | No | Article lists: last 3 months only | One request per 5 seconds, 250 records a query | `seendate`, plus our receipt time | Rejected: every call returned 429 here |
| Finnhub | Yes | Unconfirmed | 60 calls a minute reported | Unconfirmed | Not tried: needs owner sign-up |
| Marketaux | Yes | Unconfirmed | About 100 requests a day, few articles per request reported | Unconfirmed | Too small for a daily archive |
| Alpha Vantage news | Yes | Unconfirmed | About 25 requests a day reported | Unconfirmed | Too small for a daily archive |
| NewsAPI developer plan | Yes | Unconfirmed | About 100 requests a day, delayed about 24 hours, developers only, reported | Unconfirmed | Terms look unsuited to a standing archive |

The GDELT rows were tested from this machine on 2026-11-01. The keyed rows come from third-party
aggregators, not the providers' own pricing pages, so treat them as unverified. None of them was
needed once GDELT worked with no key.

## Why GKG files

- **No account and no quota.** The job cannot fail on a key or a monthly cap.
- **The DOC API is not dependable here.** It returned 429 on every call, including at one request
  per 12 seconds, and its message directs heavy users elsewhere. The raw files are served
  separately and responded normally.
- **Theme tags and tone come with each row**, so filtering needs no text processing. Only metadata
  is stored (URL, source, title, tone), never article text.
- **A missed day is recoverable.** GDELT keeps the files, so a day missed while the laptop was asleep
  can be fetched later. Its receipt time is then honestly later.

Sample of five files from 2026-10-30: 3.2-5.8 MB each zipped, about 1,100 rows per file, 13% kept by
the theme filter. First archived day, 2026-10-31 (a Saturday): all 96 files, 6,436 articles, a 0.66 MB
Parquet file. Weekdays should run higher; at about 1 MB a day the archive grows by under 0.5 GB a year.

## Point-in-time semantics

- `published_at` is GDELT's 15-minute batch time, not the publisher's timestamp.
- `published_at_available_at` is **our receipt time**, and it keys the `news` facade kind. A daily job
  makes a row available the day after publication at the earliest.
- History deliberately starts at the first archived day. Backfilling 2015-2026 is possible but is not
  what D17 asks for: a backfilled row has a receipt date of today, so it would add no point-in-time
  history anyway.

## Terms

The GDELT Project's About page allows unlimited use for academic, commercial or governmental purposes,
and requires a citation and a link to gdeltproject.org on any use or redistribution. Anything
published from this archive must cite it. The separate GDELT Cloud product has its own terms and is
not used here.

## Limits to keep in mind

- Coverage is whatever GDELT crawls. It is broad but not a wire feed: the top sources on 2026-10-31
  were themarketsdaily.com, fool.com and dailypolitical.com, and auto-generated stock pages are common.
  Source-quality filtering is a research step for later.
- The English-only file is used. GDELT's translated feed is not archived.
- Theme tags are machine-assigned, so a topic is a noisy label.
- The dataset has no sign-off, so the facade refuses reads without `allow_unverified=True`. That is
  intended: it should stay that way until there is enough history to verify and use.

## Sources

- [GDELT DOC 2.0 update: search range and output limits](https://blog.gdeltproject.org/doc-2-0-updates-1-5-year-searching-and-updated-mobile-interface/)
- [About GDELT (terms of use)](https://www.gdeltproject.org/about.html)
- [FRED API: release dates](https://fred.stlouisfed.org/docs/api/fred/release_dates.html)
- [Third-party comparison of free financial news APIs](https://qveris.ai/guides/best-free-financial-news-api/)
- [Third-party pricing notes: NewsAPI](https://apicostcalc.com/de/newsapi.html), [Finnhub](https://apicostcalc.com/finnhub.html), [Alpha Vantage](https://apicostcalc.com/alpha-vantage.html)
