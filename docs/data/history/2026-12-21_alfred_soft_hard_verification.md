# ALFRED vintages of IDEA-106's soft and hard data: verification for the owner's sign-off (G206, 2026-12-21)

**Verdict: WARN. 16 series, 87,128 published values, FAIL 0. Not signed off: the sign-off is the owner's.**
Nothing here reads a survey or an activity series against a return.

签收要点（中文）：

1. **硬数据（就业、工业产出、零售、开工、耐用品订单）修订很大，必须按当时公布的版本读。** 平均修订幅度是该序列
   月度变化离散度的 18%–41%。ALFRED 有每一版的公布日期：就业、工业产出、开工从 1950 年代起，零售从 2001-06 起，
   耐用品订单从 1999-07 起。研究只用"那一天能看到的那一版"。
2. **调查数据：密歇根消费者信心几乎不修订（3% 的月份改过，幅度 0.1%）。地区联储调查的季调版每年重估季节因子，
   修订幅度为其月度变动离散度的 21%–32%（按水平离散度算是 14%–27%，达拉斯 4%）；不季调版不修订（费城、达拉斯 0，纽约 0.03%）。** 建议研究用不季调版的 12 个月变化，
   12 个月变化本身就去掉了季节。
3. **地区联储调查的 ALFRED 版本只从 2014–2016 年开始。** 之前的历史只有一个版本。不季调版此后从未修订，
   所以把它当作当时就是这个数是合理的假设，但 2014 年之前无法验证。这一点需要你同意。
4. **ISM 和世界大型企业联合会（Conference Board）的调查不在 FRED 上。** 软数据这一侧用的是密歇根加三个地区联储调查。
5. **密歇根在 ALFRED 里记的是密歇根自己公布终值的日子（月初后约 26 天），FRED 实际上架晚约一个月**（应来源要求）：
   11 月的值 ALFRED 记为 2026-11-20，FRED 在 2026-12-18（密歇根下一次发布那天）才更新。**实盘数据源定为 FRED**，
   所以回测和实盘读同一个时点：一个月的值在"ALFRED 日期 + 35 天"与"密歇根下一次发布日"两者中较晚的那天才算公开，
   从当天或之后的第一个月末起使用（见 EDA 计划 §2d）。不用密歇根自己的发布，那是另一个数据源，需要单独核对。月中的初值不在 FRED 上。
6. **签收的范围**（签收后可原文抄入签收限制登记表，PR #381）：频率只限月度；每个序列按其公布日读取，
   实时起点见第 1 节表格"Real time from"列，之前的历史只作为某一版本里的历史读，数据读到 2025-09-30；
   用途只限 IDEA-106 的 EDA 及其后的检验中按"首次公布"和"某日可见版本"读取，不得把最新修订值当作当时已知。
   英文原句见第 5 节。

| What | Kind | Made on (SGT) | Data to |
|---|---|---|---|
| `fred/macro/alfred_us/native`, 16 series, 87,128 rows (every published value with its publication day) | new ingest, code `5b5570ff` (clean) | 2026-12-21 06:49 | FRED as of 2026-12-21 |
| the checks below | new run, same code | 2026-12-21 06:49 | same |

- Lake: `data_lake/raw/fred/macro/alfred_us/native/ingest=2026-12-21/<SID>.parquet` (as received) and
  `data_lake/clean/fred/macro/alfred_us/native/series_id=<SID>/part-000.parquet`, manifest `_ingest_manifest.json`
  with the sha256 of each series (git-ignored).
- Checks: `data/verification/fred/macro/alfred_us/2026-12-21/report.{md,json}`; the two earlier runs of the same day
  are kept beside it as `2026-12-21_run1` (FAIL) and `2026-12-21_run2` (WARN, 11 series).
- Code: `alpha_research/quant_data/pipelines/ingest_alfred.py`, `alpha_research/quant_data/verify_alfred.py`.

```
python -m alpha_research.quant_data.pipelines.ingest_alfred
python -m alpha_research.quant_data.verify_alfred
```

## 1. The series

Free, from FRED's ALFRED archive (every vintage of each series, with the day it was published). US only.

