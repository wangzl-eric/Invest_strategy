#!/usr/bin/env python3
"""Ops watchdog for the Claude desktop scheduled tasks (LOCAL ONLY; 2026-11-16, ops run reliability).

Runs from launchd every hour and needs no Claude: it reads what the desktop app writes on disk,
  ~/Library/Application Support/Claude/claude-code-sessions/<account>/<org>/scheduled-tasks.json   (tasks, cron, enabled)
  ~/Library/Application Support/Claude/claude-code-sessions/<account>/<org>/local_*.json           (one per run: scheduledTaskId,
                                                                                                   createdAt, error, completedTurns ...)
and finds runs that failed, did not start when due, started very late, or are stuck. New problems go into an
alert email (outbox/*.json); the email is sent by the morning-brief app, which holds the Desktop permission and the
mail path (launch.sh -> send_outbox.sh). Failed or missed runs of the tasks marked `retry` go into retry_queue.json,
which the `ops-morning-retry` scheduled task reads at 08:20 to run each of them once more.

  watchdog.py check                 # the hourly job: find problems, queue the email and retries, open the app to send
  watchdog.py check --dry-run       # print what it would do; writes nothing, sends nothing
  watchdog.py check --no-send       # write the outbox but do not open the app
  watchdog.py baseline              # mark every current problem as already reported (first install)
  watchdog.py simulate              # inject a fake failed run and queue a test alert (the test)
  watchdog.py status                # one line per task: last run, status

Python 3.9 standard library only (it runs under /usr/bin/python3). It never reads .env and never prints credentials.
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path.home()
WD = Path(
    os.environ.get("OPS_WATCHDOG_HOME")
    or HOME / "Library/Application Support/pa-ops-watchdog"
)
CLAUDE = HOME / "Library/Application Support/Claude"
APP = HOME / "Applications/Morning Brief.app"
STATE, QUEUE, OUTBOX = WD / "state.json", WD / "retry_queue.json", WD / "outbox"
LOG = HOME / "Library/Logs/ops-watchdog.log"

# Per task: grace = minutes after the due time before "did not run"; late = minutes after which a start counts as late;
# stall = hours a run may go on; retry = queue a next-morning rerun; miss_streak = consecutive missed slots before alerting.
POLICY = {
    "research-autopilot": dict(grace=90, late=60, stall=5.0, retry=True, miss_streak=1),
    "weekly-research-review": dict(
        grace=180, late=180, stall=3.0, retry=True, miss_streak=1
    ),
    "weekly-notion-project-sync": dict(
        grace=180, late=180, stall=2.0, retry=True, miss_streak=1
    ),
    "article-intake": dict(
        grace=150, late=None, stall=2.0, retry=False, miss_streak=3
    ),  # reads 7 days of mail: next run catches up
    "ops-morning-retry": dict(
        grace=120, late=None, stall=6.0, retry=False, miss_streak=1
    ),
}
DEFAULT = dict(grace=120, late=None, stall=4.0, retry=False, miss_streak=1)
LOOKBACK_H = 36  # slots older than this are not examined
THROTTLE_H = 3  # at most one alert email per 3 hours ...
SAME_CAUSE_THROTTLE_H = (
    12  # ... or per 12 hours when every new problem repeats an error already reported
)
RETRY_AT = (8, 20)  # the ops-morning-retry task's time
QUIET = (
    (7, 15),
    (8, 15),
)  # the morning brief owns the app then; its own launch flushes the outbox
RUNNING_QUIET_MIN = 30  # a run with no error and no activity for this long has ended


def log(msg: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")


def load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def save(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False))
    tmp.replace(p)


def ms(t) -> datetime | None:
    return datetime.fromtimestamp(t / 1000) if isinstance(t, (int, float)) else None


def fmt(d: datetime | None) -> str:
    return d.strftime("%a %d %b %H:%M") if d else "?"


# ---------------------------------------------------------------- cron (5 fields, local time)
def _field(spec: str, lo: int, hi: int) -> set:
    out = set()
    for part in spec.split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/")
            step = int(s)
        if part == "*":
            a, b = lo, hi
        elif "-" in part:
            a, b = (int(x) for x in part.split("-"))
        else:
            a = b = int(part)
        out.update(range(a, b + 1, step))
    return out


def cron_times(expr: str, start: datetime, end: datetime) -> list:
    m, h, dom, mon, dow = expr.split()
    M, H, D, MO = (
        _field(m, 0, 59),
        _field(h, 0, 23),
        _field(dom, 1, 31),
        _field(mon, 1, 12),
    )
    W = {d % 7 for d in _field(dow, 0, 7)}  # 0 and 7 = Sunday
    dom_any, dow_any = dom == "*", dow == "*"
    t, out = start.replace(second=0, microsecond=0) + timedelta(minutes=1), []
    while t <= end:
        if t.minute in M and t.hour in H and t.month in MO:
            cw = (t.weekday() + 1) % 7
            day_ok = (
                (t.day in D and cw in W)
                if (dom_any or dow_any)
                else (t.day in D or cw in W)
            )
            if day_ok:
                out.append(t)
        t += timedelta(minutes=1)
    return out


# ---------------------------------------------------------------- the app's files
def org_dir() -> Path | None:
    best = None
    for p in glob.glob(str(CLAUDE / "claude-code-sessions/*/*/scheduled-tasks.json")):
        n = len(load(Path(p), {}).get("scheduledTasks", []))
        if n and (
            best is None
            or n > best[0]
            or (n == best[0] and os.path.getmtime(p) > os.path.getmtime(best[1]))
        ):
            best = (n, p)
    return Path(best[1]).parent if best else None


def read_runs(d: Path, since: datetime) -> dict:
    runs: dict = {}
    floor = since.timestamp() - 86400
    for p in d.glob("local_*.json"):
        try:
            if p.stat().st_mtime < floor:
                continue
            raw = p.read_text()
        except OSError:
            continue
        if '"scheduledTaskId"' not in raw:
            continue
        try:
            s = json.loads(raw)
        except ValueError:
            continue
        tid = s.get("scheduledTaskId")
        if not tid:
            continue
        created, last = ms(s.get("createdAt")), ms(s.get("lastActivityAt"))
        err, err_at = s.get("error"), s.get("errorAt") or 0
        edge = s.get("lastTurnEdgeAt") or 0
        # The app calls a run "succeeded" when it ended without an error; there is not always a summary field.
        quiet = last is None or (datetime.now() - last) > timedelta(
            minutes=RUNNING_QUIET_MIN
        )
        if err and err_at >= edge - 1000:
            status = "failed"
        elif quiet:
            status = "succeeded"
        else:
            status = "running"
        runs.setdefault(tid, []).append(
            dict(
                id=s.get("sessionId"),
                created=created,
                last=last,
                status=status,
                error=(err or "")[:300],
                sim=bool(s.get("_simulated")),
            )
        )
    for v in runs.values():
        v.sort(key=lambda r: r["created"] or datetime.min)
    return runs


def app_running() -> bool:
    try:
        ps = subprocess.run(
            ["ps", "-axo", "comm"], capture_output=True, text=True, timeout=20
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return True  # unknown: say nothing
    return "/Applications/Claude.app/Contents/" in ps


def brief_app_running() -> bool:
    return (
        subprocess.run(
            ["pgrep", "-f", "Morning Brief.app/Contents/MacOS"], capture_output=True
        ).returncode
        == 0
    )


# ---------------------------------------------------------------- problems
def find_problems(now: datetime, extra_runs: dict | None = None) -> tuple:
    d = org_dir()
    if d is None:
        return (
            [
                dict(
                    key="app|no-state",
                    task="(app)",
                    kind="no-state",
                    sig="no-state",
                    text="The Claude app's scheduled-task file was not found; the watchdog cannot see any runs.",
                )
            ],
            {},
            {},
        )
    cfg = load(d / "scheduled-tasks.json", {})
    tasks = {t["id"]: t for t in cfg.get("scheduledTasks", [])}
    skips = cfg.get("recordedSkips", {})
    since = now - timedelta(hours=LOOKBACK_H)
    runs = read_runs(d, since)
    for k, v in (extra_runs or {}).items():
        runs.setdefault(k, []).extend(v)
    runs = {
        k: [r for r in v if r["created"] and r["created"] <= now]
        for k, v in runs.items()
    }  # replays of past dates
    problems = []
    for tid, t in tasks.items():
        if not t.get("enabled") or not t.get("cronExpression"):
            continue
        pol = {**DEFAULT, **POLICY.get(tid, {})}
        title = t.get("displayName") or tid
        created_at = ms(t.get("createdAt")) or since
        trs = runs.get(tid, [])
        # slots: the due times in the lookback window, plus the one just before it so its runs are attributed right
        slots = cron_times(t["cronExpression"], max(since, created_at), now)
        missed_streak = []
        for i, slot in enumerate(slots):
            nxt = slots[i + 1] if i + 1 < len(slots) else now + timedelta(days=1)
            mine = [
                r
                for r in trs
                if r["created"]
                and slot - timedelta(minutes=2)
                <= r["created"]
                < nxt - timedelta(minutes=2)
            ]
            base = dict(
                task=tid,
                title=title,
                slot=slot.isoformat(timespec="minutes"),
                retry=pol["retry"],
            )
            if not mine:
                if now < slot + timedelta(minutes=pol["grace"]):
                    continue
                why = ""
                for s in skips.get(tid, []):
                    at = ms(s.get("at"))
                    if at and slot <= at < slot + timedelta(minutes=pol["grace"]):
                        why = {
                            "per_task_limit": " (skipped: the previous run of this task was still going)"
                        }.get(s.get("reason"), f" (skipped: {s.get('reason')})")
                        break
                missed_streak.append(
                    dict(
                        base,
                        key=f"{tid}|{base['slot']}|missed",
                        kind="missed",
                        sig="missed",
                        text=f"{title}: did not run when due at {fmt(slot)}{why}.",
                    )
                )
                continue
            flush_missed(problems, missed_streak, pol, title)
            missed_streak = []
            if any(
                r.get("sim") for r in mine
            ):  # the test: a simulated failure wins over the slot's real runs
                mine = [r for r in mine if r.get("sim")]
            elif any(r["status"] == "succeeded" for r in mine):
                first = mine[0]
                if pol["late"] and first["created"] > slot + timedelta(
                    minutes=pol["late"]
                ):
                    h = (first["created"] - slot).total_seconds() / 3600
                    problems.append(
                        dict(
                            base,
                            key=f"{tid}|{base['slot']}|late",
                            kind="late",
                            sig="late",
                            retry=False,
                            text=f"{title}: due {fmt(slot)}, started {h:.1f} h late at {fmt(first['created'])} "
                            f"(was the Mac asleep or the app closed?).",
                        )
                    )
                continue
            failed = [r for r in mine if r["status"] == "failed"]
            running = [r for r in mine if r["status"] == "running"]
            if running:
                r = running[-1]
                age = (now - r["created"]).total_seconds() / 3600
                if age > pol["stall"]:
                    problems.append(
                        dict(
                            base,
                            key=f"{tid}|{base['slot']}|stalled",
                            kind="stalled",
                            sig="stalled",
                            retry=False,
                            text=f"{title}: the run started {fmt(r['created'])} is still open after {age:.1f} h; "
                            f"last activity {fmt(r['last'])}.",
                        )
                    )
                continue
            if failed:
                r = failed[-1]
                problems.append(
                    dict(
                        base,
                        key=f"{tid}|{base['slot']}|failed",
                        kind="failed",
                        sig=r["error"][:60],
                        sim=r.get("sim", False),
                        text=f"{title}: the run due {fmt(slot)} FAILED at {fmt(r['last'] or r['created'])}: {r['error']}",
                    )
                )
        flush_missed(problems, missed_streak, pol, title)
    return problems, tasks, runs


def flush_missed(problems: list, streak: list, pol: dict, title: str) -> None:
    """Tasks with miss_streak > 1 report one line per run of consecutive misses, only once the run is long enough."""
    if len(streak) < pol["miss_streak"]:
        return
    if pol["miss_streak"] == 1:
        problems.extend(streak)
        return
    first, last = (datetime.fromisoformat(x["slot"]) for x in (streak[0], streak[-1]))
    problems.append(
        dict(
            streak[-1],
            text=f"{title}: {len(streak)} due runs in a row did not start, "
            f"{fmt(first)} to {fmt(last)} (was the Mac asleep or the app closed?).",
        )
    )


# ---------------------------------------------------------------- context for the email
def usage_line() -> str:
    j = load(CLAUDE / "plan-usage-history.json", {})
    s = (j.get("samples") or [None])[-1]
    if not s:
        return ""
    u = s.get("u", {})
    return (
        f"Plan usage last seen by the app at {fmt(ms(s.get('t')))}: 5-hour window {u.get('fh', '?')}%, "
        f"weekly {u.get('sd', '?')}% (the per-model weekly limit is not in this file; see Claude > Settings > Usage)."
    )


def power_lines(now: datetime) -> list:
    out = []
    try:
        batt = subprocess.run(
            ["pmset", "-g", "batt"], capture_output=True, text=True, timeout=20
        ).stdout.splitlines()
        out.append("Power now: " + " ".join(x.strip() for x in batt[:2]))
        logtxt = subprocess.run(
            ["pmset", "-g", "log"], capture_output=True, text=True, timeout=60
        ).stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        return out
    cut = (now - timedelta(hours=LOOKBACK_H)).strftime("%Y-%m-%d %H:%M")
    ev = [
        ln[:150].rstrip()
        for ln in logtxt
        if ln[:16] >= cut
        and (
            "Entering Sleep state" in ln
            or "\tWake from" in ln
            or ln[26:36].strip() == "Wake"
        )
    ]
    ev = [e for e in ev if "Maintenance Sleep" not in e]
    if ev:
        out.append("Sleep and wake in the last %d h:" % LOOKBACK_H)
        out += ["  " + e for e in ev[-10:]]
    return out


def grouped(problems: list) -> list:
    """One line per task and cause: nine failed article-intake runs with the same error read as one line."""
    groups: dict = {}
    for p in problems:
        groups.setdefault((p["task"], p["kind"], p["sig"]), []).append(p)
    out = []
    for (_, kind, _), ps in groups.items():
        if len(ps) == 1 or kind != "failed":
            out += [p["text"] for p in ps]
            continue
        first, last = (datetime.fromisoformat(x["slot"]) for x in (ps[0], ps[-1]))
        err = ps[-1]["text"].split("FAILED at", 1)[-1].split(": ", 1)[-1]
        out.append(
            f"{ps[0]['title']}: {len(ps)} runs FAILED, due {fmt(first)} to {fmt(last)}: {err}"
        )
    return out


HOW_TO_RUN = (
    "To run a task now: Claude app > Code > Scheduled (left sidebar) > the task > Run now. "
    "Out of usage? Claude > Settings > Usage shows when the limit resets."
)


def compose(new: list, all_problems: list, queue: list, now: datetime) -> dict:
    sim = any(p.get("sim") for p in new)
    subj = ("[PA ops] TEST: " if sim else "[PA ops] ") + (
        f"{len(new)} scheduled run{'s' if len(new) != 1 else ''} need attention"
        if len(new) != 1
        else new[0]["text"][:90]
    )
    lines = ["New since the last alert:"] + [f"  - {t}" for t in grouped(new)]
    older = [p for p in all_problems if p["key"] not in {q["key"] for q in new}]
    if older:
        lines += ["", "Already reported (still within the last %d h):" % LOOKBACK_H] + [
            f"  - {t}" for t in grouped(older)
        ]
    if queue:
        lines += [
            "",
            f"Will run once more at {RETRY_AT[0]:02d}:{RETRY_AT[1]:02d} by the ops-morning-retry task "
            "(skipped if the task has run since):",
        ]
        lines += [
            f"  - {q['title']} (missed or failed slot {q['slot'].replace('T', ' ')})"
            for q in queue
        ]
    lines += ["", HOW_TO_RUN]
    if not app_running():
        lines += [
            "",
            "The Claude app is NOT running: no scheduled task can start until it is opened.",
        ]
    u = usage_line()
    if u:
        lines += ["", u]
    lines += [""] + power_lines(now)
    lines += [
        "",
        f"Sent by the ops watchdog (launchd com.zelin.ops-watchdog, {fmt(now)}). Log: ~/Library/Logs/ops-watchdog.log",
    ]
    return dict(
        subject=subj, body="\n".join(lines), created=now.isoformat(timespec="seconds")
    )


# ---------------------------------------------------------------- retry queue
def next_retry_time(now: datetime) -> datetime:
    t = now.replace(hour=RETRY_AT[0], minute=RETRY_AT[1], second=0, microsecond=0)
    return t if t > now else t + timedelta(days=1)


def update_queue(problems: list, runs: dict, now: datetime) -> list:
    q = [e for e in load(QUEUE, []) if datetime.fromisoformat(e["expires"]) > now]
    # an entry is done once the task has started any run after it was queued
    q = [
        e
        for e in q
        if not any(
            r["created"] and r["created"] > datetime.fromisoformat(e["queued_at"])
            for r in runs.get(e["task"], [])
        )
    ]
    have = {e["task"] for e in q}
    for p in sorted(problems, key=lambda p: p["slot"], reverse=True):
        if (
            not p.get("retry")
            or p["kind"] not in ("failed", "missed")
            or p["task"] in have
            or p.get("sim")
        ):
            continue
        slot = datetime.fromisoformat(p["slot"])
        if any(
            r["created"] and r["created"] > slot + timedelta(minutes=30)
            for r in runs.get(p["task"], [])
        ):
            continue  # a later run already happened
        nb = next_retry_time(now)
        q.append(
            dict(
                task=p["task"],
                title=p["title"],
                slot=p["slot"],
                kind=p["kind"],
                key=p["key"],
                queued_at=now.isoformat(timespec="seconds"),
                not_before=nb.isoformat(timespec="minutes"),
                expires=(nb + timedelta(hours=3)).isoformat(timespec="minutes"),
            )
        )
        have.add(p["task"])
    return q


# ---------------------------------------------------------------- sending
def in_quiet(now: datetime) -> bool:
    return QUIET[0] <= (now.hour, now.minute) < QUIET[1]


def trigger_send(now: datetime) -> str:
    if not list(OUTBOX.glob("*.json")):
        return "outbox empty"
    if in_quiet(now):
        return "quiet window: the morning brief's launch sends it"
    if brief_app_running():
        return "Morning Brief app busy: next check sends it"
    (WD / "launch_mode").write_text(f"watchdog {int(now.timestamp())}\n")
    # Wait for `open` (it returns once the launch is handed to LaunchServices): launchd kills a job's leftover children.
    try:
        r = subprocess.run(
            ["/usr/bin/open", "-g", str(APP)],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return f"could not open the app: {type(exc).__name__}"
    return (
        "app opened to send"
        if r.returncode == 0
        else f"open failed ({r.returncode}): {r.stderr.strip()[:120]}"
    )


def check(args: list) -> int:
    dry, no_send = "--dry-run" in args, "--no-send" in args
    now = datetime.now()
    extra = (
        load(WD / "simulated_runs.json", {})
        if (WD / "simulated_runs.json").exists()
        else {}
    )
    for v in extra.values():
        for r in v:
            r["created"], r["last"] = datetime.fromisoformat(
                r["created"]
            ), datetime.fromisoformat(r["last"])
    problems, tasks, runs = find_problems(now, extra)
    state = load(STATE, {"alerted": {}, "sent": []})
    alerted = state.setdefault("alerted", {})
    new = [p for p in problems if p["key"] not in alerted]
    queue = update_queue(problems, runs, now)
    last_sent = max(
        (datetime.fromisoformat(x["at"]) for x in state.get("sent", [])), default=None
    )
    old_sigs = {s for x in state.get("sent", []) for s in x.get("sigs", [])}
    gap = (
        SAME_CAUSE_THROTTLE_H
        if new and all(p["sig"] in old_sigs for p in new)
        else THROTTLE_H
    )
    due = bool(new) and (
        last_sent is None
        or now - last_sent >= timedelta(hours=gap)
        or any(p.get("sim") for p in new)
    )
    summary = f"check: {len(problems)} problem(s), {len(new)} new, queue {len(queue)}, email {'due' if due else 'not due'}"
    if dry:
        print(summary)
        for p in problems:
            print(("NEW  " if p in new else "old  ") + p["text"])
        for e in queue:
            print(f"retry {e['task']} slot {e['slot']} at {e['not_before']}")
        if due:
            m = compose(
                new,
                problems,
                [e for e in queue if e["key"] in {p["key"] for p in new}],
                now,
            )
            print("\n--- email ---\nSubject: " + m["subject"] + "\n\n" + m["body"])
        return 0
    save(QUEUE, queue)
    if due:
        m = compose(
            new,
            problems,
            [e for e in queue if e["key"] in {p["key"] for p in new}],
            now,
        )
        OUTBOX.mkdir(parents=True, exist_ok=True)
        save(OUTBOX / f"{now:%Y%m%d-%H%M%S}.json", m)
        for p in new:
            alerted[p["key"]] = now.isoformat(timespec="seconds")
        state.setdefault("sent", []).append(
            dict(
                at=now.isoformat(timespec="seconds"),
                sigs=sorted({p["sig"] for p in new}),
                n=len(new),
            )
        )
    cutoff = now - timedelta(days=14)
    state["alerted"] = {
        k: v for k, v in alerted.items() if datetime.fromisoformat(v) > cutoff
    }
    state["sent"] = [
        x for x in state.get("sent", []) if datetime.fromisoformat(x["at"]) > cutoff
    ]
    state["last_check"] = now.isoformat(timespec="seconds")
    save(STATE, state)
    how = "not sent (--no-send)" if no_send else trigger_send(now)
    log(f"{summary}; send: {how}")
    return 0


def baseline() -> int:
    now = datetime.now()
    problems, _, runs = find_problems(now)
    state = load(STATE, {"alerted": {}, "sent": []})
    for p in problems:
        state.setdefault("alerted", {})[p["key"]] = now.isoformat(timespec="seconds")
    state["last_check"] = now.isoformat(timespec="seconds")
    save(STATE, state)
    save(QUEUE, [])
    log(f"baseline: {len(problems)} existing problem(s) marked as reported")
    print(f"baseline: {len(problems)} existing problem(s) marked as reported")
    for p in problems:
        print("  " + p["text"])
    return 0


def simulate() -> int:
    """A fake failed run of the autopilot at its latest due slot, kept in simulated_runs.json (never in the app's files)."""
    now = datetime.now()
    d = org_dir()
    tasks = (
        {
            t["id"]: t
            for t in load(d / "scheduled-tasks.json", {}).get("scheduledTasks", [])
        }
        if d
        else {}
    )
    t = tasks.get("research-autopilot")
    slot = (
        cron_times(t["cronExpression"], now - timedelta(hours=24), now)[-1]
        if t
        else now - timedelta(hours=1)
    )
    fake = dict(
        id="simulated",
        created=(slot + timedelta(minutes=1)).isoformat(),
        last=(slot + timedelta(minutes=2)).isoformat(),
        status="failed",
        sim=True,
        error="SIMULATED FAILURE (watchdog test): You're out of usage credits. This run did not really fail.",
    )
    save(WD / "simulated_runs.json", {"research-autopilot": [fake]})
    print(
        f"simulated a failed research-autopilot run at {slot:%Y-%m-%d %H:%M}; now run: watchdog.py check"
    )
    return 0


def status() -> int:
    now = datetime.now()
    d = org_dir()
    if not d:
        print("no state file")
        return 2
    runs = read_runs(d, now - timedelta(days=8))
    for t in load(d / "scheduled-tasks.json", {}).get("scheduledTasks", []):
        r = (runs.get(t["id"]) or [None])[-1]
        print(
            f"{t['id']:28s} {'on ' if t.get('enabled') else 'off'} last: "
            + (
                f"{fmt(r['created'])} {r['status']}{' - ' + r['error'][:70] if r['error'] else ''}"
                if r
                else "-"
            )
        )
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    try:
        sys.exit(
            {
                "check": lambda: check(sys.argv[2:]),
                "baseline": baseline,
                "simulate": simulate,
                "status": status,
            }[cmd]()
        )
    except KeyError:
        print(__doc__)
        sys.exit(2)
    except Exception as exc:  # the job must never die silently
        log(f"ERROR {type(exc).__name__}: {exc}")
        raise
