"""The saved numbers of one formal review, committed beside its ``report.md`` (G287, 2026-12-24).

A review writes its gates, costs and daily returns under ``data/backtest_runs/<run>/``, which is not in git. Its page needs
them, and the check that a page is up to date runs where there is no ``data/``. So :func:`collect` copies what the page
shows into two small files in ``alpha_research/research/pool/<strategy>/runs/<run>/``:

* ``review_page.json``: the gates, the kill lines, the cost, parameter and sub-period tables, the data check, as the run
  recorded them;
* ``review_page_daily.csv.gz``: the daily returns of the book, of the mix it was compared with, and of cash.

The daily returns come from :meth:`curves.Reader.review_run`, the function that draws the card's cover, and :func:`cover`
turns the two files back into the same :class:`curves.Cover`. So the card and the page cannot show two different curves.
Nothing is run again and no number is computed anew.

A review that reads exchange data (a futures input) gets neither file: such numbers are not written into the repo.
"""

from __future__ import annotations

import gzip
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

import yaml

NUMBERS, DAILY = "review_page.json", "review_page_daily.csv.gz"
MODELS = "alpha_research/research/lineage/models.yaml"
#: the folder of one recorded review, as a repo path
RUN = re.compile(
    r"^alpha_research/research/pool/(?P<strategy>[^/]+)/runs/(?P<run>[^/]+)(?:/|$)"
)
#: where a review's price or macro series may come from; any other source counts as exchange data
OPEN_SOURCES = {"", "none", "yfinance", "fred", "stooq", "treasury"}
_KEPT = (
    "sharpe_ratio",
    "annualized_return",
    "volatility",
    "max_drawdown",
    "annual_turnover",
    "cost_bps",
    "vectorized_sharpe_ratio",
)


def registry(root: Path) -> List[dict]:
    """The entries of the lineage registry of this tree, [] when it cannot be read."""
    file = root / MODELS
    listed = yaml.safe_load(file.read_text(encoding="utf-8")) if file.is_file() else []
    return [m for m in listed or [] if isinstance(m, dict)]


def named_runs(models: Sequence[Mapping]) -> Dict[str, dict]:
    """run id -> its entry of the lineage registry."""
    return {str(m["run"]): dict(m) for m in models if m.get("run")}


def snapshot(folder: Path) -> dict:
    """The strategy file as the run saw it."""
    file = folder / "manifest_snapshot.yaml"
    data = yaml.safe_load(file.read_text(encoding="utf-8")) if file.is_file() else {}
    return data if isinstance(data, dict) else {}


def reads_exchange_data(folder: Path, root: Path) -> bool:
    """True when the review reads exchange data: a declared input from another source than the open ones, or a signal of
    its gate or its signal book that does. No strategy file counts as exchange data: then nothing is known.
    """
    from alpha_research.research_pack.home import zh_front

    made = snapshot(folder)
    if not made:
        return True
    for need in made.get("data_requirements") or []:
        source = str(need.get("source") or "") if isinstance(need, dict) else "?"
        if source.lower() not in OPEN_SOURCES:
            return True
    used = set(re.findall(r"signal: *['\"]?(\w+)", yaml.safe_dump(made.get("params"))))
    signals = root / "alpha_research/research/signals"
    for file in signals.glob("*/signal.yaml"):
        spec = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
        if spec.get("signal_fn") in used and zh_front._closed(spec.get("inputs")):
            return True
    return False


def _json(file: Path) -> dict:
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}


def collect(folder: Path, root: Path, data: Optional[Path] = None) -> str:
    """Write the two files for one review from its saved run. Returns '' when they were written, else why not; files that
    are there already are then left as they are."""
    from alpha_research.research_pack.home import curves
    from core.paths import shared_path

    m = RUN.match(folder.relative_to(root).as_posix())
    if not m:
        return "not the folder of a formal review"
    if reads_exchange_data(folder, root):
        return "it reads exchange data: its page holds words only"
    data = data or shared_path("data")
    saved = data / "backtest_runs" / m["run"]
    gates, review = _json(saved / "gates.json"), _json(saved / "review.json")
    if not gates.get("gates") or not review.get("run"):
        return f"no saved run {m['run']} on this computer"
    at = datetime.fromisoformat(str(review["run"]["created_at"]))
    at = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
    c = curves.Reader(data).review_run(
        {"run": m["run"], "at": _here(at), "verdict": gates.get("verdict", "")}, ""
    )
    battery, tests = _json(saved / "stats_battery.json"), _json(
        saved / "sensitivity.json"
    )
    metrics, mix = _json(saved / "metrics.json"), _json(
        saved / "benchmark_portfolio.json"
    )
    checks = _json(saved / "qc_report.json").get("findings") or []
    said = {
        "run": m["run"],
        "strategy": m["strategy"],
        "cards": [str(i) for i in snapshot(folder).get("idea_ids") or []],
        "reviewed": c.date,
        "verdict": gates.get("verdict", ""),
        "gate_verdict": gates.get("gate_verdict", ""),
        "forced_reasons": gates.get("forced_reasons") or [],
        "failed_checks": [f for f in checks if f.get("severity") == "fail"],
        "gates": gates["gates"],
        "kills": gates.get("kills") or {},
        "metrics": {k: metrics[k] for k in _KEPT if k in metrics},
        "cost": tests.get("cost") or [],
        "params": tests.get("params") or [],
        "battery": {
            k: battery.get(k)
            for k in (
                "n_trials_declared",
                "n_days",
                "sharpe_ci_95",
                "walkforward_segments",
                "walkforward_positive_segments",
                "walkforward_oos_sharpe_mean",
            )
        },
        "worst_months": _worst_months(mix),
        "drawdown_rule_days": _json(saved / "allocator.json").get("tier_days") or {},
        "mean_weights": _mean_weights(saved, checks),
        "cover": {
            k: getattr(c, k)
            for k in (
                "problem",
                "note",
                "told",
                "traded_from",
                "bench_zh",
                "bench_model",
            )
        },
    }
    if c.daily is not None:
        _write_daily(folder / DAILY, c)
    text = json.dumps(said, ensure_ascii=False, indent=1, sort_keys=False)
    (folder / NUMBERS).write_text(text + "\n", encoding="utf-8")
    return ""


