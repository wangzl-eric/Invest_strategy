"""Import of Client Portal Flex downloads: validation, ordering, dry run.

All XML here is synthetic (fake account, invented numbers) — the repo is public.
The DB import itself is covered by test_flex_activity_sections.py; here it is stubbed.
"""
import importlib.util
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "import_flex_statements.py"
_spec = importlib.util.spec_from_file_location("import_flex_statements", _SCRIPT)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)


def _statement(from_date: str, to_date: str) -> str:
    return f"""<FlexQueryResponse queryName="Synthetic" type="AF">
<FlexStatements count="1">
<FlexStatement accountId="U0000000" fromDate="{from_date}" toDate="{to_date}" period="Custom" whenGenerated="20261018;090000">
<EquitySummaryInBase>
<EquitySummaryByReportDateInBase accountId="U0000000" currency="HKD" reportDate="{from_date}" cash="100" stock="900" total="1000" />
<EquitySummaryByReportDateInBase accountId="U0000000" currency="HKD" reportDate="{to_date}" cash="100" stock="910" total="1010" />
</EquitySummaryInBase>
</FlexStatement>
</FlexStatements>
</FlexQueryResponse>
"""


@pytest.fixture
def imported(monkeypatch):
    """Stub the DB import; record the order statements are imported in."""
    import core.database
    import core.flex_importer

    calls = []

    def fake_import(result):
        calls.append(result.from_date.strftime("%Y%m%d"))
        return {"trades_imported": 0, "pnl_records_imported": 2, "account_id": "x"}

    monkeypatch.setattr(core.flex_importer, "import_flex_query_result", fake_import)
    monkeypatch.setattr(core.database, "init_db", lambda: None)
    return calls


def test_imports_oldest_statement_first(tmp_path, imported, capsys):
    newer = tmp_path / "newer.xml"
    older = tmp_path / "older.xml"
    newer.write_text(_statement("20251017", "20261016"))
    older.write_text(_statement("20250101", "20251016"))

    assert tool.run([newer, older]) == 0
    assert imported == ["20250101", "20251017"]
    out = capsys.readouterr().out
    assert "older.xml: 2025-01-01 .. 2025-10-16" in out
    assert "U0000000" not in out  # account id never printed


def test_dry_run_reports_counts_without_importing(tmp_path, imported, capsys):
    path = tmp_path / "s.xml"
    path.write_text(_statement("20250101", "20251016"))

    assert tool.run([path], dry_run=True) == 0
    assert imported == []
    assert '"nav_days": 2' in capsys.readouterr().out


@pytest.mark.parametrize(
    "content",
    [
        '"ClientAccountID","TradeDate"\n"U0000000","20250102"\n',  # CSV download
        "<FlexStatementResponse><Status>Fail</Status><ErrorCode>1001</ErrorCode>"
        "<ErrorMessage>x</ErrorMessage></FlexStatementResponse>",
        "",
    ],
)
def test_rejects_non_statements_before_any_import(tmp_path, imported, content):
    good = tmp_path / "good.xml"
    good.write_text(_statement("20250101", "20251016"))
    bad = tmp_path / "bad.xml"
    bad.write_text(content)

    assert tool.run([good, bad]) == 2
    assert imported == []  # nothing imported when any file is invalid


def test_error_response_wrapped_in_query_response_is_rejected(tmp_path, imported):
    bad = tmp_path / "err.xml"
    bad.write_text(
        "<FlexQueryResponse><Status>Fail</Status><ErrorCode>1019</ErrorCode></FlexQueryResponse>"
    )
    assert tool.run([bad]) == 2
    assert imported == []


def test_missing_file(tmp_path, imported):
    assert tool.run([tmp_path / "nope.xml"]) == 2