| Side | Series | What it is | History | Vintages from | Real time from (1) | Days after month start, median / max (2) | Revision, share of spread (3) | Verdict |
|---|---|---|---|---|---|---|---|---|
| soft | UMCSENT | Michigan consumer sentiment, final reading | 1952-11 (quarterly to 1977) | 1998-07-31 | 1998-08 | 27 / 57 | 0.001 (3% of months) | WARN (gaps before 1978) |
| soft | GACDFNA066MNFRBPHI | Philadelphia Fed, current general activity, not seasonally adjusted | 1968-05 | 2015-04-16 | 2015-05 | 17 / 48 | 0 | WARN (real time late) |
| soft | NOCDFNA066MNFRBPHI | Philadelphia Fed, new orders, not seasonally adjusted | 1968-05 | 2015-04-16 | 2015-05 | 17 / 48 | 0 | WARN (real time late) |
| soft | GACDINA066MNFRBNY | New York Fed Empire State, general business conditions, not seasonally adjusted | 2001-07 | 2014-03-17 | 2014-04 | 14 / 17 | 0.0003 (21% of months) | WARN (real time late) |
| soft | NOCDINA066MNFRBNY | Empire State, new orders, not seasonally adjusted | 2001-07 | 2014-03-17 | 2014-04 | 14 / 17 | 0.0003 (20% of months) | WARN (real time late) |
| soft | BACTUAMFRBDAL | Dallas Fed Texas manufacturing, general business activity, not seasonally adjusted | 2004-06 | 2016-01-25 | 2016-02 | 27 / 60 | 0 | WARN (real time late) |
| soft | GACDFSA066MSFRBPHI | Philadelphia Fed, general activity, seasonally adjusted | 1968-05 | 2015-04-16 | 2015-05 | 17 / 48 | 0.21 | WARN (real time late) |
| soft | NOCDFSA066MSFRBPHI | same, new orders, seasonally adjusted | 1968-05 | 2015-04-16 | 2015-05 | 17 / 48 | 0.23 | WARN (real time late) |
| soft | GACDISA066MSFRBNY | Empire State, general conditions, seasonally adjusted | 2001-07 | 2014-03-17 | 2014-04 | 14 / 17 | 0.29 | WARN (real time late) |
| soft | NOCDISA066MSFRBNY | Empire State, new orders, seasonally adjusted | 2001-07 | 2014-03-17 | 2014-04 | 14 / 17 | 0.32 | WARN (real time late) |
| soft | BACTSAMFRBDAL | Dallas Fed, general activity, seasonally adjusted | 2004-06 | 2016-01-25 | 2016-02 | 27 / 60 | 0.08 | WARN (real time late) |
| hard | PAYEMS | nonfarm payrolls | 1939-01 | 1955-05-06 | 1955-05 | 35 / 80 | 0.18 (monthly change) | PASS |
| hard | INDPRO | industrial production | 1919-01 | 1927-01-26 | 1927-01 | 45 / 93 | 0.38 | PASS |
| hard | RSAFS | retail and food services sales | 1992-01 | 2001-06-13 | 2001-06 | 44 / 85 | 0.21 | PASS |
| hard | HOUST | housing starts | 1959-01 | 1960-07-21 | 1960-07 | 47 / 130 | 0.41 | PASS |
| hard | DGORDER | durable goods new orders | 1992-02 (now) | 1999-08-04 | 1999-07 | 55 / 86 | 0.37 | PASS |

(1) The first month from which every later month was first published after the series' first vintage: before it,
the only value is the one in the first vintage, published years later. (2) Days from the reference month's first day
to its first publication, for months published in real time. (3) Mean absolute difference between the first and the
latest value, divided by the standard deviation of the measure's **month-to-month change**: the change of the index
level for the surveys and Michigan, the change of the monthly percent change for the activity series (corrected
2026-12-21 after G207: an earlier wording said "the level" for the surveys). Divided instead by the standard deviation
of the level, the adjusted surveys' revisions are 0.14 (Philadelphia general activity), 0.19 (Philadelphia new orders),
0.24 and 0.27 (Empire), 0.04 (Dallas), and still 0 for the unadjusted versions; G207 measured the same. "Share of
months" is how many observations were ever revised.

