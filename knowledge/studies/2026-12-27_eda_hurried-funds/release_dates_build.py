"""Publication day of each weekly CFTC COT report, positions 2010-01 to 2025-09 (G304, question 1).

Rule + exceptions typed from pages read on 2026-12-27. Output: release_dates.csv beside this file.
Reads only the report_date column of the local disaggregated table, to check the list of positions dates.
No price is read.
"""
import glob
import os
from pathlib import Path

import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("IBKR_SHARED_ROOT") or HERE.parents[2])
LAKE = str(
    ROOT / "data_lake/clean/official/positions/cftc_cot/native/table=disaggregated"
)
ANN = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm"
SCHED = (
    "https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm"
)
PR2013 = "https://www.cftc.gov/PressRoom/PressReleases/6745-13"
PR2019 = "https://www.cftc.gov/PressRoom/PressReleases/7864-19"
PR2025 = "https://www.cftc.gov/PressRoom/PressReleases/9147-25"
ARCH = "https://www.cftc.gov/sites/default/files/files/dea/cotarchives/{y}/futures/deamgelf{f}.htm"
MV = "https://mondovisione.com/"


def ts(s):
    return pd.Timestamp(s)


# Reports whose positions are Monday's, because Tuesday (or the day) was a holiday.
MONDAY_DATA = [
    "2012-12-24",
    "2012-12-31",
    "2017-07-03",
    "2018-12-24",
    "2018-12-31",
    "2020-12-21",
    "2023-07-03",
]

# "Updated <date>" printed on the CFTC archive page of the report (Minneapolis legacy futures-only page), as read.
PAGE_DATE = """
2010-02-02 2010-02-05
2010-02-09 2010-02-07
2010-11-09 2010-11-15
2010-11-23 2010-11-29
2010-12-21 2010-12-27
2010-12-28 2011-01-03
2011-01-25 2011-01-28
2011-02-08 2011-02-11
2011-03-01 2011-03-04
2011-10-11 2011-10-14
2011-11-08 2011-11-14
2011-11-22 2011-11-28
2012-02-07 2012-02-10
2012-07-03 2012-07-03
2012-07-10 2012-07-13
2012-10-09 2012-10-12
2012-10-23 2012-10-26
2012-10-30 2012-11-02
2012-11-20 2012-11-26
2012-11-27 2012-12-05
2012-12-24 2012-12-28
2012-12-31 2013-01-04
2013-05-21 2013-05-24
2013-07-02 2013-07-08
2013-10-01 2013-10-25
2013-10-08 2013-10-28
2013-10-15 2013-10-30
2013-10-22 2013-11-01
2013-10-29 2013-11-06
2013-11-05 2013-11-08
2013-11-26 2013-12-02
2013-12-17 2013-12-20
2013-12-24 2013-12-30
2013-12-31 2014-01-06
2014-06-03 2014-06-06
2014-06-10 2014-06-13
2014-07-01 2014-07-04
2014-11-18 2014-11-21
2014-11-25 2014-11-29
2014-12-16 2014-12-19
2014-12-23 2014-12-30
2014-12-30 2015-01-02
2015-03-24 2015-03-27
2015-06-30 2015-07-06
2015-08-18 2015-08-21
2015-11-10 2015-11-13
2015-11-24 2015-11-30
2015-12-22 2015-12-25
2015-12-29 2016-01-01
2016-01-19 2016-01-22
2016-03-15 2016-03-18
2016-05-31 2016-06-03
2016-07-12 2016-07-15
2016-08-02 2016-08-05
2016-11-01 2016-11-04
2016-11-08 2016-11-11
2016-11-22 2016-11-25
2017-07-03 2017-07-07
2017-11-07 2017-11-10
2017-11-21 2017-11-24
2017-12-12 2017-12-15
2018-01-30 2018-02-02
2018-04-03 2018-04-06
2018-07-03 2018-07-06
2018-11-20 2018-11-23
2018-12-04 2018-12-10
2018-12-18 2018-12-20
2018-12-24 2019-02-01
2018-12-31 2019-02-05
2019-01-08 2019-02-08
2019-01-15 2019-02-12
2019-01-22 2019-02-15
2019-01-29 2019-02-19
2019-02-05 2019-02-22
2019-02-12 2019-02-26
2019-02-19 2019-03-01
2019-02-26 2019-03-05
2019-03-05 2019-03-08
2019-04-02 2019-04-05
2019-07-02 2019-07-08
2019-10-01 2019-10-04
2019-11-12 2019-11-15
2019-11-19 2019-11-22
2019-11-26 2019-12-02
2019-12-24 2019-12-30
2019-12-31 2020-01-06
2020-06-30 2020-07-06
2020-10-27 2020-10-30
2020-11-10 2020-11-16
2020-11-24 2020-11-30
2020-12-21 2020-12-28
2020-12-29 2021-01-04
2021-06-15 2021-06-21
2021-11-09 2021-11-15
2021-11-23 2021-11-29
2021-12-21 2021-12-27
2021-12-28 2022-01-03
2022-03-22 2022-03-25
2022-05-03 2022-05-06
2022-08-09 2022-08-12
2022-11-08 2022-11-14
2022-11-22 2022-11-28
2022-12-06 2022-12-09
2023-01-03 2023-01-06
2023-01-24 2023-01-27
2023-01-31 2023-02-24
2023-02-07 2023-03-03
2023-02-14 2023-03-08
2023-02-21 2023-03-10
2023-02-28 2023-03-14
2023-03-07 2023-03-16
2023-03-14 2023-03-21
2023-03-21 2023-03-24
2023-07-03 2023-07-07
2023-11-07 2023-11-13
2023-11-21 2023-11-27
2024-06-18 2024-06-24
2024-07-02 2024-07-08
2024-07-16 2024-07-19
2024-09-10 2024-09-13
2024-11-26 2024-12-02
2024-12-24 2024-12-30
2024-12-31 2025-01-06
2025-01-07 2025-01-13
2025-06-17 2025-06-20
2025-07-01 2025-07-07
2025-08-26 2025-08-29
2025-09-23 2025-09-26
2025-09-30 2025-11-19
"""
# 2013-01/2019-03 naming: two reports are filed under another date; the URL below is the page really read.
PAGE_URL_OVERRIDE = {
    "2013-12-31": ARCH.format(y=2014, f="123113"),
    "2019-12-24": ARCH.format(y=2019, f="123019"),
    "2014-11-25": ARCH.format(y=2014, f="112914"),
}

