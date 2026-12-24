"""French's country file and the G-10 dollar index checks (G297): reader, ingest, verifier.

Every file here is made up from random numbers; no file was downloaded. The layout is the one the connector
states as ASSUMED: one text file per country in the zip, header lines naming currency, weighting and data
requirement, a column line starting with ``Mkt``, rows ``YYYYMM value ...`` in percent.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import verify_ken_french_countries as ver
from alpha_research.quant_data.connectors import ken_french_countries as kfc
from alpha_research.quant_data.pipelines import ingest_ken_french_countries as ing
from alpha_research.quant_data.pipelines.ingest_fred import FRED_ID
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.verify_kit import FAIL, PASS, SKIP, WARN

FILES = {"AUS": "Austrlia.Dat", "CAN": "Canada.Dat", "DEU": "Germany.Dat"}
FILES |= {"FRA": "France.Dat", "GBR": "UK.Dat"}
MONTHS = pd.period_range("1977-01", "1997-12", freq="M")
BOOK = "All 4 Data Items Not Required"
FOUR = "All 4 Data Items Required"


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def _section(title: str, values, months=MONTHS) -> list[str]:
    lines = [
        "",
        f"  {title}",
        "           Mkt     B/M     B/M",
        "          High     Low",
    ]
    for month, v in zip(months, values):
        lines.append(f"{month.year}{month.month:02d} {v:7.2f}{1.11:7.2f}{2.22:7.2f}")
    return lines


def _country(seed: int, *, missing: tuple = (), dividends: str = " with dividends"):
    rng = np.random.default_rng(seed)
    local = rng.normal(1.0, 5.0, len(MONTHS)).round(2)
    for month in missing:
        local[MONTHS.get_loc(pd.Period(month, "M"))] = -99.99
    lines = ["Made up for a test", ""]
    for currency, values in (("Dollar", local + 0.5), ("Local", local)):
        for requirement, shift in ((FOUR, 0.25), (BOOK, 0.0)):
            title = f"Value-Weight {currency} Returns{dividends}: {requirement}"
            shifted = np.where(values == -99.99, values, values + shift)
            lines += _section(title, shifted)
    lines += ["", " Annual", "1979  1.00  2.00  3.00"]
    return "\r\n".join(lines) + "\r\n", local


def _zip(folder: Path, texts: dict[str, str], name="F-F_International_Countries.zip"):
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(folder / name, "w") as z:
        for code, text in texts.items():
            z.writestr(FILES.get(code, code), text)
    return folder


def _texts(**kwargs) -> dict[str, str]:
    return {code: _country(i, **kwargs)[0] for i, code in enumerate(FILES)}


def test_reader_takes_the_local_book_to_market_section():
    text, local = _country(3, missing=("1978-02",))
    series, said = kfc.market_returns(text, "AUS")
    assert series.index[0] == pd.Timestamp("1977-01-31") and len(series) == len(MONTHS)
    want = np.where(local == -99.99, np.nan, local / 100)
    np.testing.assert_allclose(series.to_numpy(), want)
    assert (said["missing"], said["dividends"]) == (1, "stated")


def test_reader_reads_touching_cells_and_999():
    lines = ["Value-Weighted Local Returns: firms with B/M data", " Mkt  High"]
    lines += ["197901  -12.34-99.99", "197902  -999   1.00"]
    series, said = kfc.market_returns("\n".join(lines), "x")
    assert series.iloc[0] == pytest.approx(-0.1234) and np.isnan(series.iloc[1])
    assert said["dividends"] == "not stated"


@pytest.mark.parametrize(
    "change,message",
    [
        (("Local Returns", "Returns"), "no monthly section says local currency"),
        (("Local Returns", "Local and Dollar Returns"), "says local currency"),
        (("Value-Weight", "Equal-Weight"), "need exactly one"),
        (("Not Required", "Required"), "need exactly one"),
        (("with dividends", "without dividends"), "without dividends"),
        (("Mkt ", "Firms Mkt "), "need exactly one"),
    ],
)
def test_reader_refuses_and_quotes_no_value(change, message):
    text, _ = _country(1)
    with pytest.raises(ValueError, match=message) as err:
        kfc.market_returns(text.replace(*change), "AUS")
    assert not any(ch in str(err.value) for ch in ("1.11", "2.22"))


def test_a_broken_cell_is_named_by_line_only():
    text = "Value-Weight Local Returns: Not Required\n Mkt\n197901 7.77x 1.00"
    with pytest.raises(ValueError, match="line 3") as err:
        kfc.market_returns(text, "x")
    assert "7.77" not in str(err.value) and err.value.__cause__ is None


def test_zip_without_a_country_or_without_dividends_is_refused(tmp_path):
    texts = _texts()
    del texts["CAN"]
    with pytest.raises(ValueError, match="no file for \\['CAN'\\]"):
        kfc.parse_folder(_zip(tmp_path / "a", texts))
    other = _zip(tmp_path / "b", _texts(), "F-F_International_Countries_Wout_Div.zip")
    with pytest.raises(ValueError, match="with dividends"):
        kfc.parse_folder(other)


def test_headers_listing_shows_no_value(tmp_path):
    out = "\n".join(ing.header_lines(_zip(tmp_path, _texts())))
    assert "Value-Weight Local Returns" in out and "197701..199712" in out
    assert "1.11" not in out and "2.22" not in out


def _fred(settings, sid: str, obs: pd.Series) -> None:
    folder = (
        Path(settings.data_lake_root) / "clean" / FRED_ID.slug() / f"series_id={sid}"
    )
    folder.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"date": obs.index, "value": obs.to_numpy()}).to_parquet(
        folder / "part-000.parquet", index=False
    )


def _dollar(settings, *, drop_week: bool = False, shift_month: bool = False) -> None:
    weeks = pd.date_range("1971-01-13", "1999-01-06", freq="W-WED")
    weekly = pd.Series(100 + 10 * np.sin(np.arange(len(weeks)) / 200), index=weeks)
    monthly = weekly.resample("MS").mean().loc[:"1998-12-01"]
    if shift_month:
        monthly.loc["1985-03-01"] *= 1.02
    if drop_week:
        weekly = weekly.drop(pd.Timestamp("1980-06-04"))
    _fred(settings, "TWEX", weekly)
    _fred(settings, "TWEXMTHY", monthly)


def _ingest(settings, tmp_path, **kwargs) -> None:
    ing.ingest_ken_french_countries(
        _zip(tmp_path / "inbox", _texts(**kwargs)), settings=settings, stamp="s1"
    )


def test_ingest_and_verify_pass(settings, tmp_path):
    _ingest(settings, tmp_path)
    _dollar(settings)
    wide = ing.load_countries(settings=settings)
    assert list(wide.columns) == sorted(FILES) and len(wide) == len(MONTHS)
    checks = ver.verify(settings, today="2026-12-24")
    assert checks.status == PASS, [c.line() for c in checks.items]
    # counts, yes / no and header words only: nothing with a decimal point
    details = json.dumps([c.detail for c in checks.items])
    assert not any(isinstance(v, float) for v in _leaves(json.loads(details)))


def _leaves(node):
    if isinstance(node, dict):
        for value in node.values():
            yield from _leaves(value)
    elif isinstance(node, list):
        for value in node:
            yield from _leaves(value)
    else:
        yield node


def test_verify_fails_on_a_gap_a_missing_week_and_a_far_month(settings, tmp_path):
    _ingest(settings, tmp_path, missing=("1981-05",), dividends="")
    _dollar(settings, drop_week=True, shift_month=True)
    checks = ver.verify(settings, today="2026-12-24")
    gap = checks.get("five_countries_complete_from_1979_01")
    assert gap.status == FAIL and gap.detail["AUS"]["missing_months"] == 1
    assert checks.get("header_dividends").status == WARN
    assert checks.get("twex_dates").detail["missing_weeks"] == 1
    far = checks.get("twex_months_match_twexmthy")
    assert far.status == FAIL and far.detail["months_beyond_1pct"] == 1
    assert checks.status == FAIL


def test_a_gap_before_1979_passes_and_missing_fred_series_are_skipped(
    settings, tmp_path
):
    _ingest(settings, tmp_path, missing=("1977-03",))
    checks = ver.verify(settings, today="2026-12-24")
    assert checks.get("five_countries_complete_from_1979_01").status == PASS
    assert checks.get("twex_months_match_twexmthy").status == SKIP
    assert checks.status == WARN
