# 2026-12-06: created by researcher afml-etf-meta, assignment G55 (lead 14:55: the seen data once, as plan step 7
# says, same code, nothing changed, its own look row; plan s.12 BJ).
"""The seen data, 2022-01 to 2025-09, shown once (plan step 7, s.12 BJ).

Stage C's own ``read_all`` with the read's start set to 2022 (as ``stage_c.selftest`` sets it), on the seen fit
(``real.py fit-seen``): every book starts at 2022's first close, only events and signals scored in 2022 or later are
read, data to 2025-09-30. BH items 3 and 4 (the G49 s.13 equal-exposure baseline, step 10) with ``stage_c_add``'s
functions. The shuffled-label control and the importance and B5 inputs are passed only so the same function runs:
there is no shuffled-label control for this window, so its columns are not written, nor the importance and ablation
tables; no AUC is written (DX87: no random-price reference for this window).

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_s.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_s.py events
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_s.py run
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/stage_s.py page
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

import base  # first: it puts the G49 and G52 study folders on the path
import controls_items as items
import numpy as np
import outputs
import pandas as pd
import panel
import real
import stage_c
import stage_c_add as add
import tail  # G52's tail module
import walk

ROOT = real.ROOT
SEEN_FIRST = 2022  # the seen data's first year (plan step 7)
STAGE_S = base.HERE / "data" / "stage_s"
EVENTS_SEEN = STAGE_S / "events_seen.json"
DRAWS_SEEN = real.OUT_SEEN / "stage_s_draws.parquet"
NOT_WRITTEN = (
    "auc.csv",
    "importance.csv",
    "ablation.csv",
)  # no reference for this window, or training reads
JSON_FILES = ("m1_confusion.json", "hold.json")
LABEL = "看过的数据（2022-01 至 2025-09）"


def dropped(column: str) -> bool:
    """A column with no reference for this window: any AUC (DX87), the shuffled-label control's."""
    return "auc" in column or column.startswith(("shuffled", "full_", "z_vs", "strata"))


def market_seen(built: dict) -> dict:
    stage_c.FIRST = SEEN_FIRST
    mk = stage_c.market(built)
    assert mk["cal"][mk["start"]].year == SEEN_FIRST and (
        mk["start"] == 0 or mk["cal"][mk["start"] - 1].year < SEEN_FIRST
    ), "the read does not start at 2022's first close"
    return mk


def items_3_4(mk: dict, inputs: dict, page: dict) -> dict:
    """BH items 3 and 4 for the eight main model books and the books without a model, as ``stage_c_add.read_add``."""
    slow = [e for e in inputs["events"]["events"] if e["sessions"] > add.SLOW]
    match, step10, falls = [], [], []
    for label in base.LABELS:
        everything = page[label]["books"]
        books = {
            f"{stem}_{kind}": everything[f"{stem}_{kind}"]
            for kind in real.KINDS
            for stem in add.MODEL_BOOKS
        }
        no_model = {b: everything[b] for b in add.NO_MODEL}
        frame = page[label]["frame"]
        rows = {b: tail.book_row(frame, b) for b in [*books, *no_model]}
        for b in books:
            held, k, w = add.matched(
                books[b],
                no_model["er_hold"],
                rows[b]["beta"],
                rows["er_hold"]["beta"],
                mk,
            )
            name = f"matched_{b}"
            f2, _ = stage_c.daily_frame({name: held}, mk)
            m = tail.book_row(f2, name)
            match.append({**rows[b], "label": label, "book": b, "which": "model"})
            extra = {
                "k": k,
                "spy_weight": w,
                "beta_er": rows["er_hold"]["beta"],
                "beta_target": rows[b]["beta"],
            }
            match.append({**m, "label": label, "book": b, "which": "matched", **extra})
        closes = list(frame["position_date"]) + [frame["date"].iloc[-1]]
        spy = outputs.spy_close(frame)
        for b in [*books, *no_model]:
            total = frame[f"{b}__total"].to_numpy()
            real_mdd = add.drawdown(total)[0]
            assert abs(real_mdd - tail.curve(total, closes)["max_drawdown"]) < 1e-15
            paths = add.normal_paths(total)
            ratios = add.tail_ratios(total)
            assert abs(ratios["es99"] + rows[b]["es99"]) < 1e-15
            step10.append(
                {
                    "label": label,
                    "book": b,
                    "max_drawdown": real_mdd,
                    "normal_deeper_share": float((paths < real_mdd).mean()),
                    "normal_mdd_p50": float(np.median(paths)),
                    "normal_mdd_p05": float(np.quantile(paths, 0.05)),
                    **ratios,
                }
            )
            if b in books:
                net = pd.Series(
                    frame[f"{b}__net"].to_numpy(),
                    index=pd.DatetimeIndex(frame["position_date"]),
                )
                for ev_ in slow:
                    done = add.fall_done(net, spy, ev_["peak"], ev_["trough"])
                    falls.append(
                        {
                            "label": label,
                            "book": b,
                            "event": ev_["id"],
                            "peak": ev_["peak"],
                            "trough": ev_["trough"],
                            "sessions": ev_["sessions"],
                            "spy_return": ev_["spy_return"],
                            "done_when_net_negative": done,
                            "never_negative": bool(np.isnan(done)),
                        }
                    )
    return {
        "matched.csv": pd.DataFrame(match),
        "step10.csv": pd.DataFrame(step10),
        "slow_falls.csv": pd.DataFrame(falls, columns=add.FALL_COLUMNS),
    }