# Holiday weeks where the CFTC page date is NOT the day the report came out: a second source gives the Monday.
# positions_date: (published, second source, kind of source)
OVERRIDE = {
    "2012-07-03": ("2012-07-09", "https://investmacro.com/fx/?p=29478", "news page"),
    "2014-11-25": (
        "2014-12-01",
        "https://www.investing.com/analysis/us-dollar-keeps-climbing-in-large-speculator-trading:-cot-data-234305",
        "news page",
    ),
    "2014-12-30": (
        "2015-01-05",
        MV + "news/cftc-commitments-of-traders-reports-update-49-201515/",
        "CFTC notice reprinted",
    ),
    "2015-11-10": ("2015-11-16", "https://seeitmarket.com/?p=38417", "news page"),
    "2015-12-22": (
        "2015-12-28",
        "https://www.forexlive.com/news/!/cftc-commitments-of-traders-report-dec-28-20151228",
        "news page",
    ),
    "2015-12-29": (
        "2016-01-04",
        MV + "news/cftc-commitments-of-traders-reports-update-49-20151231",
        "CFTC notice reprinted",
    ),
    "2016-11-08": (
        "2016-11-14",
        "https://www.forexlive.com/news/!/cftc-commitments-of-traders-20161114/",
        "news page",
    ),
    "2016-11-22": (
        "2016-11-28",
        "https://econotimes.com/Latest-Commitment-of-Traders-positions-FX-as-of-November-22nd-2016-422999",
        "news page",
    ),
    "2017-11-07": (
        "2017-11-13",
        "https://www.fxstreet.com/news/speculators-net-short-bets-on-dollar-at-near-4-month-low-cftc-201711140147",
        "news page",
    ),
    "2017-11-21": (
        "2017-11-27",
        "https://www.forexlive.com/news/!/cftc-commitments-of-traders-00-20171127",
        "news page",
    ),
    "2018-07-03": (
        "2018-07-09",
        "https://investinglive.com/!/cftc-commitments-of-traders-july-9-20180709",
        "news page",
    ),
    "2018-11-20": (
        "2018-11-26",
        "https://investinglive.com/news/!/cftc-commitments-of-traders-nov-26-2018-20181126/",
        "news page",
    ),
    "2025-06-17": (
        "2025-06-23",
        MV
        + "media-and-resources/news/cftc-commitments-of-traders-reports-update-2025623",
        "CFTC notice reprinted",
    ),
}

