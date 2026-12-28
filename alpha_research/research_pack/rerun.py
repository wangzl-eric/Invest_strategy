"""Re-run a recorded test with today's code and data (WP-2.8 part 3, DX14 item 8).

    python -m alpha_research.research_pack rerun <signal.yaml | condition.yaml>
    python -m alpha_research.research_pack signoff <spec> --version N --by owner

The record is never rewritten. A re-run replays the test; if every stage reproduces, it
says so and writes nothing else. If any number moved (a bug fix, code or data drift, a
replay-section edit), it saves the new stages as ``stages_vN`` beside the record and writes
``report.vN.md`` next to ``report.md`` with the table of moved numbers. If the **verdict
flips**, the re-run is recorded in the signal ledger as a trial of its own (spec
``<hash>:rerunN``, verdict ``HELD:<new>``, so the family's BH count grows) and the new verdict
is **held for the owner's sign-off**: no adversarial or formal review starts until then.
Formal reviews are re-run as a new review (``python -m alpha_research.review run``), which
is already a trial.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from alpha_research.research_pack.stages import (
    StageStore,
    canonical_json,
    code_commit,
    content_hash,
)
from alpha_research.research_pack.withheld import is_withheld

RERUNS = "reruns.json"
HEADLINES = {
    "quick_screen": [
        ("primary IC", ("primary", "mean")),
        ("NW t", ("primary", "tstat")),
        ("one-sided p", ("primary", "p_one_sided")),
        ("non-overlapping t", ("primary", "tstat_nonoverlap")),
        ("IC half-life (days)", ("decay", "half_life_days")),
        ("signal book net Sharpe", ("portfolios", "signal", "net", "sharpe")),
    ],
    "conditional_screen": [
        ("primary delta", ("primary", "delta")),
        ("t", ("primary", "tstat")),
        ("one-sided p", ("primary", "p_one_sided")),
        ("gated Sharpe (vol-matched)", ("vol_matched", "gated", "sharpe")),
        ("ungated Sharpe (vol-matched)", ("vol_matched", "ungated", "sharpe")),
    ],
}


def _get(d: Any, path: Tuple[str, ...]) -> Any:
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _leaves(d: Any, prefix: str = "") -> Dict[str, Any]:
    if isinstance(d, dict):
        out: Dict[str, Any] = {}
        for k, v in d.items():
            out.update(_leaves(v, f"{prefix}.{k}" if prefix else str(k)))
        return out
    if isinstance(d, list):
        out = {}
        for i, v in enumerate(d):
            out.update(_leaves(v, f"{prefix}[{i}]"))
        return out
    return {prefix: d}


def _moved(a: Any, b: Any) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) > 1e-9 * max(1.0, abs(float(b)))
    return a != b


def _replay(spec_path: Path, bundle=None) -> Dict[str, Any]:
    """Replay a screen or a conditional screen: items, battery, verdict ingredients."""
    from alpha_research.research_pack.build import spec_kind

    kind = spec_kind(spec_path)
    if kind == "screen":
        from alpha_research.research_pack.capture import (
            replay_screen,
            screen_native,
            screen_stage_items,
        )
        from alpha_research.signals.evaluate import screen_rules_for
        from alpha_research.signals.screen import screen_checks
        from alpha_research.signals.spec import load_signal_manifest
        from alpha_research.signals.store import run_dir

        m = load_signal_manifest(spec_path)
        store = StageStore(run_dir(m))
        rec = store.manifest()
        r = replay_screen(m, rec["research_clock"], bundle=bundle)
        saved = store.get("06_verdict", "verdict")
        native = (
            screen_native(m, r.bundle, r.scores, r.eval_frames)
            if store.entries("05b_native")
            else None
        )
        items = screen_stage_items(
            bundle=r.bundle,
            traced=r.traced,
            scores=r.scores,
            eval_frames=r.eval_frames,
            battery=r.battery,
            verdict=saved,
            native=native,
        )
        return {
            "kind": "quick_screen",
            "id": m.signal_id,
            "family": m.family,
            "spec_hash": m.spec_hash(),
            "n_trials": m.n_trials,
            "tier": m.evidence_tier,
            "horizon": m.primary_horizon,
            "ideas": m.idea_ids,
            # DX195: the rule set says whether the card's own earlier tries count at p = 1
            "count_only_ids": (
                m.idea_ids if screen_rules_for(m).own_tries == "count_only" else None
            ),
            "store": store,
            "items": items,
            "battery": r.battery,
            "p": r.battery["primary"].get("p_one_sided"),
            "stat": r.battery["primary"].get("mean"),
            "tstat": r.battery["primary"].get("tstat"),
            "checks": lambda fdr: screen_checks(m, r.battery, fdr),
        }
    if kind == "condition":
        from alpha_research.research_pack.condition_pack import (
            battery_of,
            condition_native,
            condition_run_dir,
            condition_stage_items,
            replay_condition,
        )
        from alpha_research.signals.condition import (
            BOOK_HORIZON,
            condition_checks,
            load_condition_spec,
        )

        spec = load_condition_spec(spec_path)
        store = StageStore(condition_run_dir(spec))
        rec = store.manifest()
        r = replay_condition(spec, rec["research_clock"], bundle=bundle)
        battery = battery_of(r.result)
        items = condition_stage_items(
            bundle=r.bundle,
            traced=r.traced,
            result=r.result,
            native=condition_native(spec, r.parts),
            verdict=store.get("06_verdict", "verdict"),
        )
        return {
            "kind": "conditional_screen",
            "id": spec.condition_id,
            "family": spec.family,
            "spec_hash": spec.spec_hash(),
            "n_trials": spec.n_trials,
            "tier": spec.evidence_tier,
            "horizon": BOOK_HORIZON,
            "ideas": spec.idea_ids,
            "store": store,
            "items": items,
            "battery": battery,
            "p": battery["primary"].get("p_one_sided"),
            "stat": battery["primary"].get("delta"),
            "tstat": battery["primary"].get("tstat"),
            "checks": lambda fdr: condition_checks(battery["primary"], fdr),
        }
    raise ValueError(
        "a formal review is re-run as a new review: python -m alpha_research.review run <manifest>"
    )


def reruns(store: StageStore) -> List[Dict[str, Any]]:
    path = store.run_dir / RERUNS
    return json.loads(path.read_text()) if path.exists() else []


def held(store: StageStore) -> List[Dict[str, Any]]:
    """Re-runs whose verdict flip still waits for the owner's sign-off."""
    return [r for r in reruns(store) if r.get("status") == "held"]