def read_seen(mk: dict, inputs: dict, stage: Path, draws_file: Path) -> dict:
    """``stage_c.read_all`` on the window, the columns and tables with no reference here left out, then BH items 3
    and 4. Writes the small tables to ``stage`` and the month draws to ``draws_file``.
    """
    stage.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        out = stage_c.read_all(mk, inputs, Path(tmp), draws_file)
        kept = {n: (Path(tmp) / n).read_text(encoding="utf-8") for n in JSON_FILES}
    tables = {
        name: t.drop(columns=[c for c in t.columns if dropped(c)])
        for name, t in out["tables"].items()
        if name not in NOT_WRITTEN
    }
    tables |= items_3_4(mk, inputs, out["page"])
    for name, t in tables.items():
        t.to_csv(stage / name, index=False, float_format="%.8g")
    for name, text in kept.items():
        (stage / name).write_text(text, encoding="utf-8")
    return {"tables": tables, "page": out["page"], "hold": out["hold"]}


def events() -> None:
    """DX69's events for the window from SPY alone (no model output), committed before the read."""
    if EVENTS_SEEN.exists():
        sys.exit("refused: the seen window's events are written")
    mk = market_seen(panel.build(real.SEEN_CLOCK))
    payload = stage_c.spy_events(mk)
    STAGE_S.mkdir(parents=True, exist_ok=True)
    EVENTS_SEEN.write_text(outputs.dump(payload), encoding="utf-8")
    for e in payload["events"]:
        print(e["peak"], e["trough"], e["sessions"], f"{e['spy_return']:+.4f}")
    print(len(payload["events"]), "events; span", payload["span"])