# Announced exceptions typed from CFTC pages: positions_date: (published, hour, what it is, page, cause)
ANNOUNCED = {
    "2014-07-01": (
        "2014-07-04",
        "15:30",
        "announced: released early, on the holiday, by mistake",
        ANN,
        "early",
    ),
    "2014-12-23": (
        "2014-12-30",
        "15:30",
        "announced: holidays 25-26 December",
        ANN,
        "holiday",
    ),
    "2015-06-30": (
        "2015-07-06",
        "15:30",
        "announced: holiday 3 July (an incomplete file appeared 3 July)",
        ANN,
        "holiday",
    ),
    "2018-12-18": (
        "2018-12-21",
        "15:30",
        "announced: last report before the shutdown, 21 December",
        ANN,
        "normal",
    ),
    "2018-12-24": (
        "2019-02-01",
        "not stated",
        "announced: first catch-up report after the shutdown",
        PR2019,
        "shutdown 2018-19",
    ),
    "2020-12-21": (
        "2020-12-28",
        "15:30",
        "announced: extra holiday 24 December",
        ANN,
        "holiday",
    ),
    "2021-06-15": (
        "2021-06-21",
        "15:30",
        "announced: new holiday Friday 18 June",
        ANN,
        "holiday",
    ),
    "2025-01-07": (
        "2025-01-13",
        "15:30",
        "announced: day of mourning 9 January",
        ANN,
        "day of mourning",
    ),
    "2025-09-30": (
        "2025-11-19",
        "15:30",
        "announced: first catch-up report after the shutdown",
        PR2025,
        "shutdown 2025",
    ),
}
# Delayed reports: day taken from the CFTC archive page date; the announcement covers the period.
DELAYED = {
    **{
        d: (PR2013, "shutdown 2013")
        for d in ["2013-10-01", "2013-10-08", "2013-10-15", "2013-10-22", "2013-10-29"]
    },
    **{
        d: (PR2019, "shutdown 2018-19")
        for d in [
            "2018-12-31",
            "2019-01-08",
            "2019-01-15",
            "2019-01-22",
            "2019-01-29",
            "2019-02-05",
            "2019-02-12",
            "2019-02-19",
            "2019-02-26",
        ]
    },
    **{
        d: (ANN, "broker outage 2023")
        for d in [
            "2023-01-31",
            "2023-02-07",
            "2023-02-14",
            "2023-02-21",
            "2023-02-28",
            "2023-03-07",
            "2023-03-14",
        ]
    },
}
# Day of mourning 5 December 2018 (Wednesday): not in the holiday calendar.
EXTRA_CLOSED = {"2018-12-04": "day of mourning"}
NOT_CONFIRMED = {
    "2010-02-09": "page date 2010-02-07 is before the positions day; no other page found (snow week in Washington)"
}
REVISED = {
    "2012-11-27": "re-issued 2012-12-05 (late account transfers); page date shows the re-issue"
}


def positions_dates():
    tue = pd.date_range("2010-01-05", "2025-09-30", freq="W-TUE")
    monday = {ts(d) + pd.Timedelta(days=1): ts(d) for d in MONDAY_DATA}
    return [monday.get(t, t) for t in tue]