def rerun(spec_path: Path, *, ledger=None, bundle=None) -> Dict[str, Any]:
    from alpha_research.signals.ledger import SignalLedger

    spec_path = Path(spec_path)
    if is_withheld(spec_path.parent):  # G262: a re-run report would be committed
        raise ValueError(
            f"{spec_path.parent.name} holds WITHHELD.md: re-run is not supported for it"
        )
    r = _replay(spec_path, bundle)
    store: StageStore = r["store"]
    rec = store.manifest()
    recorded = {(e["stage"], e["name"]): e["sha256"] for e in rec["entries"]}
    changed, added = [], []
    for stage, name, value in r["items"]:
        h = content_hash(
            value if not isinstance(value, dict) else json.loads(canonical_json(value))
        )
        if (stage, name) not in recorded:
            added.append(f"{stage}/{name}")
        elif h != recorded[(stage, name)]:
            changed.append(f"{stage}/{name}")
    missing = sorted(
        f"{s}/{n}"
        for s, n in recorded
        if (s, n) not in {(a, b) for a, b, _ in r["items"]}
    )
    if not (changed or added or missing):
        return {
            "id": r["id"],
            "outcome": "reproduced",
            "fingerprint": rec["fingerprint"]["id"],
        }

    # what moved, and does the verdict still hold?
    old_battery = store.get("04_eval", "battery")
    saved = store.get("06_verdict", "verdict")
    ledger = ledger if ledger is not None else SignalLedger()
    fdr = {
        "available": True,
        **ledger.bh_adjust(
            r["family"],
            r["spec_hash"],
            r["p"],
            r["n_trials"],
            count_only_ids=r.get("count_only_ids"),
        ),
    }
    checks = r["checks"](fdr)
    verdict = "PASS" if all(c["passed"] for c in checks.values()) else "FAIL"
    flipped = saved["verdict"] in ("PASS", "FAIL") and verdict != saved["verdict"]
    head = [
        (label, _get(old_battery, path), _get(r["battery"], path))
        for label, path in HEADLINES[r["kind"]]
    ]
    head.append(
        (
            "BH-adjusted p",
            (saved.get("fdr") or {}).get("bh_adjusted_p"),
            fdr["bh_adjusted_p"],
        )
    )
    old_leaves, new_leaves = _leaves(old_battery), _leaves(r["battery"])
    n_moved = sum(
        _moved(new_leaves.get(k), old_leaves.get(k))
        for k in set(old_leaves) | set(new_leaves)
    )

    spec_dir = spec_path.parent
    taken = [
        int(m.group(1))
        for p in spec_dir.glob("report.v*.md")
        if (m := re.match(r"report\.v(\d+)\.md$", p.name))
    ]
    n = max(taken + [1]) + 1
    meta = {
        **{
            k: rec[k] for k in ("test_type", "signal_id", "spec_hash", "research_clock")
        },
        "provenance": f"rerun-v{n}",
        "code": code_commit(),
        "rerun_of": rec["fingerprint"]["id"],
    }
    new_store = StageStore(store.run_dir, name=f"stages_v{n}")
    new_items = [
        (s, nm, v)
        if (s, nm) != ("06_verdict", "verdict")
        else (s, nm, {"verdict": verdict, "checks": checks, "fdr": fdr})
        for s, nm, v in r["items"]
    ]
    fp = new_store.write(new_items, meta=meta)

    entry: Dict[str, Any] = {
        "version": n,
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fingerprint": fp["id"],
        "recorded_fingerprint": rec["fingerprint"]["id"],
        "code_then": (rec.get("code") or {}).get("commit"),
        "code_now": meta["code"].get("commit"),
        "changed_stages": changed,
        "added_stages": added,
        "missing_stages": missing,
        "verdict_recorded": saved["verdict"],
        "verdict_rerun": verdict,
        "verdict_flipped": flipped,
        "status": "held" if flipped else "informational",
        "report": f"report.v{n}.md",
    }
    if flipped:
        trial = ledger.record(
            signal_id=r["id"],
            family=r["family"],
            spec_hash=f"{r['spec_hash']}:rerun{n}",
            evidence_tier=r["tier"],
            primary_horizon=r["horizon"],
            research_clock=rec["research_clock"],
            ic_mean=r["stat"],
            ic_tstat=r["tstat"],
            p_value=r["p"],
            bh_adjusted_p=fdr.get("bh_adjusted_p"),
            n_family_specs=fdr.get("n_family_specs"),
            verdict=f"HELD:{verdict}",
            idea_ids=",".join(r["ideas"]),
        )
        entry["ledger_row"] = trial
    log = reruns(store) + [entry]
    (store.run_dir / RERUNS).write_text(json.dumps(log, indent=2, default=str) + "\n")
    _report(spec_dir, n, r, rec, fp, entry, head, n_moved)
    return {"id": r["id"], "outcome": "moved", **entry}