def run() -> None:
    from core.universe import TradableRegistry

    if (STAGE_S / "timing.csv").exists():
        sys.exit("refused: the seen data has been read (plan s.12 BJ: once)")
    head, dirty = real.commit()
    if dirty:
        sys.exit(
            "refused: the study folder has uncommitted changes; the read runs on committed code only"
        )
    need = [
        real.OUT_SEEN / f"oos_{st}_{lb}_{k}.parquet"
        for st in ("m1", "m2")
        for lb in base.LABELS
        for k in real.KINDS
    ]
    need += [real.OUT_SEEN / f"same_as_train_{lb}.json" for lb in base.LABELS]
    need += [stage_c.FIT / f"importance_{lb}.parquet" for lb in base.LABELS]
    need += [EVENTS_SEEN]
    missing = [str(p.relative_to(ROOT)) for p in need if not p.exists()]
    if missing:
        sys.exit(f"refused: inputs missing: {missing}")
    registry = TradableRegistry.load()
    if not registry.available:
        sys.exit("refused: the local tradable list is not available (DX38)")
    step = "stage_s.py run"
    looks = json.loads(real.LOOKS.read_text()) if real.LOOKS.exists() else []
    if not any(r["step"] == step for r in looks):
        real.log_look(
            step,
            "看过的数据（BJ 条）：2022-01 至 2025-09 唯一一次读数，C 阶段同一个 read_all（择时项、Lo 分解、F1 与校准、组合对基线、尾部、大跌段），加等敞口基准与第 10 步；不报 AUC 与打乱参照",
            real.SEEN_CLOCK,
        )
    began = time.strftime("%Y-%m-%d %H:%M:%S")
    built = panel.build(real.SEEN_CLOCK)
    mk = market_seen(built)
    assert mk["cal"][-1] <= pd.Timestamp(real.SEEN_CLOCK)
    payload = stage_c.spy_events(mk)
    assert payload == json.loads(
        EVENTS_SEEN.read_text(encoding="utf-8")
    ), "events differ from the committed file"
    inputs = {
        "m1": {
            (lb, k): add.load_fit(real.OUT_SEEN, "m1", lb, k)
            for lb in base.LABELS
            for k in real.KINDS
        },
        "m2": {
            (lb, k): add.load_fit(real.OUT_SEEN, "m2", lb, k)
            for lb in base.LABELS
            for k in real.KINDS
        },
        # passed only so read_all runs; their outputs are not written (plan s.12 BJ)
        "importance": {
            lb: pd.read_parquet(stage_c.FIT / f"importance_{lb}.parquet")
            for lb in base.LABELS
        },
        "b5": pd.read_csv(base.HERE / "data" / "controls_b5.csv"),
        "control": pd.read_csv(base.HERE / "data" / "controls_dx82.csv"),
        "reference": None,
        "g52": stage_c.g52_weights(mk),
        "events": payload,
        "hold_map": registry.hold_map(mk["tickers"]),
    }
    read_seen(mk, inputs, STAGE_S, DRAWS_SEEN)
    meta = {
        "began": began,
        "ended": time.strftime("%Y-%m-%d %H:%M:%S"),
        "commit": head,
        "clock": real.SEEN_CLOCK,
        "window": [
            outputs.iso(mk["cal"][mk["start"] + 1 : mk["start"] + 2])[0],
            outputs.iso(mk["cal"][-1:])[0],
        ],
        "seed_months": [walk.SEED, stage_c.TAG, "label index", "model index"],
        "draws_file": str(DRAWS_SEEN.relative_to(ROOT)),
        "draws_sha256": stage_c.digest(DRAWS_SEEN),
        "inputs_sha256": {str(p.relative_to(ROOT)): stage_c.digest(p) for p in need},
        "not_written": {
            "tables": list(NOT_WRITTEN),
            "columns": "any AUC (DX87) and the shuffled-label control's",
        },
        "same_as_train": {
            lb: json.loads(
                (real.OUT_SEEN / f"same_as_train_{lb}.json").read_text(encoding="utf-8")
            )
            for lb in base.LABELS
        },
    }
    (STAGE_S / "meta.json").write_text(outputs.dump(meta), encoding="utf-8")
    print("seen data written:", STAGE_S.relative_to(ROOT), "; read the tables")


# --- the DX79 page: the seen data's tables in each run folder ---