def main():
    dates = positions_dates()
    files = glob.glob(LAKE + "/**/*.parquet", recursive=True)
    lake = pd.concat([pd.read_parquet(f, columns=["report_date"]) for f in files])[
        "report_date"
    ]
    lake = pd.to_datetime(lake)
    lake = set(lake[(lake >= "2010-01-01") & (lake <= "2025-09-30")])
    assert lake == set(
        dates
    ), f"positions dates differ from the table: {sorted(lake ^ set(dates))}"

    hol = set(USFederalHolidayCalendar().holidays("2009-12-01", "2025-12-31"))
    page = dict(line.split() for line in PAGE_DATE.strip().splitlines())
    assert set(page) <= {str(d.date()) for d in dates}

    rows = []
    for d in dates:
        key = str(d.date())
        mon = d - pd.Timedelta(days=d.weekday())
        friday, next_monday = mon + pd.Timedelta(days=4), mon + pd.Timedelta(days=7)
        closed = [k for k in (2, 3, 4) if mon + pd.Timedelta(days=k) in hol]
        holiday_week = bool(closed) or key in EXTRA_CLOSED
        if holiday_week:
            rule = next_monday
            while rule in hol:
                rule += pd.Timedelta(days=1)
        else:
            rule = friday
        stamp = page.get(key, "")
        url = (
            PAGE_URL_OVERRIDE.get(key, ARCH.format(y=d.year, f=d.strftime("%m%d%y")))
            if stamp
            else SCHED
        )
        second, note = "", REVISED.get(key, "")
        cause = EXTRA_CLOSED.get(key, "holiday" if holiday_week else "normal")
        hour, published, source = "15:30", rule, url

        if key in NOT_CONFIRMED:
            published, hour, basis, cause, note = (
                None,
                "",
                "day not given",
                "not confirmed",
                NOT_CONFIRMED[key],
            )
        elif key in ANNOUNCED:
            p, hour, basis, source, cause = ANNOUNCED[key]
            published = ts(p)
        elif key in DELAYED:
            second, cause = DELAYED[key]
            assert stamp, key
            published, hour, basis = (
                ts(stamp),
                "not stated",
                "CFTC archive page date (delayed period announced)",
            )
        elif key in OVERRIDE:
            p, second, kind = OVERRIDE[key]
            published = ts(p)
            assert published == rule, (key, p, rule)
            basis = (
                f"holiday rule; CFTC page gives no true day; {kind} gives the Monday"
            )
            source = url
        elif key in REVISED:
            basis = "rule; page date is a later re-issue"
        elif stamp:
            assert ts(stamp) == rule, (
                "page date and rule disagree, not handled",
                key,
                stamp,
                str(rule.date()),
            )
            basis = (
                "holiday rule, same day on CFTC page"
                if holiday_week
                else "normal rule, same day on CFTC page"
            )
        else:
            basis = (
                "holiday rule, no page read"
                if holiday_week
                else "normal rule, no page read"
            )

        public = "yes" if published is not None and published < next_monday else "no"
        second_date = ""
        if key in NOT_CONFIRMED:
            public = "unknown"
        if key in OVERRIDE:
            second_date = str(published.date())
        if (
            key in OVERRIDE
            or key in NOT_CONFIRMED
            or basis == "holiday rule, no page read"
        ):
            published, hour = "not usable", ""
            if basis == "holiday rule, no page read":
                public = "no"  # CFTC: a federal holiday delays the release by one or two days
        else:
            published = str(published.date())
        rows.append(
            {
                "positions_date": key,
                "published_date": published,
                "published_hour_ny": hour,
                "rule_or_announcement": basis,
                "source_page": source,
                "public_before_monday": public,
                "cause": cause,
                "cftc_page_date": stamp,
                "second_source": second,
                "second_source_date": second_date,
                "note": note,
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(HERE / "release_dates.csv", index=False)

    out["year"] = out.positions_date.str[:4]
    late = out[out.public_before_monday != "yes"]
    table = late.pivot_table(
        index="year",
        columns="cause",
        values="positions_date",
        aggfunc="count",
        fill_value=0,
    )
    table["not_public"] = table.sum(axis=1)
    table["reports"] = out.groupby("year").size()
    table.loc["all"] = table.sum()
    print(table.astype(int).to_string())
    print(
        "\nrule_or_announcement:\n"
        + out.rule_or_announcement.value_counts().to_string()
    )
    for label, m in [
        ("day not usable", out.published_date == "not usable"),
        (
            "holiday, no page read",
            out.rule_or_announcement == "holiday rule, no page read",
        ),
        ("public unknown", out.public_before_monday == "unknown"),
    ]:
        print(f"{label}: {int(m.sum())}", list(out[m].positions_date))
    full = out.year <= "2021"
    print(
        "2010-2021 day not usable:",
        int(((out.published_date == "not usable") & full).sum()),
    )
    read = out[out.cftc_page_date != ""]
    print("\nreports", len(out), "| archive pages typed in", len(read))
    print(
        "holiday weeks",
        int(out.rule_or_announcement.str.startswith("holiday rule").sum()),
    )
    print(
        "public on the holiday-week Friday:",
        list(out[out.cause == "early"].positions_date),
    )
    print(
        "weeks 2010-01..2021-12 not public:",
        int((late.year <= "2021").sum()),
        "of",
        int((out.year <= "2021").sum()),
    )


if __name__ == "__main__":
    main()
