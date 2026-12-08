"""ICE daily bars and definitions of continuous ranks: quote, submit batch jobs, wait, download, verify sha256,
write a pull manifest. Raw only; the clean layer is ``alpha_research.quant_data.pipelines.ingest_ice_bars``.
Never prints the key; it is read from the environment (``DatabentoConfig.from_env``).

Paid: it quotes first and aborts if the total exceeds the cap. Never run it without the owner's go.

Runs so far, both by the research lead on the owner's word (2026-12-07, "你直接拉数据吧，用到50usd 停止"):
    # 12 roots, calendar ranks c.0-c.2 ($12.27)
    DATA_LAKE_ROOT=<lake> PYTHONPATH=. python scripts/pull_ice_bars.py --cap 50
    # 9 roots, volume ranks v.0-v.1 ($10.54): the calendar ranks hold serial months that hardly trade
    DATA_LAKE_ROOT=<lake> PYTHONPATH=. python scripts/pull_ice_bars.py --cap 12.72 --roll v --ranks 2 \\
        --roots MFS MME SB KC CC CT Z R SO3
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

VENUES = {
    "IFUS.IMPACT": ["MFS", "MME", "SB", "KC", "CC", "CT"],
    "IFLL.IMPACT": ["Z", "R", "I", "SO3"],
    "IFEU.IMPACT": ["G", "C"],
}
START, END = "2018-12-23", "2026-12-06"
OWNER_GO = "2026-12-07 owner: 你直接拉数据吧，用到50usd 停止 (cap 50 USD on Databento credits)"


def requests(roots: list[str], roll: str, ranks: int) -> list[dict]:
    """One request per venue and schema for ``<ROOT>.<roll>.<k>``, k < ranks."""
    unknown = set(roots) - {r for rs in VENUES.values() for r in rs}
    if unknown:
        raise SystemExit(f"unknown roots {sorted(unknown)}; known: {VENUES}")
    out = []
    for ds, venue_roots in VENUES.items():
        syms = [
            f"{r}.{roll}.{k}" for r in venue_roots if r in roots for k in range(ranks)
        ]
        if not syms:
            continue
        for schema in ("ohlcv-1d", "definition"):
            out.append(
                dict(
                    dataset=ds,
                    symbols=syms,
                    stype_in="continuous",
                    schema=schema,
                    start=START,
                    end=END,
                )
            )
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "--cap", type=float, required=True, help="abort if the quotes exceed this USD"
    )
    ap.add_argument(
        "--roots",
        nargs="+",
        default=[r for rs in VENUES.values() for r in rs],
        help="roots (default: all 12)",
    )
    ap.add_argument(
        "--roll",
        choices=["c", "v"],
        default="c",
        help="c = calendar ranks, v = volume ranks",
    )
    ap.add_argument(
        "--ranks", type=int, default=3, help="ranks 0..N-1 (default 3: c.0-c.2)"
    )
    ap.add_argument(
        "--purpose", default="", help="one line for the pull manifest (why this pull)"
    )
    a = ap.parse_args(argv)

    import databento as db

    import core.config  # noqa: F401
    from alpha_research.quant_data.connectors.databento_futures import DatabentoConfig

    out_dir = Path(os.environ["DATA_LAKE_ROOT"]) / "raw/databento/futures_bars/ice/1d"
    c = db.Historical(DatabentoConfig.from_env().api_key)
    reqs = [
        [kw, c.metadata.get_cost(**kw)] for kw in requests(a.roots, a.roll, a.ranks)
    ]
    total = sum(u for _, u in reqs)
    for kw, u in reqs:
        print(f"quote {kw['dataset']:12s} {kw['schema']:10s} ${u:.3f}", flush=True)
    print(f"quote total ${total:.3f} (cap ${a.cap:.2f})", flush=True)
    if total > a.cap:
        sys.exit(
            f"ABORT: quotes ${total:.2f} exceed the cap ${a.cap:.2f}; nothing submitted"
        )
    jobs = []
    for kw, u in reqs:
        j = c.batch.submit_job(
            **kw,
            encoding="dbn",
            compression="zstd",
            split_duration="none",
            delivery="download",
        )
        jobs.append(
            {
                "request": kw,
                "quote_usd": u,
                "job_id": j["id"],
                "job_cost_usd": j.get("cost_usd"),
            }
        )
        print("submitted", j["id"], kw["dataset"], kw["schema"], flush=True)
    pending = {x["job_id"] for x in jobs}
    t0 = time.time()
    while pending and time.time() - t0 < 3 * 3600:
        done = {
            r["id"]: r
            for r in c.batch.list_jobs(
                states=["done"], since=datetime.now(timezone.utc).date().isoformat()
            )
        }
        for x in jobs:
            if x["job_id"] in pending and x["job_id"] in done:
                r = done[x["job_id"]]
                x.update(
                    record_count=r.get("record_count"),
                    billed_size=r.get("billed_size"),
                    cost_usd=r.get("cost_usd"),
                )
                pending.discard(x["job_id"])
                print("done", x["job_id"], "records", r.get("record_count"), flush=True)
        if pending:
            time.sleep(20)
    if pending:
        sys.exit(f"TIMEOUT: jobs still pending {sorted(pending)}")
    for x in jobs:
        d = out_dir / x["request"]["schema"] / x["job_id"]
        d.mkdir(parents=True, exist_ok=True)
        files = {f["filename"]: f for f in c.batch.list_files(x["job_id"])}
        checks = []
        for p in c.batch.download(job_id=x["job_id"], output_dir=str(d)):
            p = Path(p)
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            exp = (files.get(p.name, {}).get("hash") or "").replace("sha256:", "")
            checks.append(
                {
                    "file": p.name,
                    "size": p.stat().st_size,
                    "sha256": h,
                    "vendor_sha256": exp,
                    "ok": (not exp) or exp == h,
                }
            )
        x["files"] = checks
        print(
            "downloaded",
            x["job_id"],
            [(k["file"], k["ok"]) for k in checks],
            flush=True,
        )
    man = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "purpose": a.purpose
        or f"DATA-4 ICE daily bars, {a.roll}.0-{a.roll}.{a.ranks - 1}, raw only",
        "owner_go": OWNER_GO,
        "jobs": jobs,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    mp = (
        out_dir
        / f"_manifest_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}.json"
    )
    mp.write_text(json.dumps(man, indent=1, default=str))
    bad = [k for x in jobs for k in x["files"] if not k["ok"]]
    print("manifest", mp.name, "sha256 mismatches", len(bad), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
