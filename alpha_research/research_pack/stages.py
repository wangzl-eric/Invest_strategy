"""Saved stages of one research run: the receipts the notebook and report are built on.

Layout, inside the run directory (``data/signal_runs/<signal_id>/<spec_hash>/``)::

    stages/manifest.json            # every entry + the run fingerprint
    stages/01_data/<kind.field>.parquet
    stages/02_features/<name>.parquet
    stages/03_scores/scores.parquet
    stages/04_eval/<name>.parquet | battery.json
    stages/05_portfolio/<name>.parquet
    stages/05b_native/<name>.parquet | native.json   # replay on the native engine
    stages/06_verdict/verdict.json

Each entry records its content hash (pandas row hashes for frames, canonical JSON for
dicts), so a replay can prove it reproduced the recorded run. The **fingerprint** ties a
run together: spec hash, research clock, code commit, a digest of the input data and a
digest of every stage. The notebook and the report both carry it; ``research_pack check``
compares them.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from core.paths import repo_root

STAGES = (
    "01_data",
    "02_features",
    "03_scores",
    "04_eval",
    "05_portfolio",
    "05b_native",  # integer-share replay on the native event-driven engine
    "06_verdict",
)
MANIFEST = "manifest.json"


class StageMismatch(AssertionError):
    """A replayed value differs from the saved stage."""


#: ``raise`` (default) or ``show``: what :meth:`StageStore.check` does when a replayed value differs (G255).
ON_MISMATCH_ENV = "RESEARCH_PACK_ON_MISMATCH"


def on_mismatch() -> str:
    """``show`` in the owner's reading clone (or when the variable says ``show``), ``raise`` everywhere else.

    The variable wins when it is set and not empty; any value other than ``show`` means ``raise``. Without it, the
    checkout this code runs from is the reading clone (the same path ``home.readclone`` serves) or it is not. Whether
    the code runs inside IPython says nothing: the strict replay in ``research_pack build`` runs there too.
    """
    given = os.environ.get(ON_MISMATCH_ENV, "").strip()
    if given:
        return "show" if given == "show" else "raise"
    from alpha_research.research_pack.home import (  # stdlib only; imported late, no cycle
        readclone,
    )

    try:
        return (
            "show"
            if repo_root().resolve() == readclone.clone_path().resolve()
            else "raise"
        )
    except OSError:
        return "raise"


def _json_default(o: Any) -> Any:
    if isinstance(o, pd.Timestamp):
        return str(o.date()) if o == o.normalize() else o.isoformat()
    if isinstance(o, (np.integer, np.floating, np.bool_)):
        return o.item()
    return str(o)


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, default=_json_default, allow_nan=True)


def _as_frame(obj: pd.DataFrame | pd.Series) -> pd.DataFrame:
    frame = (
        obj.to_frame(obj.name if obj.name is not None else "value")
        if isinstance(obj, pd.Series)
        else obj
    )
    frame = frame.copy()
    frame.columns = [str(c) for c in frame.columns]
    frame.attrs = (
        {}
    )  # values only: attrs (e.g. the loader's open prices) are not a stage
    return frame


def content_hash(obj: Any) -> str:
    """Stable hash of a frame (values, index, columns) or of a JSON-able object."""
    h = hashlib.sha256()
    if isinstance(obj, (pd.DataFrame, pd.Series)):
        frame = _as_frame(obj)
        h.update(
            canonical_json(
                [list(frame.columns), [str(t) for t in frame.dtypes]]
            ).encode()
        )
        h.update(pd.util.hash_pandas_object(frame, index=True).to_numpy().tobytes())
    else:
        h.update(canonical_json(obj).encode())
    return h.hexdigest()


def code_commit(root: Optional[Path] = None) -> Dict[str, Any]:
    """HEAD of the checkout running the code, and whether research code has local edits."""
    root = root or repo_root()

    def git(*args: str) -> str:
        try:
            return subprocess.run(
                ["git", *args], cwd=root, capture_output=True, text=True, timeout=10
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""

    commit = git("rev-parse", "HEAD")
    dirty = bool(git("status", "--porcelain", "--", "alpha_research", "core"))
    return {"commit": commit or None, "dirty": dirty}


def _ns(frame: pd.DataFrame) -> pd.DataFrame:
    """The frame with every datetime index and column in nanoseconds: a day is a day whatever the stored unit
    (pandas 3 reads ``datetime64[us]``, older files hold ``[ns]``). Values are not touched.
    """
    out = frame.copy()
    try:
        if isinstance(out.index, pd.DatetimeIndex):
            out.index = out.index.as_unit("ns")
        elif isinstance(out.index, pd.MultiIndex):
            out.index = out.index.set_levels(
                [
                    lv.as_unit("ns") if isinstance(lv, pd.DatetimeIndex) else lv
                    for lv in out.index.levels
                ]
            )
        for c in out.columns:
            if str(out[c].dtype).startswith("datetime64"):
                out[c] = out[c].astype(
                    "datetime64[ns]" if out[c].dt.tz is None else out[c].dtype
                )
    except (TypeError, ValueError, AttributeError):
        return frame.copy()
    return out


def _json_diffs(
    a: Any,
    b: Any,
    rtol: float,
    path: str,
    ignore: frozenset,
    out: List[Tuple[str, Any, Any]],
) -> None:
    """Every place where today's JSON ``a`` differs from the saved ``b`` (``_assert_json_close`` stops at the first)."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) ^ set(b)):
            out.append((f"{path}.{k}", a.get(k, "（没有）"), b.get(k, "（没有）")))
        for k in a:
            if k in b and k not in ignore:
                _json_diffs(a[k], b[k], rtol, f"{path}.{k}", ignore, out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append((f"{path}（长度）", len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            _json_diffs(x, y, rtol, f"{path}[{i}]", ignore, out)
    elif isinstance(a, float) and isinstance(b, (int, float)):
        if not (np.isnan(a) and np.isnan(b)) and not np.isclose(
            a, b, rtol=rtol, atol=0.0
        ):
            out.append((path, a, b))
    elif a != b:
        out.append((path, a, b))


def _num(x: float) -> str:
    return f"{x:.6g}"


def _val(x: Any) -> str:
    return _num(x) if isinstance(x, float) else repr(x)


def _short(path: str) -> str:
    """The key a path ends in; a key that is only digits (``ic_by_lag.0``) keeps its parent."""
    parts = path.split(".")
    return ".".join(parts[-2:]) if len(parts) > 1 and parts[-1].isdigit() else parts[-1]


def _later_cause(ctx: Dict[str, Any]) -> str:
    """Why a step after the data differs, as far as the comparison itself shows."""
    if ctx["earlier"]:
        return f"上面的 {ctx['earlier'][0]} 已经不同，这里跟着变（有没有别的原因没查）"
    if ctx["lineage_ok"]:
        return "输入数据和当时完全一样，所以是代码（或程序库版本）后来变了"
    return "上面比过的输入都和当时一样，差别来自这一步自己读的数据或代码（没查是哪一个）"


def _json_story(
    a: Any, b: Any, rtol: float, ignore: frozenset, name: str, ctx: Dict[str, Any]
) -> Dict[str, str]:
    """The comparison of a JSON stage, in the words of the small table."""
    diffs: List[Tuple[str, Any, Any]] = []
    _json_diffs(a, b, rtol, name, ignore, diffs)
    only_today = [d for d in diffs if d[2] == "（没有）"]
    only_saved = [d for d in diffs if d[1] == "（没有）"]
    gaps = [
        (abs(x - y), abs(x - y) / abs(y) if y else float("inf"))
        for _, x, y in diffs
        if isinstance(x, (int, float))
        and isinstance(y, (int, float))
        and not isinstance(x, bool)
    ]
    first = diffs[0] if diffs else (name, "", "")
    if gaps:
        top = max(gaps)
        largest = (
            f"{_num(top[0])}（相对 {top[1]:.2%}）" if np.isfinite(top[1]) else _num(top[0])
        )
    else:
        largest = "不是数字的差别"
    parts = []
    if only_today:
        parts.append(
            "代码多了参数或字段（今天的结果多出：" + "、".join(_short(d[0]) for d in only_today[:4]) + "）"
        )
    if only_saved:
        parts.append(
            "今天的结果少了当时有的字段（" + "、".join(_short(d[0]) for d in only_saved[:4]) + "）"
        )
    if len(diffs) > len(only_today) + len(
        only_saved
    ):  # a value that differs, not only a key
        parts.append(_later_cause(ctx))
    cause = "；".join(parts) if parts else "原因没查"
    return {
        "saved": f"{_short(first[0])} = {_val(first[2])}"[:80] if diffs else "",
        "today": f"{_short(first[0])} = {_val(first[1])}"[:80] if diffs else "",
        "count": f"{len(diffs)} 个键或数",
        "largest": largest,
        "first": first[0],
        "cause": cause,
    }


def _frame_story(
    left: pd.DataFrame, right: pd.DataFrame, rtol: float, ctx: Dict[str, Any]
) -> Dict[str, str]:
    """The comparison of a frame stage (``left`` is today's, ``right`` the saved one), in the words of the small table."""
    L, R = _ns(left), _ns(right)
    saved = f"{R.shape[0]} 行 × {R.shape[1]} 列"
    today = f"{L.shape[0]} 行 × {L.shape[1]} 列"
    only_today = [c for c in L.columns if c not in R.columns]
    only_saved = [c for c in R.columns if c not in L.columns]
    common = [c for c in L.columns if c in R.columns]
    try:
        rows_today = L.index.difference(R.index)
        rows_saved = R.index.difference(L.index)
        both = L.index.intersection(R.index)
        a, b = L.loc[both, common], R.loc[both, common]
        bad = pd.DataFrame(False, index=a.index, columns=a.columns)
        gap = 0.0
        rel = 0.0
        empty_one_side = 0
        for c in common:
            x, y = a[c], b[c]
            if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
                xv, yv = x.to_numpy(dtype=float), y.to_numpy(dtype=float)
                miss = ~(
                    np.isclose(xv, yv, rtol=rtol, atol=0.0)
                    | (np.isnan(xv) & np.isnan(yv))
                )
                bad[c] = miss
                empty_one_side += int((miss & (np.isnan(xv) ^ np.isnan(yv))).sum())
                if miss.any():
                    d = np.abs(xv[miss] - yv[miss])
                    gap = max(gap, float(np.nanmax(d)))
                    with np.errstate(divide="ignore", invalid="ignore"):
                        rel = max(rel, float(np.nanmax(d / np.abs(yv[miss]))))
            else:
                bad[c] = ~((x == y) | (x.isna() & y.isna()))
        rows_bad = bad.any(axis=1)
        n_rows = int(rows_bad.sum()) + len(rows_today) + len(rows_saved)
        firsts = []
        if rows_bad.any():
            firsts.append(rows_bad.index[np.argmax(rows_bad.to_numpy())])
        if len(rows_today):
            firsts.append(rows_today.min())
        if len(rows_saved):
            firsts.append(rows_saved.min())
        first = (
            str(min(firsts).date())
            if firsts and hasattr(min(firsts), "date")
            else (str(min(firsts)) if firsts else "")
        )
        largest = (
            f"{_num(gap)}（相对 {rel:.2%}）"
            if gap and np.isfinite(rel)
            else (_num(gap) if gap else "没有两边都有值的数值差别")
        )
        if empty_one_side:
            largest += f"；{empty_one_side} 个格子一边有值、一边是空"
        parts = []
        if ctx["stage"] == "01_data":
            # the data itself: say only what the dates and values show
            try:
                trailing = rows_today[rows_today > R.index.max()]
            except TypeError:
                trailing = rows_today[:0]
            middle_today, n_saved = len(rows_today) - len(trailing), len(rows_saved)
            if len(trailing):
                parts.append(f"后来多了新数据（今天多出 {len(trailing)} 个日期，都晚于当时最后一天）")
            if middle_today or n_saved:
                parts.append(
                    f"日期对不上（今天多 {middle_today} 个、少 {n_saved} 个）：可用日期的规则改过，或数据源改过（没查是哪一个）"
                )
            if rows_bad.any():
                only_empty = int(bad.to_numpy().sum()) == empty_one_side
                what = "有些日子一边有值、一边是空" if only_empty else "同一天的值不同"
                parts.append(f"{what}：数据源后来修订过，或我们对齐日期的规则改过（没查是哪一个）")
        elif len(rows_today) or len(rows_saved) or rows_bad.any():
            parts.append(_later_cause(ctx))
        if only_today or only_saved:
            parts.append(
                "列不同（今天多出："
                + "、".join(map(str, only_today[:4]))
                + "；少了："
                + "、".join(map(str, only_saved[:4]))
                + "）"
            )
        cause = "；".join(parts) if parts else "原因没查"
        count = f"{n_rows} 行" + (
            f"，{len(only_today) + len(only_saved)} 列"
            if only_today or only_saved
            else ""
        )
    except (KeyError, ValueError, TypeError):
        first, largest, count, cause = (
            "",
            "没有逐项比",
            "没有逐项比（行重复或类型不同）",
            "原因没查" if ctx["stage"] == "01_data" else _later_cause(ctx),
        )
    return {
        "saved": saved,
        "today": today,
        "count": count,
        "largest": largest,
        "first": first,
        "cause": cause,
    }


def _show(stage: str, name: str, story: Dict[str, str]) -> str:
    """Write the small table (Chinese) where the reader is: rendered in a notebook, plain text otherwise."""
    head = ["哪一步", "当时保存的", "今天算的", "不同的有多少", "最大差别", "第一处不同"]
    row = [
        f"{stage}/{name}" if name else stage,
        story["saved"],
        story["today"],
        story["count"],
        story["largest"],
        story["first"] or "—",
    ]
    note = f"原因：{story['cause']}。记录在案的结论不变，下面用今天的数据继续。"
    try:
        from html import escape

        from IPython import get_ipython
        from IPython.display import HTML, display

        if get_ipython() is None:
            raise ImportError
        cells = "".join(f"<th>{escape(h)}</th>" for h in head)
        vals = "".join(f"<td>{escape(v)}</td>" for v in row)
        display(
            HTML(
                f"<table><thead><tr>{cells}</tr></thead><tbody><tr>{vals}</tr></tbody></table><p>⚠ {escape(note)}</p>"
            )
        )
    except ImportError:
        print(" | ".join(head))
        print(" | ".join(row))
        print("⚠ " + note)
    where = f"{stage}/{name}" if name else stage
    return f"⚠ {where} 和当时保存的不一样（见上表）；记录在案的结论不变，下面用今天的数据继续"


@dataclass
class Entry:
    stage: str
    name: str
    path: str  # relative to the stages directory
    kind: str  # frame | series | json
    sha256: str
    shape: Optional[List[int]] = None
    first: Optional[str] = None
    last: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v is not None}


class StageStore:
    """Read and write the ``stages/`` directory of one run."""

    def __init__(self, run_dir: Path, name: str = "stages"):
        self.run_dir = Path(run_dir)
        self.dir = self.run_dir / name  # "stages" = the record; "stages_vN" = a re-run
        self._shown: List[
            str
        ] = []  # steps that differed in ``show`` mode, in order (G255)
        self._lineage_ok: Optional[
            bool
        ] = None  # True once ``unmoved`` found every fingerprint as saved

    # -- writing ---------------------------------------------------------
    def put(self, stage: str, name: str, obj: Any) -> Entry:
        if stage not in STAGES:
            raise ValueError(f"unknown stage '{stage}'; stages are {STAGES}")
        folder = self.dir / stage
        folder.mkdir(parents=True, exist_ok=True)
        if isinstance(obj, (pd.DataFrame, pd.Series)):
            frame = _as_frame(obj)
            rel = f"{stage}/{name}.parquet"
            frame.to_parquet(self.dir / rel)
            idx = frame.index
            dated = isinstance(idx, pd.DatetimeIndex) and len(idx)
            return Entry(
                stage,
                name,
                rel,
                "series" if isinstance(obj, pd.Series) else "frame",
                content_hash(obj),
                shape=list(frame.shape),
                first=str(idx[0].date()) if dated else None,
                last=str(idx[-1].date()) if dated else None,
            )
        rel = f"{stage}/{name}.json"
        (self.dir / rel).write_text(
            json.dumps(obj, indent=2, default=_json_default) + "\n"
        )
        return Entry(
            stage, name, rel, "json", content_hash(json.loads(canonical_json(obj)))
        )

    def write(
        self,
        items: Iterable[Tuple[str, str, Any]],
        *,
        meta: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Replace the stages with ``items`` and write the manifest; returns the fingerprint."""
        if self.dir.exists():
            for old in sorted(self.dir.rglob("*"), reverse=True):
                old.unlink() if old.is_file() else old.rmdir()
        entries = [self.put(stage, name, obj) for stage, name, obj in items]
        fp = fingerprint(meta, entries)
        manifest = {
            **meta,
            "written_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "fingerprint": fp,
            "entries": [e.to_dict() for e in entries],
        }
        (self.dir / MANIFEST).write_text(
            json.dumps(manifest, indent=2, default=_json_default) + "\n"
        )
        return fp

    # -- reading ---------------------------------------------------------
    def manifest(self) -> Dict[str, Any]:
        path = self.dir / MANIFEST
        if not path.exists():
            raise FileNotFoundError(f"no saved stages at {self.dir}")
        return json.loads(path.read_text())

    def entries(self, stage: Optional[str] = None) -> List[Dict[str, Any]]:
        return [
            e
            for e in self.manifest()["entries"]
            if stage is None or e["stage"] == stage
        ]

    def entry(self, stage: str, name: str) -> Dict[str, Any]:
        for e in self.entries(stage):
            if e["name"] == name:
                return e
        raise KeyError(f"no saved stage {stage}/{name}")

    def get(self, stage: str, name: str) -> Any:
        e = self.entry(stage, name)
        path = self.dir / e["path"]
        if e["kind"] == "json":
            return json.loads(path.read_text())
        frame = pd.read_parquet(path)
        return frame.iloc[:, 0] if e["kind"] == "series" else frame

    def check(
        self,
        stage: str,
        name: str,
        obj: Any,
        *,
        rtol: float = 1e-9,
        ignore: Iterable[str] = (),
    ) -> str:
        """Assert ``obj`` equals the saved stage; returns a one-line confirmation.

        ``ignore`` names JSON keys that describe the environment rather than the result
        (e.g. which symbols the instrument master knew at replay time). They are compared
        apart: a difference there is reported in the confirmation, never hidden.
        """
        e = self.entry(stage, name)
        if (
            content_hash(
                obj if e["kind"] != "json" else json.loads(canonical_json(obj))
            )
            == e["sha256"]
        ):
            return f"✓ {stage}/{name} matches the saved stage (identical)"
        saved = self.get(stage, name)
        drift: List[str] = []
        ignored = frozenset(ignore)
        try:
            if e["kind"] == "json":
                today = json.loads(canonical_json(obj))
                _assert_json_close(
                    today, saved, rtol, path=name, ignore=ignored, drift=drift
                )
            else:
                left = _ns(_as_frame(obj))
                right = _ns(_as_frame(saved))
                pd.testing.assert_frame_equal(
                    left,
                    right,
                    check_dtype=False,
                    check_freq=False,
                    check_names=False,
                    rtol=rtol,
                )
        except AssertionError as exc:
            if on_mismatch() == "show":
                ctx = {
                    "stage": stage,
                    "earlier": list(self._shown),
                    "lineage_ok": self._lineage_ok,
                }
                if e["kind"] == "json":
                    story = _json_story(today, saved, rtol, ignored, name, ctx)
                else:
                    story = _frame_story(left, right, rtol, ctx)
                self._shown.append(f"{stage}/{name}")
                return _show(stage, name, story)
            raise StageMismatch(
                f"{stage}/{name} differs from the saved stage: {exc}"
            ) from None
        note = f"; environment differs at {', '.join(drift)}" if drift else ""
        return f"✓ {stage}/{name} matches the saved stage (within rtol {rtol:g}){note}"

    def unmoved(self, moved: Iterable[str], n_series: int) -> str:
        """The data-lineage line of a pool replay: the lake's series must hash as they did in the run.

        Strict mode raises when any has moved (as the notebook's own ``assert`` did); ``show`` writes the small table
        and returns a ⚠ line, so the replay goes on with today's data.
        """
        moved = list(moved)
        self._lineage_ok = not moved
        if not moved:
            return f"✓ {n_series} series match the run's data lineage"
        if on_mismatch() != "show":
            raise StageMismatch(f"data moved since the run: {moved}")
        self._shown.append("01_data/data_lineage")
        return _show(
            "01_data",
            "data_lineage",
            {
                "saved": f"{n_series} 个序列的指纹",
                "today": f"{len(moved)} 个序列的指纹变了",
                "count": f"{len(moved)} 个序列：{'、'.join(moved)}",
                "largest": "没有逐值比（只比了指纹）",
                "first": "",
                "cause": "这些序列的内容和当时不同：数据源后来修订过，或我们取数、对齐日期的规则改过（没查是哪一个）",
            },
        )


def agree(what: str, ok: bool, detail: str = "") -> str:
    """One yes-or-no check of saved files against today's recomputation (an EDA notebook's last cell).

    Strict mode raises :class:`StageMismatch` when ``ok`` is false; ``show`` writes the small table and carries on.
    """
    if ok:
        return f"✓ {what}: the files match the recomputation"
    if on_mismatch() != "show":
        raise StageMismatch(
            f"{what}: {detail or 'the files differ from the recomputation'}"
        )
    return _show(
        what,
        "",
        {
            "saved": "保存的文件",
            "today": "今天重算的结果",
            "count": detail or "有的文件和今天的重算不同",
            "largest": "没有逐值比",
            "first": "",
            "cause": "这一格只比较保存的文件和今天重算的是否相同，没有查是哪一项变了",
        },
    )


def _assert_json_close(
    a: Any,
    b: Any,
    rtol: float,
    path: str,
    ignore: frozenset = frozenset(),
    drift: Optional[List[str]] = None,
) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            raise AssertionError(f"{path}: keys differ ({sorted(set(a) ^ set(b))})")
        for k in a:
            if k in ignore:
                if a[k] != b[k] and drift is not None:
                    drift.append(f"{path}.{k}")
                continue
            _assert_json_close(a[k], b[k], rtol, f"{path}.{k}", ignore, drift)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            raise AssertionError(f"{path}: length {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            _assert_json_close(x, y, rtol, f"{path}[{i}]", ignore, drift)
    elif isinstance(a, float) and isinstance(b, (int, float)):
        if not (np.isnan(a) and np.isnan(b)) and not np.isclose(
            a, b, rtol=rtol, atol=0.0
        ):
            raise AssertionError(f"{path}: {a!r} != {b!r}")
    elif a != b:
        raise AssertionError(f"{path}: {a!r} != {b!r}")


def fingerprint(meta: Dict[str, Any], entries: List[Entry]) -> Dict[str, Any]:
    """The run's identity: spec, clock, code, input data and every stage."""
    data = hashlib.sha256(
        "".join(
            sorted(f"{e.name}:{e.sha256}" for e in entries if e.stage == "01_data")
        ).encode()
    ).hexdigest()
    every = hashlib.sha256(
        "".join(sorted(f"{e.stage}/{e.name}:{e.sha256}" for e in entries)).encode()
    ).hexdigest()
    core = {
        "spec_hash": meta.get("spec_hash"),
        "research_clock": meta.get("research_clock"),
        "code_commit": (meta.get("code") or {}).get("commit"),
        "data_digest": data,
        "stages_digest": every,
    }
    return {
        **core,
        "id": hashlib.sha256(canonical_json(core).encode()).hexdigest()[:16],
    }


__all__ = [
    "STAGES",
    "ON_MISMATCH_ENV",
    "StageMismatch",
    "StageStore",
    "agree",
    "canonical_json",
    "code_commit",
    "content_hash",
    "fingerprint",
    "on_mismatch",
]