def seen_tables(label: str, tables: dict) -> list:
    """This label's seen tables as the page's ``extra_tables``, each with its plain-words note (DX85)."""
    pct, num = stage_c.pct, stage_c.num
    t = tables["timing.csv"].query("label == @label")
    timing = pd.DataFrame(
        {
            "模型": [outputs.MODELS[m] for m in t["model"]],
            "择时夏普": [num(v) for v in t["timing_sharpe"]],
            "95% 区间（整月重抽）": [f"{num(a)} 至 {num(b)}" for a, b in zip(t["lo"], t["hi"])],
            "打乱标签参照": "—",
            "信号数": [f"{int(v):,}" for v in t["signals"]],
        }
    )
    b = tables["books.csv"].query("label == @label").set_index("book")
    m = (
        tables["matched.csv"]
        .query("label == @label and which == 'matched'")
        .set_index("book")
    )
    s10 = tables["step10.csv"].query("label == @label").set_index("book")
    order = [
        f"{stem}_{kind}" for kind in real.KINDS for stem in add.MODEL_BOOKS
    ] + list(add.NO_MODEL)
    books = pd.DataFrame(
        {
            "组合": [b.loc[x, "name"] for x in order],
            "夏普": [num(b.loc[x, "sharpe"]) for x in order],
            "年化": [pct(b.loc[x, "annual_return"]) for x in order],
            "最大回撤": [pct(b.loc[x, "max_drawdown"]) for x in order],
            "β": [num(b.loc[x, "beta"]) for x in order],
            "ES99 / 正态": [num(s10.loc[x, "es99_ratio"]) for x in order],
            "同 β 的 SPY + 现金：夏普 / 回撤": [
                f"{num(b.loc[x, 'base_sharpe'])} / {pct(b.loc[x, 'base_max_drawdown'])}"
                for x in order
            ],
            "等敞口（G49 §13）：夏普 / 回撤": [
                (
                    f"{num(m.loc[x, 'sharpe'])} / {pct(m.loc[x, 'max_drawdown'])}"
                    if x in m.index
                    else "—"
                )
                for x in order
            ],
        }
    )
    out = [
        {
            "file": "seen_timing.csv",
            "title": f"{LABEL}：模型一的择时项",
            "note": "同一个函数，组合从 2022 年首个收盘起建仓。择时夏普问的是重仓的那些日子之后是不是也涨；打乱标签的参照只在训练段有，这里写“—”，只看整月重抽的区间。",
            "frame": timing,
        },
        {
            "file": "seen_books.csv",
            "title": f"{LABEL}：组合对基线（扣成本）",
            "note": "与训练段同样的组合、成本和基线。ES99 / 正态大于 1 就是尾巴比同均值同波动的正态厚；等敞口基准把等风险只做多组合缩到模型的平均总敞口，再用 SPY 配平 β。",
            "frame": books,
        },
    ]
    if "label" not in tables["legs.csv"]:  # no SPY fall of 15% or more in the window
        return out
    legs = tables["legs.csv"].query("label == @label")
    main = [f"{stem}_{kind}" for kind in real.KINDS for stem in add.MODEL_BOOKS]
    leg = pd.DataFrame(
        {
            "段": [f"{p} → {q}" for p, q in zip(legs["peak"], legs["trough"])],
            "SPY": [pct(v) for v in legs["spy"]],
            **{b.loc[x, "name"]: [pct(v) for v in legs[x]] for x in main},
            "G52 时序动量": [pct(v) for v in legs["tsmom_g52"]],
        }
    )
    return out + [
        {
            "file": "seen_legs.csv",
            "title": f"{LABEL}：SPY 跌 15% 以上的段",
            "note": "段由 SPY 自己的序列定，先写出再读模型；每格是这段里组合的复合收益。",
            "frame": leg,
        }
    ]


def page(folder: str | None = None, source: str | None = None) -> None:
    """The seen tables into both run folders (``extra_tables``), from the saved tables; validate and build after."""
    root = Path(folder) if folder else stage_c.DELIVERABLE
    src = Path(source) if source else STAGE_S
    names = ("timing.csv", "books.csv", "matched.csv", "step10.csv", "legs.csv")
    tables = {
        n: pd.read_csv(src / n) if (src / n).stat().st_size > 1 else pd.DataFrame()
        for n in names
    }
    for label in base.LABELS:
        run_dir = root / outputs.RUNS[label]
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        new = seen_tables(label, tables)
        for t in new:
            t["frame"].to_csv(run_dir / t["file"], index=False)
        files = {t["file"] for t in new}
        meta["extra_tables"] = [
            x for x in meta["extra_tables"] if x["file"] not in files
        ] + [{k: t[k] for k in ("file", "title", "note")} for t in new]
        (run_dir / "run.json").write_text(outputs.dump(meta), encoding="utf-8")
    print(f"stage_s page: {len(new)} tables in each run folder under {root.name}")


# --- selftest ---