How to read the revision column: 0.38 for industrial production means the first print of a month's change is off its
current value by 38% of a typical month's change. A rule fed the current values would see a cleaner economy than
anyone saw at the time. The Michigan reading's 0.001 means the number published is the number kept.

What it means for IDEA-106: the card's thesis is that surveys turn before activity. The hard side, which the card says
is revised heavily, must be read as first published; ALFRED gives that for every activity series over the whole
training window. The soft side's seasonally adjusted surveys are revised almost as much as the activity data, so their
current history would flatter the surveys: use the not seasonally adjusted versions.

## 2. Checks

Thresholds and golden values were fixed before the first run (in `verify_alfred.py`'s docstring).

| Level | Check | Result |
|---|---|---|
| L0 | manifest success, sha256 of each series file, row counts | PASS (16 of 16) |
| L1 | schema; no two values with the same reference month and publication day; values finite; no vintage that repeats the value before it | PASS |
| L2 | first observation = FRED's `observation_start`; gaps over 45 days (WARN); last observation older than 90 days (WARN); real time starts after 2001-07 (WARN) | WARN: UMCSENT 92 gaps (quarterly survey 1952-1977); the ten regional surveys start real time in 2014-04 to 2016-02 |
| L3 | domain: diffusion indexes within ±100, levels above 0 | PASS |
| L4 | the latest vintage equals the series FRED serves today, and no value is published before its month starts | PASS |
| L5 | publication days after month start (reported; delays over 75 days listed) | reported, table above |
| L6 | golden first prints of April 2020, from the agencies' own releases | PASS 9 of 9 |
| L7 | revision size (reported) | reported, table above |

Golden first prints, April 2020 (published value against the source's press release):

| Series | Want | Got | Published |
|---|---|---|---|
| PAYEMS change, thousands | −20,500 | −20,500 | 2020-05-08 |
| INDPRO change | −11.2% | −11.25% | 2020-05-15 |
| RSAFS change | −16.4% | −16.45% | 2020-05-15 |
| HOUST, thousands annualised | 891 | 891 | 2020-05-19 |
| DGORDER change | −17.2% | −17.23% | 2020-05-28 |
| Philadelphia Fed general activity (seasonally adjusted) | −56.6 | −56.6 | 2020-04-16 |
| Empire State general conditions (seasonally adjusted) | −78.2 | −78.2 | 2020-04-15 |
| Dallas Fed general activity (seasonally adjusted) | −73.7 | −73.7 | 2020-04-27 |
| Michigan sentiment, final | 71.8 | 71.8 | 2020-04-24 |

Michigan's dates are the source's, not FRED's. FRED's notes say "At the request of the source, the data is
delayed by 1 month", and FRED last updated the series on 2026-12-18 with November as its last month, yet ALFRED dates
November's value 2026-11-20, the day the University of Michigan published its final November reading (vintage dates
from FRED's API, 2026-12-21). So ALFRED records when Michigan made the number public, not when FRED had it. **The live source chosen is FRED**
(one vendor, already checked), so backtest and live rule read the same point in time: the EDA plan (§2d) counts
Michigan's value as public on the later of 35 days after its ALFRED date and Michigan's next release day (the one
FRED posting observed fell on Michigan's next release), from the first month-end on or after that day, never on Michigan's own
day. Reading Michigan's own release would be a second source with its own check; it is not chosen. The
April 2020 golden value confirms the date for one month (final 71.8, published by Michigan on 2020-04-24); earlier
months could not be checked against Michigan's own calendar here.

ALFRED's Dallas dates run one release late in 8 months (2018-08 to 2019-02 and 2021-05; found by G207, PR #390,
against the Dallas Fed's own release of 2018-12-31): the Dallas Fed releases on the last Monday of the reference month,
a Tuesday after a holiday. Late dates make the data staler, not earlier, so they cause no look-ahead; they are where
the earlier proposed Dallas lag of 60 days came from.

Delayed releases (first publication more than 75 days after month start, from 2001): the 2013 shutdown (housing
starts for September and October 2013), the 2018-19 shutdown (housing starts and durable goods for December 2018) and
the 2025 shutdown (September to December 2025 for payrolls, industrial production, retail sales, housing starts,
durable goods; housing starts also for February 2026). These are facts about timing, not gaps: a study reading each
value on its own publication day handles them; a fixed lag would have to be at least as long.

## 3. What changed between the three runs of 2026-12-21

Nothing here was loosened. Each change fixed how the data were stored or read, and each earlier report is kept.

1. **Run 1, FAIL.** UMCSENT and INDPRO failed "a vintage repeats the value before it" (92 and 26), and DGORDER failed
   its start date (1958 against FRED's 1992-02) and the latest-equals-FRED check (408 months). One cause: the ingest
   dropped ALFRED's empty values ('.'), which mean "no value in this vintage". DGORDER's 1958-1991 history was
   withdrawn in the vintage of 2001-05-25 (408 empty rows); with them dropped, the withdrawn values looked current.
   INDPRO's 1919-1953 rows were blank in some vintages (600 empty rows), and UMCSENT's months without a survey were
   blank in 2003 and 2018 (302 empty rows); dropping them made a value that came back unchanged look like a revision.
   The ingest now keeps every row as received; the latest value leaves withdrawn months out.
2. **"Real time from"** was the first month first published after the first vintage. PAYEMS showed the definition
   was wrong when the first vintage does not hold the whole history: its 1939 values first appear in 1961. It is now
   the first month from which every later month was first published after the first vintage. A version that also
   required publication within 120 days was tried and dropped the same hour: the shutdown delays listed above broke it.
3. **Run 2, WARN, 11 series.** The seasonally adjusted regional surveys turned out to be revised by 21%-32% of
   their spread, each year when the seasonal factors are re-estimated. That contradicts the card's premise that
   surveys are hardly revised, for those versions. **Run 3** added the not seasonally adjusted versions of the five
   survey series; their revisions are zero or near zero.

## 4. Proposed publication lags (`alpha_research/quant_data/pit.py`, a proposal in the PR)

The study itself reads each value on its own ALFRED publication day. The lags in `pit.py` matter only for the
latest-vintage path (`get_data`), which must never be used for the hard side in this study. Proposed: the largest
publication day of 2016-03 to 2025-08 (114 months, after all real-time starts). UMCSENT 92 (57 on Michigan's own
release days, plus 35 because FRED, the live source, posts the value about four weeks later; changed after G207), the Philadelphia Fed
26, the Empire State 17, the Dallas Fed 32 (its own calendar: the last Monday of the reference month, a Tuesday
after a holiday, so by day 32 at the latest; ALFRED's late dates gave 60 and were corrected after G207), DGORDER 82. PAYEMS, INDPRO, RSAFS and HOUST are in `pit.py` already
(38, 45, 45, 48); their measured maxima over the same months are 40, 48, 75 and 87, all four above the lags in `pit.py`
lags. That is recorded here, not changed: a change to an existing lag is a separate decision.

## 5. What the owner is asked

Sign off `fred/macro/alfred_us/native` at WARN for IDEA-106's EDA, with these limits:

- monthly data, each value read from the first month-end on or after the day it counts as public (EDA plan §2d: its ALFRED
  publication day; for Michigan the later of that day + 35 and Michigan's next release, since FRED is the live source;
  for the regional surveys before ALFRED's start, their own release calendars); the hard side never from the latest
  vintage;
- the regional surveys in their not seasonally adjusted versions; before their real-time start (2014-04 to 2016-02)
  their single vintage is taken as known at the time, which is unverifiable before ALFRED and rests on the fact that
  these versions have not been revised since;
- UMCSENT from 1978 (monthly survey).

The sign-off's limits in the words the sign-off limits register (PR #381) can copy, one sentence:

> Monthly frequency only; read to 2025-09-30, each series from its real-time start in section 1 (earlier months only as
> history inside a vintage); use limited to first-print and as-of reads of the stored vintages for IDEA-106's EDA and its
> tests, never the latest revised values as if known at the time; the seasonally adjusted regional surveys only for the
> revision audit.

Open questions: none on the data. The lags in section 4 for the four existing series are a separate item for the lead.