def _here(at: datetime) -> datetime:
    """The run's time as the ledger's readers give it (``records._at``), so that page and card name one day."""
    from alpha_research.research_pack.home.gitsrc import SGT

    return at.astimezone(SGT)


def _mean_weights(saved: Path, checks: Sequence[Mapping]) -> Dict[str, float]:
    """The average target weight of each instrument whose prices failed the data check: how much the fault can matter."""
    import pandas as pd

    file = saved / "weights.parquet"
    names = {str(f.get("ticker")) for f in checks if f.get("severity") == "fail"}
    if not names or not file.is_file():
        return {}
    held = pd.read_parquet(file)
    return {t: round(float(held[t].mean()), 6) for t in sorted(names & {*held})}


def _worst_months(mix: dict) -> dict:
    """What the book and the mix, brought to the book's volatility, lost on average in the mix's worst months."""
    streams = mix.get("streams") or {}
    book, matched = streams.get("book") or {}, streams.get("mix_vol_matched_ex_post")
    if not matched or book.get("crisis_month_mean") is None:
        return {}
    return {
        "n": mix.get("n_crisis_months"),
        "book": book["crisis_month_mean"],
        "mix": matched.get("crisis_month_mean"),
    }


def _write_daily(file: Path, c) -> None:
    import pandas as pd

    cols = {"book": c.daily}
    if c.bench_daily is not None:
        cols["mix"] = c.bench_daily
    if c.cash is not None:
        cols["cash"] = c.cash.reindex(c.daily.index)
    text = pd.DataFrame(cols).to_csv(
        index_label="date", float_format="%.12g", date_format="%Y-%m-%d"
    )
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as z:
        z.write(text.encode())
    file.write_bytes(buf.getvalue())


def load(folder: Path) -> dict:
    """What :func:`collect` wrote, {} when it wrote nothing."""
    return _json(folder / NUMBERS)


def cover(folder: Path, root: Path):
    """The :class:`curves.Cover` of the review, from the committed files and today's names in the lineage registry."""
    import pandas as pd

    from alpha_research.research_pack.home import curves

    said = load(folder)
    c = curves.Cover(
        card="",
        run=said["run"],
        kind="review",
        table="experiment_ledger",
        date=said["reviewed"],
        verdict=said["verdict"],
        sharpe=said["metrics"].get("sharpe_ratio"),
        max_dd=said["metrics"].get("max_drawdown"),
        sharpe_basis="评审记录的夏普",
        **said["cover"],
    )
    file = folder / DAILY
    if not file.is_file():
        return c
    d = pd.read_csv(file, index_col=0, parse_dates=True)
    c.daily = d["book"]
    c.bench_daily = d.get("mix")
    c.cash = d.get("cash")
    c.span = (f"{d.index[0]:%Y-%m-%d}", f"{d.index[-1]:%Y-%m-%d}")
    c.curve = curves._growth(c.daily)
    if c.bench_daily is not None:
        c.bench = curves._growth(c.bench_daily)
    if c.cash is not None:
        curves._same_volatility(c)
    models = registry(root)
    by_id = {str(m.get("id")): m for m in models}
    c.model = str(named_runs(models).get(c.run, {}).get("id", ""))
    book, mix = by_id.get(c.model), by_id.get(c.bench_model)
    if book:
        c.model_name, c.model_short = str(book["name"]), curves.short_model(book)
    if mix:
        c.bench_name, c.bench_short = str(mix["name"]), curves.short_model(mix)
    return c


def other_runs(folder: Path) -> List[Tuple[str, dict]]:
    """The other recorded reviews of the same strategy: (run id, how its settings differ from this one's)."""
    mine, out = snapshot(folder).get("params") or {}, []
    for near in sorted(p for p in folder.parent.iterdir() if p.is_dir()):
        if near == folder or not (near / "report.md").is_file():
            continue
        theirs = snapshot(near).get("params") or {}
        differs = {k: v for k, v in theirs.items() if v != mine.get(k)}
        out.append((near.name, differs))
    return out