def selftest() -> None:
    """On made-up data, as ``stage_c.selftest``: the read starts at the window's first close; ``read_all`` runs on
    the window; no AUC or shuffled-control column is written; BH items 3 and 4 and the page tables end to end.
    """
    built = items.made_up_built(n=1500, k=10)
    data = built["data"]
    cal = data["tr"].index
    data["rf"] = pd.Series(0.00008, index=cal)
    data.update(base.derive(data["tr"], data["rf"]))
    data["close"] = data["tr"]
    keep = stage_c.FIRST
    global SEEN_FIRST
    keep_seen, SEEN_FIRST = SEEN_FIRST, cal[-1].year - 2
    try:
        mk = market_seen(built)
        assert stage_c.FIRST == SEEN_FIRST
        mk["assets"] = pd.DataFrame(
            {
                "asset": mk["tickers"],
                "name": mk["tickers"],
                "class": [built["classes"][t] for t in mk["tickers"]],
                "class_order": 0,
            }
        )
        rng = np.random.default_rng(87)
        inputs = stage_c.made_up_inputs(mk, rng)
        n = len(mk["tickers"])
        g = np.zeros((len(cal), n))
        g[mk["start"] :] = np.sign(rng.normal(size=(len(cal) - mk["start"], n))) / n
        inputs["g52"] = g * mk["eligible"]
        inputs["hold_map"] = {mk["tickers"][1]: 30}
        inputs["events"] = stage_c.spy_events(mk)
        with tempfile.TemporaryDirectory() as tmp:
            out = read_seen(
                mk, inputs, Path(tmp) / "stage_s", Path(tmp) / "draws.parquet"
            )
            t = out["tables"]
            assert (
                not set(NOT_WRITTEN) & set(t)
                and not (Path(tmp) / "stage_s" / "auc.csv").exists()
            )
            for name, frame in t.items():
                assert not [c for c in frame.columns if dropped(c)], name
            assert (
                len(t["timing.csv"]) == 4
                and t["timing.csv"]["timing_sharpe"].notna().all()
            )
            assert len(t["matched.csv"]) == 2 * 2 * len(base.LABELS) * len(real.KINDS)
            assert len(t["step10.csv"]) == len(base.LABELS) * (
                len(add.MODEL_BOOKS) * len(real.KINDS) + len(add.NO_MODEL)
            )
            written = {p.name for p in (Path(tmp) / "stage_s").iterdir()}
            assert written == set(t) | set(JSON_FILES), written
            # the page tables, into a copy of a run folder's run.json
            folder = Path(tmp) / "page"
            for label in base.LABELS:
                d = folder / outputs.RUNS[label]
                d.mkdir(parents=True)
                (d / "run.json").write_text(
                    json.dumps({"extra_tables": [{"file": "keep.csv"}]})
                )
            page(str(folder), str(Path(tmp) / "stage_s"))
            for label in base.LABELS:
                d = folder / outputs.RUNS[label]
                listed = json.loads((d / "run.json").read_text())["extra_tables"]
                legs = ["seen_legs.csv"] if inputs["events"]["events"] else []
                assert [x["file"] for x in listed] == [
                    "keep.csv",
                    "seen_timing.csv",
                    "seen_books.csv",
                    *legs,
                ], listed
                for x in listed[1:]:
                    assert len(pd.read_csv(d / x["file"])) > 0, x["file"]
            # real.same_as_train on made-up fit tables: later seen rows pass, a value moved by one bit fails
            train, seen = Path(tmp) / "train", Path(tmp) / "seen"
            train.mkdir()
            seen.mkdir()
            for st, cols in (
                ("m1", [f"p_{c}" for c in outputs.CLASSES]),
                ("m2", ["q"]),
            ):
                for kind in real.KINDS:
                    a = pd.DataFrame(
                        {
                            "p0": [1, 2, 3],
                            "col": [0, 0, 1],
                            "fit_year": pd.array([2020, 2021, pd.NA], dtype="Int64"),
                            **{c: [0.1, 0.2, np.nan] for c in cols},
                        }
                    )
                    later = pd.DataFrame(
                        {
                            "p0": [4],
                            "col": [0],
                            "fit_year": pd.array([2022], dtype="Int64"),
                            **{c: [0.5] for c in cols},
                        }
                    )
                    a.to_parquet(train / f"oos_{st}_cash_{kind}.parquet")
                    pd.concat([a, later], ignore_index=True).to_parquet(
                        seen / f"oos_{st}_cash_{kind}.parquet"
                    )
            same = real.same_as_train("cash", train, seen)
            assert same["m1_hgb"] == {"training_rows": 3, "seen_rows_to_2021": 3}, same
            moved = pd.read_parquet(seen / "oos_m2_cash_hgb.parquet")
            moved.iloc[0, moved.columns.get_loc("q")] = np.nextafter(0.1, 1.0)
            moved.to_parquet(seen / "oos_m2_cash_hgb.parquet")
            try:
                real.same_as_train("cash", train, seen)
            except AssertionError:
                pass
            else:
                raise AssertionError("a value moved by one bit passed")
    finally:
        stage_c.FIRST, SEEN_FIRST = keep, keep_seen
    print("stage_s selftest ok")


if __name__ == "__main__":
    {"selftest": selftest, "events": events, "run": run, "page": page}[sys.argv[1]](
        *sys.argv[2:]
    )