def _fmt(x: Any) -> str:
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, float):
        return f"{x:.4g}"
    return str(x)


def _report(spec_dir, n, r, rec, fp, entry, head, n_moved) -> Path:
    from alpha_research.research_pack.report import FINGERPRINT_TAG

    flip = entry["verdict_flipped"]
    lines = [
        FINGERPRINT_TAG.format(
            id=fp["id"], spec=r["spec_hash"][:12], clock=rec["research_clock"]
        ),
        f"# {r['id']} — re-run v{n}: **{entry['verdict_rerun']}** (recorded: {entry['verdict_recorded']})",
        "",
        f"A re-run of the recorded test with today's code and data. The record "
        f"([`report.md`](report.md), fingerprint `{entry['recorded_fingerprint']}`) is unchanged; "
        f"this version's stages are `stages_v{n}` beside it.",
        "",
    ]
    if flip:
        lines += [
            f"> **Verdict flip — held for the owner's sign-off.** Recorded in the signal ledger as a "
            f"trial of its own (`{r['spec_hash'][:12]}:rerun{n}`, verdict `HELD:{entry['verdict_rerun']}`), "
            "so the family's BH count includes it. No adversarial or formal review starts until "
            f"the owner signs off (`python -m alpha_research.research_pack signoff <spec> --version {n} --by owner`).",
            "",
        ]
    lines += [
        "## Why the numbers moved",
        "",
        f"- code: `{(entry['code_then'] or '?')[:10]}` → `{(entry['code_now'] or '?')[:10]}`",
        f"- stages that changed: {', '.join(f'`{s}`' for s in entry['changed_stages']) or '—'}",
        f"- stages added / gone: {', '.join(entry['added_stages'] + entry['missing_stages']) or '—'}",
        "",
        "## Moved numbers",
        "",
        "| | recorded | re-run |",
        "|---|---|---|",
        *[f"| {label} | {_fmt(a)} | {_fmt(b)} |" for label, a, b in head],
        "",
        f"{n_moved} numbers of the battery moved in all (the stages hold every one). The BH-adjusted "
        "p is against the family as it stands today, which this re-run joins as a trial if the "
        "verdict flips.",
        "",
    ]
    out = spec_dir / f"report.v{n}.md"
    out.write_text("\n".join(lines))
    return out


def signoff(spec_path: Path, version: int, by: str) -> Dict[str, Any]:
    """The owner accepts a held re-run (records it; the original record is unchanged)."""
    from alpha_research.research_pack.build import spec_kind

    kind = spec_kind(spec_path)
    if kind == "screen":
        from alpha_research.signals.spec import load_signal_manifest
        from alpha_research.signals.store import run_dir

        store = StageStore(run_dir(load_signal_manifest(spec_path)))
    else:
        from alpha_research.research_pack.condition_pack import condition_run_dir
        from alpha_research.signals.condition import load_condition_spec

        store = StageStore(condition_run_dir(load_condition_spec(spec_path)))
    log = reruns(store)
    hit = [e for e in log if e["version"] == version]
    if not hit:
        raise ValueError(f"no re-run v{version} for {spec_path}")
    hit[0].update(
        status="signed-off",
        signed_off_by=by,
        signed_off_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    (store.run_dir / RERUNS).write_text(json.dumps(log, indent=2, default=str) + "\n")
    return hit[0]


__all__ = ["held", "rerun", "reruns", "signoff"]
