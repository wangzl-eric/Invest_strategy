"""ICE daily bars (continuous c.0-c.2) + definitions: quote, submit batch jobs, wait, download, verify sha256,
write a manifest. Raw only; the clean layer is ``alpha_research.quant_data.pipelines.ingest_ice_bars``.
Never prints the key; it is read from the environment (``DatabentoConfig.from_env``).

Run once by the research lead on 2026-12-07 (DATA-4), on the owner's word, with a cap in USD:
    DATA_LAKE_ROOT=<lake> PYTHONPATH=. python scripts/pull_ice_bars.py 50
Paid: quotes first and aborts if the total exceeds the cap; never run it without the owner's go."""
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import databento as db

import core.config  # noqa: F401
from alpha_research.quant_data.connectors.databento_futures import DatabentoConfig

CAP = float(sys.argv[1])
LAKE = Path(os.environ["DATA_LAKE_ROOT"])
OUT = LAKE / "raw/databento/futures_bars/ice/1d"
ROOTS = {
    "IFUS.IMPACT": ["MFS", "MME", "SB", "KC", "CC", "CT"],
    "IFLL.IMPACT": ["Z", "R", "I", "SO3"],
    "IFEU.IMPACT": ["G", "C"],
}
START, END = "2018-12-23", "2026-12-06"
c = db.Historical(DatabentoConfig.from_env().api_key)
reqs = []
for ds, roots in ROOTS.items():
    syms = [f"{r}.c.{k}" for r in roots for k in (0, 1, 2)]
    for schema in ("ohlcv-1d", "definition"):
        kw = dict(
            dataset=ds,
            symbols=syms,
            stype_in="continuous",
            schema=schema,
            start=START,
            end=END,
        )
        reqs.append([kw, c.metadata.get_cost(**kw)])
total = sum(u for _, u in reqs)
for kw, u in reqs:
    print(f"quote {kw['dataset']:12s} {kw['schema']:10s} ${u:.3f}", flush=True)
print(f"quote total ${total:.3f} (cap ${CAP:.2f})", flush=True)
if total > CAP:
    sys.exit(f"ABORT: quotes ${total:.2f} exceed the cap ${CAP:.2f}; nothing submitted")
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
    print(
        "submitted",
        j["id"],
        kw["dataset"],
        kw["schema"],
        "job cost",
        j.get("cost_usd"),
        flush=True,
    )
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
            print(
                "done",
                x["job_id"],
                "records",
                r.get("record_count"),
                "cost",
                r.get("cost_usd"),
                flush=True,
            )
    if pending:
        time.sleep(20)
if pending:
    sys.exit(f"TIMEOUT: jobs still pending {sorted(pending)}")
for x in jobs:
    d = OUT / x["request"]["schema"] / x["job_id"]
    d.mkdir(parents=True, exist_ok=True)
    files = {f["filename"]: f for f in c.batch.list_files(x["job_id"])}
    paths = c.batch.download(job_id=x["job_id"], output_dir=str(d))
    checks = []
    for p in paths:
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
    print("downloaded", x["job_id"], [(k["file"], k["ok"]) for k in checks], flush=True)
man = {
    "created_at": datetime.now(timezone.utc).isoformat(),
    "purpose": "DATA-4 ICE daily bars, raw only",
    "owner_go": "2026-12-07 owner: 你直接拉数据吧，用到50usd 停止 (cap 50 USD on Databento credits)",
    "jobs": jobs,
}
OUT.mkdir(parents=True, exist_ok=True)
mp = OUT / f"_manifest_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}.json"
mp.write_text(json.dumps(man, indent=1, default=str))
bad = [k for x in jobs for k in x["files"] if not k["ok"]]
print(
    "manifest",
    mp,
    "sha256 mismatches",
    len(bad),
    "billed total",
    sum(float(x.get("cost_usd") or 0) for x in jobs),
    flush=True,
)
sys.exit(1 if bad else 0)
